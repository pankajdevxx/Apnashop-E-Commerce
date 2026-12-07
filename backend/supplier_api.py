from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, DecimalField, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncYear
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Order,
    OrderItem,
    Product,
    SupplierBankAccount,
    SupplierBusiness,
    SupplierDocument,
    SupplierInventory,
    SupplierNotification,
    SupplierOffer,
    SupplierOrder,
    SupplierPayment,
    SupplierProduct,
    SupplierProfile,
    SupplierReturn,
    SupplierStockMovement,
    UserProfile,
)
from .supplier_auth import SupplierJWTAuthentication
from .supplier_permissions import IsAdminUser, IsApprovedSupplier, IsSupplier
from .supplier_serializers import (
    SupplierBankAccountSerializer,
    SupplierBusinessSerializer,
    SupplierDocumentSerializer,
    SupplierInventorySerializer,
    SupplierNotificationSerializer,
    SupplierOfferSerializer,
    SupplierOrderSerializer,
    SupplierPaymentSerializer,
    SupplierProductReadSerializer,
    SupplierProductWriteSerializer,
    SupplierReturnSerializer,
)


class SupplierAPIView(APIView):
    authentication_classes = [SupplierJWTAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated, IsSupplier]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    @property
    def supplier(self):
        return self.request.user.supplier_profile


class ApprovedSupplierAPIView(SupplierAPIView):
    permission_classes = [IsAuthenticated, IsApprovedSupplier]


def _profile_payload(user):
    profile = user.supplier_profile
    user_profile = getattr(user, 'profile', None)
    return {
        'name': user.first_name,
        'email': user.email,
        'phone': user_profile.phone if user_profile else '',
        'verification_status': profile.verification_status,
        'rejection_reason': profile.rejection_reason,
        'low_stock_threshold': profile.low_stock_threshold,
    }


def _onboarding_payload(profile):
    business, _ = SupplierBusiness.objects.get_or_create(supplier=profile)
    bank, _ = SupplierBankAccount.objects.get_or_create(supplier=profile)
    return {
        'profile': _profile_payload(profile.user),
        'business': SupplierBusinessSerializer(business).data,
        'bank_account': SupplierBankAccountSerializer(bank).data,
        'documents': SupplierDocumentSerializer(profile.documents.all(), many=True).data,
    }


def _paginated(request, queryset, serializer_class, page_size=20):
    try:
        page_number = max(1, int(request.query_params.get('page', 1)))
    except (TypeError, ValueError):
        page_number = 1
    page = Paginator(queryset, min(page_size, 100)).get_page(page_number)
    return {
        'count': page.paginator.count,
        'page': page.number,
        'pages': page.paginator.num_pages,
        'results': serializer_class(page.object_list, many=True, context={'request': request}).data,
    }


class SupplierProfileAPI(SupplierAPIView):
    def get(self, request):
        return Response(_profile_payload(request.user))

    def put(self, request):
        name = str(request.data.get('name', request.user.first_name)).strip()
        email = str(request.data.get('email', request.user.email)).strip().lower()
        phone = ''.join(character for character in str(request.data.get('phone', '')).strip() if character.isdigit())
        if not name or not email or not phone:
            return Response({'detail': 'Name, email, and phone are required.'}, status=status.HTTP_400_BAD_REQUEST)
        if not email.count('@') == 1 or len(phone) < 10 or len(phone) > 15:
            return Response({'detail': 'Enter a valid email and mobile number.'}, status=status.HTTP_400_BAD_REQUEST)
        if request.user.__class__.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            return Response({'email': 'This email is already registered.'}, status=status.HTTP_400_BAD_REQUEST)
        request.user.first_name = name
        request.user.email = email
        request.user.save(update_fields=['first_name', 'email'])
        UserProfile.objects.update_or_create(user=request.user, defaults={'phone': phone, 'user_type': 'supplier'})
        return Response(_profile_payload(request.user))


class SupplierSettingsAPI(SupplierAPIView):
    PREFERENCES = ('notify_orders', 'notify_products', 'notify_payments', 'notify_reviews')

    def get(self, request):
        profile = self.supplier
        return Response({key: getattr(profile, key) for key in (*self.PREFERENCES, 'low_stock_threshold')})

    def put(self, request):
        profile = self.supplier
        changed = []
        for field in self.PREFERENCES:
            if field in request.data:
                value = request.data[field]
                if not isinstance(value, bool):
                    return Response({field: 'A boolean value is required.'}, status=status.HTTP_400_BAD_REQUEST)
                setattr(profile, field, value)
                changed.append(field)
        if 'low_stock_threshold' in request.data:
            try:
                threshold = int(request.data['low_stock_threshold'])
            except (TypeError, ValueError):
                return Response({'low_stock_threshold': 'Enter a whole number.'}, status=status.HTTP_400_BAD_REQUEST)
            if threshold < 0:
                return Response({'low_stock_threshold': 'Threshold cannot be negative.'}, status=status.HTTP_400_BAD_REQUEST)
            profile.low_stock_threshold = threshold
            changed.append('low_stock_threshold')
        if changed:
            changed.append('updated_at')
            profile.save(update_fields=changed)
        return self.get(request)


class SupplierPasswordAPI(SupplierAPIView):
    def post(self, request):
        old_password = str(request.data.get('current_password', ''))
        new_password = str(request.data.get('new_password', ''))
        confirm_password = str(request.data.get('confirm_password', ''))
        if not request.user.check_password(old_password):
            return Response({'current_password': 'Current password is incorrect.'}, status=status.HTTP_400_BAD_REQUEST)
        if not new_password or new_password != confirm_password:
            return Response({'confirm_password': 'New password and confirmation must match.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as error:
            return Response({'new_password': list(error.messages)}, status=status.HTTP_400_BAD_REQUEST)
        request.user.set_password(new_password)
        request.user.save(update_fields=['password'])
        update_session_auth_hash(request, request.user)
        return Response({'success': True, 'message': 'Password updated.'})


class SupplierOnboardingAPI(SupplierAPIView):
    def get(self, request):
        return Response(_onboarding_payload(self.supplier))

    @transaction.atomic
    def post(self, request):
        business, _ = SupplierBusiness.objects.get_or_create(supplier=self.supplier)
        bank, _ = SupplierBankAccount.objects.get_or_create(supplier=self.supplier)
        business_fields = {field.name for field in SupplierBusiness._meta.fields} - {'id', 'supplier', 'updated_at'}
        bank_fields = {field.name for field in SupplierBankAccount._meta.fields} - {'id', 'supplier', 'updated_at'}
        business_data = {key: value for key, value in request.data.items() if key in business_fields}
        bank_data = {key: value for key, value in request.data.items() if key in bank_fields}
        business_serializer = SupplierBusinessSerializer(business, data=business_data, partial=True)
        bank_serializer = SupplierBankAccountSerializer(bank, data=bank_data, partial=True)
        business_serializer.is_valid(raise_exception=True)
        bank_serializer.is_valid(raise_exception=True)
        business_serializer.save()
        bank_serializer.save()

        document_types = {
            'kyc_document': 'KYC_DOCUMENT',
            'business_proof': 'BUSINESS_PROOF',
            'address_proof': 'ADDRESS_PROOF',
        }
        for field_name, document_type in document_types.items():
            uploaded_file = request.FILES.get(field_name)
            if uploaded_file:
                document_serializer = SupplierDocumentSerializer(data={
                    'document_type': document_type,
                    'file': uploaded_file,
                })
                document_serializer.is_valid(raise_exception=True)
                document_serializer.save(supplier=self.supplier)

        submit = str(request.data.get('submit', '')).lower() in {'1', 'true', 'yes'}
        if submit:
            required_business = [business.store_name, business.business_type, business.business_email,
                                 business.business_phone, business.address, business.city, business.state,
                                 business.pincode, business.pan_number]
            required_bank = [bank.account_holder_name, bank.bank_name, bank.account_number, bank.ifsc_code]
            present_documents = set(self.supplier.documents.values_list('document_type', flat=True))
            required_documents = set(document_types.values())
            if not all(required_business) or not all(required_bank) or not required_documents.issubset(present_documents):
                return Response({'detail': 'Complete all business, address, PAN, bank, and document fields before submitting.'}, status=status.HTTP_400_BAD_REQUEST)
            self.supplier.verification_status = 'UNDER_REVIEW'
            self.supplier.rejection_reason = ''
            self.supplier.submitted_at = timezone.now()
            self.supplier.save(update_fields=['verification_status', 'rejection_reason', 'submitted_at', 'updated_at'])
            SupplierNotification.objects.create(
                supplier=self.supplier,
                title='Verification submitted',
                message='Your supplier account has been submitted for verification.',
                notification_type='SUPPLIER_VERIFICATION',
            )
        return Response(_onboarding_payload(self.supplier), status=status.HTTP_200_OK)


class SupplierStoreAPI(SupplierAPIView):
    def get(self, request):
        business, _ = SupplierBusiness.objects.get_or_create(supplier=self.supplier)
        return Response(SupplierBusinessSerializer(business).data)

    def put(self, request):
        business, _ = SupplierBusiness.objects.get_or_create(supplier=self.supplier)
        serializer = SupplierBusinessSerializer(business, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class SupplierProductsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        queryset = SupplierProduct.objects.filter(product__supplier=request.user).select_related(
            'product', 'product__supplier_inventory'
        )
        search = request.query_params.get('search', '').strip()
        product_status = request.query_params.get('status', '').strip().upper()
        ordering = request.query_params.get('ordering', '-created_at')
        if search:
            queryset = queryset.filter(Q(product__name__icontains=search) | Q(product__sku__icontains=search) | Q(product__brand__icontains=search))
        if product_status:
            queryset = queryset.filter(status=product_status)
        if ordering not in {'name', '-name', 'created_at', '-created_at', 'status', '-status'}:
            ordering = '-created_at'
        return Response(_paginated(request, queryset.order_by(ordering), SupplierProductReadSerializer))

    def post(self, request):
        serializer = SupplierProductWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        with transaction.atomic():
            product = Product.objects.create(
                sku=values['sku'], category=values['category'], name=values['name'], brand=values['brand'],
                price=int(values['price']), discount=values.get('discount', 0), image=values['image'],
                in_stock=values.get('quantity', 0) > 0, supplier=request.user,
            )
            metadata = {key: values[key] for key in (
                'subcategory', 'description', 'image_urls', 'mrp', 'barcode', 'weight', 'dimensions',
                'color', 'size', 'specifications', 'tax_percent', 'return_policy',
            ) if key in values}
            details = SupplierProduct.objects.create(product=product, status='PENDING_APPROVAL', **metadata)
            SupplierInventory.objects.create(product=product, quantity=values.get('quantity', 0))
        return Response(SupplierProductReadSerializer(details).data, status=status.HTTP_201_CREATED)


class SupplierProductDetailAPI(ApprovedSupplierAPIView):
    def get_object(self, sku):
        return SupplierProduct.objects.select_related('product', 'product__supplier_inventory').get(
            product__sku=sku, product__supplier=self.request.user
        )

    def get(self, request, sku):
        try:
            details = self.get_object(sku)
        except SupplierProduct.DoesNotExist:
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(SupplierProductReadSerializer(details).data)

    @transaction.atomic
    def put(self, request, sku):
        try:
            details = self.get_object(sku)
        except SupplierProduct.DoesNotExist:
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        if request.data.get('sku', sku) != sku:
            return Response({'sku': 'SKU cannot be changed after product creation.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = SupplierProductWriteSerializer(data=request.data, partial=True, context={'current_sku': sku})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        product_fields = {'name', 'category', 'brand', 'price', 'discount', 'image'}
        detail_fields = {'subcategory', 'description', 'image_urls', 'mrp', 'barcode', 'weight', 'dimensions', 'color', 'size', 'specifications', 'tax_percent', 'return_policy'}
        for key in product_fields & values.keys():
            setattr(details.product, key, int(values[key]) if key == 'price' else values[key])
        if 'quantity' in values:
            inventory, _ = SupplierInventory.objects.get_or_create(product=details.product)
            inventory.quantity = values['quantity']
            inventory.save(update_fields=['quantity', 'updated_at'])
            details.product.in_stock = inventory.quantity > 0
        details.product.save()
        for key in detail_fields & values.keys():
            setattr(details, key, values[key])
        details.status = 'PENDING_APPROVAL'
        details.rejection_reason = ''
        details.save()
        return Response(SupplierProductReadSerializer(details).data)

    def delete(self, request, sku):
        try:
            details = self.get_object(sku)
        except SupplierProduct.DoesNotExist:
            return Response({'detail': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        details.product.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SupplierInventoryAPI(ApprovedSupplierAPIView):
    def get(self, request):
        queryset = SupplierInventory.objects.filter(product__supplier=request.user).select_related('product')
        stock_filter = request.query_params.get('status', '').upper()
        search = request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(Q(product__name__icontains=search) | Q(product__sku__icontains=search))
        if stock_filter == 'OUT_OF_STOCK':
            queryset = queryset.filter(quantity=0)
        elif stock_filter == 'LOW_STOCK':
            rows = [row for row in queryset if row.stock_status == 'LOW_STOCK']
            return Response(_paginated(request, rows, SupplierInventorySerializer))
        return Response(_paginated(request, queryset.order_by('quantity'), SupplierInventorySerializer))


class SupplierInventoryDetailAPI(ApprovedSupplierAPIView):
    def get(self, request, inventory_id):
        try:
            inventory = SupplierInventory.objects.select_related('product').get(
                pk=inventory_id, product__supplier=request.user
            )
        except SupplierInventory.DoesNotExist:
            return Response({'detail': 'Inventory item not found.'}, status=status.HTTP_404_NOT_FOUND)
        movements = inventory.movements.order_by('-created_at')[:100]
        data = SupplierInventorySerializer(inventory).data
        data['history'] = [{
            'quantity_change': item.quantity_change,
            'reason': item.reason,
            'created_at': item.created_at,
        } for item in movements]
        return Response(data)

    @transaction.atomic
    def put(self, request, inventory_id):
        try:
            inventory = SupplierInventory.objects.select_for_update().get(
                pk=inventory_id, product__supplier=request.user
            )
        except SupplierInventory.DoesNotExist:
            return Response({'detail': 'Inventory item not found.'}, status=status.HTTP_404_NOT_FOUND)
        if 'quantity' not in request.data:
            return Response({'quantity': 'This field is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            quantity = int(request.data['quantity'])
        except (TypeError, ValueError):
            return Response({'quantity': 'Enter a whole number.'}, status=status.HTTP_400_BAD_REQUEST)
        if quantity < 0:
            return Response({'quantity': 'Stock cannot be negative.'}, status=status.HTTP_400_BAD_REQUEST)
        if 'low_stock_threshold' in request.data:
            try:
                threshold = int(request.data['low_stock_threshold'])
            except (TypeError, ValueError):
                return Response({'low_stock_threshold': 'Enter a whole number.'}, status=status.HTTP_400_BAD_REQUEST)
            if threshold < 0:
                return Response({'low_stock_threshold': 'Threshold cannot be negative.'}, status=status.HTTP_400_BAD_REQUEST)
            inventory.low_stock_threshold = threshold
        change = quantity - inventory.quantity
        inventory.quantity = quantity
        inventory.save()
        inventory.product.in_stock = quantity > 0
        inventory.product.save(update_fields=['in_stock'])
        if change:
            SupplierStockMovement.objects.create(
                inventory=inventory, changed_by=request.user, quantity_change=change,
                reason=str(request.data.get('reason', 'Manual stock update'))[:160],
            )
        threshold = inventory.low_stock_threshold if inventory.low_stock_threshold is not None else self.supplier.low_stock_threshold
        if inventory.quantity <= threshold and self.supplier.notify_products:
            SupplierNotification.objects.create(
                supplier=self.supplier, title='Low stock alert',
                message=f'{inventory.product.name} has {inventory.quantity} units remaining.',
                notification_type='LOW_STOCK',
            )
        return Response(SupplierInventorySerializer(inventory).data)


def _ensure_supplier_orders(profile):
    order_ids = Order.objects.filter(items__product__supplier=profile.user).values_list('pk', flat=True).distinct()
    for order in Order.objects.filter(pk__in=order_ids):
        SupplierOrder.objects.get_or_create(order=order, supplier=profile)


class SupplierOrdersAPI(ApprovedSupplierAPIView):
    def get(self, request):
        _ensure_supplier_orders(self.supplier)
        queryset = SupplierOrder.objects.filter(supplier=self.supplier).select_related('order').prefetch_related('order__items')
        order_status = request.query_params.get('status', '').upper()
        search = request.query_params.get('search', '').strip()
        if order_status:
            queryset = queryset.filter(status=order_status)
        if search:
            queryset = queryset.filter(
                Q(order__order_id__icontains=search) |
                Q(order__items__product_name__icontains=search, order__items__product__supplier=request.user)
            ).distinct()
        return Response(_paginated(request, queryset.order_by('-order__date'), SupplierOrderSerializer))


class SupplierOrderDetailAPI(ApprovedSupplierAPIView):
    def get_object(self, order_id):
        order = Order.objects.filter(order_id=order_id, items__product__supplier=self.request.user).distinct().first()
        if not order:
            raise SupplierOrder.DoesNotExist
        fulfillment, _ = SupplierOrder.objects.get_or_create(supplier=self.supplier, order=order)
        return fulfillment

    def get(self, request, order_id):
        try:
            fulfillment = self.get_object(order_id)
        except (SupplierOrder.DoesNotExist, Order.DoesNotExist):
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(SupplierOrderSerializer(fulfillment).data)

    @transaction.atomic
    def put(self, request, order_id):
        try:
            fulfillment = self.get_object(order_id)
        except (SupplierOrder.DoesNotExist, Order.DoesNotExist):
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        allowed_transitions = {
            'NEW': {'CONFIRMED', 'CANCELLED'},
            'CONFIRMED': {'PROCESSING', 'CANCELLED'},
            'PROCESSING': {'PACKED', 'CANCELLED'},
            'PACKED': {'SHIPPED'},
            'SHIPPED': {'DELIVERED'},
            'DELIVERED': set(),
            'CANCELLED': set(),
        }
        new_status = str(request.data.get('status', fulfillment.status)).upper()
        if new_status != fulfillment.status and new_status not in allowed_transitions.get(fulfillment.status, set()):
            return Response({'status': f"Cannot change {fulfillment.status} to {new_status}."}, status=status.HTTP_400_BAD_REQUEST)
        for field in ('courier_partner', 'tracking_number'):
            if field in request.data:
                setattr(fulfillment, field, str(request.data[field]).strip()[:120])
        for field in ('shipping_charges', 'package_weight'):
            if field in request.data:
                try:
                    value = Decimal(str(request.data[field]))
                except Exception:
                    return Response({field: 'Enter a valid number.'}, status=status.HTTP_400_BAD_REQUEST)
                if value < 0:
                    return Response({field: 'Value cannot be negative.'}, status=status.HTTP_400_BAD_REQUEST)
                setattr(fulfillment, field, value)
        if 'estimated_delivery' in request.data:
            fulfillment.estimated_delivery = request.data['estimated_delivery'] or None
        if new_status == 'SHIPPED' and not (request.data.get('tracking_number') or fulfillment.tracking_number):
            return Response({'tracking_number': 'Add a tracking number before shipping.'}, status=status.HTTP_400_BAD_REQUEST)
        fulfillment.status = new_status
        fulfillment.save()
        if new_status == 'DELIVERED':
            gross = fulfillment.order.items.filter(product__supplier=request.user).aggregate(
                total=Sum(F('price') * F('quantity'), output_field=DecimalField(max_digits=14, decimal_places=2))
            )['total'] or Decimal('0')
            commission_rate = Decimal(str(getattr(settings, 'SUPPLIER_COMMISSION_PERCENT', 10))) / Decimal('100')
            commission = (gross * commission_rate).quantize(Decimal('0.01'))
            SupplierPayment.objects.get_or_create(
                supplier=self.supplier,
                order=fulfillment.order,
                defaults={
                    'gross_amount': gross,
                    'commission': commission,
                    'net_amount': max(Decimal('0'), gross - commission),
                    'status': 'PENDING',
                },
            )
            SupplierNotification.objects.create(
                supplier=self.supplier, title='Order delivered',
                message=f"Order {fulfillment.order.order_id} has been marked delivered.",
                notification_type='ORDER_DELIVERED',
            )
        if new_status == 'SHIPPED':
            SupplierNotification.objects.create(
                supplier=self.supplier, title='Order shipped',
                message=f"Order {fulfillment.order.order_id} has been marked shipped.",
                notification_type='ORDER_SHIPPED',
            )
        return Response(SupplierOrderSerializer(fulfillment).data)


class SupplierReturnsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        queryset = SupplierReturn.objects.filter(fulfillment__supplier=self.supplier).select_related(
            'fulfillment__order', 'fulfillment__order__user', 'order_item'
        )
        return Response(SupplierReturnSerializer(queryset, many=True).data)

    def post(self, request, return_id=None):
        if return_id is None:
            return Response({'detail': 'A return ID is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            item = SupplierReturn.objects.get(pk=return_id, fulfillment__supplier=self.supplier)
        except SupplierReturn.DoesNotExist:
            return Response({'detail': 'Return not found.'}, status=status.HTTP_404_NOT_FOUND)
        new_status = str(request.data.get('status', '')).upper()
        if item.status != 'RETURN_REQUESTED' or new_status not in {'APPROVED', 'REJECTED'}:
            return Response({'status': 'Only a requested return can be approved or rejected.'}, status=status.HTTP_400_BAD_REQUEST)
        item.status = new_status
        item.resolution_note = str(request.data.get('resolution_note', '')).strip()
        item.save(update_fields=['status', 'resolution_note', 'updated_at'])
        return Response(SupplierReturnSerializer(item).data)


def _supplier_totals(profile):
    lines = OrderItem.objects.filter(product__supplier=profile.user)
    gross = lines.aggregate(total=Sum(F('price') * F('quantity'), output_field=DecimalField(max_digits=14, decimal_places=2)))['total'] or Decimal('0')
    commission_rate = Decimal(str(getattr(settings, 'SUPPLIER_COMMISSION_PERCENT', 10))) / Decimal('100')
    commission = (gross * commission_rate).quantize(Decimal('0.01'))
    refunds = SupplierReturn.objects.filter(
        fulfillment__supplier=profile,
        status__in=['REFUND_INITIATED', 'REFUND_COMPLETED'],
    ).aggregate(total=Sum(F('order_item__price') * F('order_item__quantity'), output_field=DecimalField(max_digits=14, decimal_places=2)))['total'] or Decimal('0')
    shipping = SupplierOrder.objects.filter(supplier=profile).aggregate(total=Sum('shipping_charges'))['total'] or Decimal('0')
    pending = SupplierPayment.objects.filter(supplier=profile, status__in=['PENDING', 'PROCESSING']).aggregate(total=Sum('net_amount'))['total'] or Decimal('0')
    paid = SupplierPayment.objects.filter(supplier=profile, status='PAID').aggregate(total=Sum('net_amount'))['total'] or Decimal('0')
    return {
        'total_sales': gross,
        'gross_revenue': gross,
        'platform_commission': commission,
        'refund_amount': refunds,
        'shipping_charges': shipping,
        'net_earnings': gross - commission - refunds - shipping,
        'pending_settlement': pending,
        'available_balance': max(Decimal('0'), gross - commission - refunds - shipping - pending - paid),
        'withdrawn_amount': paid,
    }


class SupplierEarningsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        return Response(_supplier_totals(self.supplier))


class SupplierPaymentsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        queryset = SupplierPayment.objects.filter(supplier=self.supplier).select_related('order').order_by('-payment_date', '-id')
        return Response(_paginated(request, queryset, SupplierPaymentSerializer))


class SupplierReviewsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        reviews = request.user.supplied_products.prefetch_related('reviews').all()
        rows = []
        for product in reviews:
            for review in product.reviews.all():
                rows.append({
                    'sku': product.sku, 'product': product.name, 'customer': review.name,
                    'rating': review.rating, 'comment': review.comment, 'date': review.date,
                })
        summary = ReviewSummary.for_supplier(request.user)
        return Response({'summary': summary, 'results': rows})


class ReviewSummary:
    @staticmethod
    def for_supplier(user):
        from .models import Review
        queryset = Review.objects.filter(product__supplier=user)
        result = queryset.aggregate(average=Avg('rating'), total=Count('id'))
        stars = {rating: queryset.filter(rating=rating).count() for rating in range(1, 6)}
        return {'average': result['average'] or 0, 'total': result['total'], 'stars': stars}


class SupplierOffersAPI(ApprovedSupplierAPIView):
    def get(self, request):
        queryset = SupplierOffer.objects.filter(supplier=self.supplier).select_related('product').order_by('-created_at')
        return Response(_paginated(request, queryset, SupplierOfferSerializer))

    def post(self, request):
        serializer = SupplierOfferSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        offer = serializer.save(supplier=self.supplier)
        return Response(SupplierOfferSerializer(offer, context={'request': request}).data, status=status.HTTP_201_CREATED)


class SupplierOfferDetailAPI(ApprovedSupplierAPIView):
    def put(self, request, offer_id):
        try:
            offer = SupplierOffer.objects.get(pk=offer_id, supplier=self.supplier)
        except SupplierOffer.DoesNotExist:
            return Response({'detail': 'Offer not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = SupplierOfferSerializer(offer, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, offer_id):
        try:
            offer = SupplierOffer.objects.get(pk=offer_id, supplier=self.supplier)
        except SupplierOffer.DoesNotExist:
            return Response({'detail': 'Offer not found.'}, status=status.HTTP_404_NOT_FOUND)
        offer.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SupplierNotificationsAPI(SupplierAPIView):
    def get(self, request):
        queryset = self.supplier.notifications.all()
        return Response({
            'unread_count': queryset.filter(read_at__isnull=True).count(),
            'results': SupplierNotificationSerializer(queryset[:100], many=True).data,
        })

    def post(self, request, notification_id=None):
        if notification_id is None:
            self.supplier.notifications.filter(read_at__isnull=True).update(read_at=timezone.now())
            return Response({'success': True})
        updated = self.supplier.notifications.filter(pk=notification_id, read_at__isnull=True).update(read_at=timezone.now())
        if not updated and not self.supplier.notifications.filter(pk=notification_id).exists():
            return Response({'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': True})


class SupplierAnalyticsAPI(ApprovedSupplierAPIView):
    def get(self, request):
        today = timezone.localdate()
        year_start = today.replace(month=1, day=1)
        recent = OrderItem.objects.filter(product__supplier=request.user, order__date__date__gte=today - timedelta(days=29))
        daily = recent.annotate(day=TruncDate('order__date')).values('day').annotate(
            revenue=Sum(F('price') * F('quantity')), orders=Count('order', distinct=True)
        ).order_by('day')
        weekly = OrderItem.objects.filter(
            product__supplier=request.user, order__date__date__gte=today - timedelta(days=6)
        ).annotate(day=TruncDate('order__date')).values('day').annotate(
            revenue=Sum(F('price') * F('quantity')), orders=Count('order', distinct=True)
        ).order_by('day')
        monthly = OrderItem.objects.filter(product__supplier=request.user, order__date__date__gte=year_start).annotate(
            month=TruncMonth('order__date')
        ).values('month').annotate(revenue=Sum(F('price') * F('quantity')), orders=Count('order', distinct=True)).order_by('month')
        yearly = OrderItem.objects.filter(product__supplier=request.user).annotate(
            year=TruncYear('order__date')
        ).values('year').annotate(revenue=Sum(F('price') * F('quantity')), orders=Count('order', distinct=True)).order_by('year')
        best = OrderItem.objects.filter(product__supplier=request.user, product__isnull=False).values(
            'product__sku', 'product__name'
        ).annotate(units=Sum('quantity'), revenue=Sum(F('price') * F('quantity'))).order_by('-units')[:10]
        worst = OrderItem.objects.filter(product__supplier=request.user, product__isnull=False).values(
            'product__sku', 'product__name'
        ).annotate(units=Sum('quantity'), revenue=Sum(F('price') * F('quantity'))).order_by('units')[:10]
        statuses = SupplierOrder.objects.filter(supplier=self.supplier).values('status').annotate(count=Count('id'))
        return Response({
            'daily': list(daily), 'weekly': list(weekly), 'monthly': list(monthly), 'yearly': list(yearly),
            'top_products': list(best), 'low_performing_products': list(worst),
            'orders_by_status': list(statuses),
            'low_stock': SupplierInventory.objects.filter(product__supplier=request.user, quantity__lte=self.supplier.low_stock_threshold).count(),
            'returns': SupplierReturn.objects.filter(fulfillment__supplier=self.supplier).count(),
            'cancelled_orders': SupplierOrder.objects.filter(supplier=self.supplier, status='CANCELLED').count(),
        })


class SupplierDashboardAPI(ApprovedSupplierAPIView):
    def get(self, request):
        products = SupplierProduct.objects.filter(product__supplier=request.user)
        inventory = SupplierInventory.objects.filter(product__supplier=request.user)
        fulfillments = SupplierOrder.objects.filter(supplier=self.supplier)
        low_stock_count = sum(1 for item in inventory.select_related('product') if item.stock_status == 'LOW_STOCK')
        sales = _supplier_totals(self.supplier)
        review_data = ReviewSummary.for_supplier(request.user)
        return Response({
            'total_products': products.count(),
            'active_products': products.filter(status='APPROVED').count(),
            'pending_products': products.filter(status='PENDING_APPROVAL').count(),
            'total_orders': fulfillments.count(),
            'pending_orders': fulfillments.filter(status__in=['NEW', 'CONFIRMED', 'PROCESSING', 'PACKED']).count(),
            'delivered_orders': fulfillments.filter(status='DELIVERED').count(),
            'total_sales': sales['total_sales'],
            'pending_settlement': sales['pending_settlement'],
            'available_balance': sales['available_balance'],
            'low_stock': low_stock_count,
            'returns': SupplierReturn.objects.filter(fulfillment__supplier=self.supplier).count(),
            'average_rating': review_data['average'],
            'sales_overview': list(OrderItem.objects.filter(product__supplier=request.user).annotate(
                day=TruncDate('order__date')
            ).values('day').annotate(revenue=Sum(F('price') * F('quantity'))).order_by('day')[:30]),
            'status': self.supplier.verification_status,
        })


class SupplierVerificationAPI(SupplierOnboardingAPI):
    pass


class AdminSupplierReviewAPI(APIView):
    authentication_classes = [SupplierJWTAuthentication, SessionAuthentication]
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        queryset = SupplierProfile.objects.select_related('user').order_by('-created_at')
        state = request.query_params.get('status', '').upper()
        if state:
            queryset = queryset.filter(verification_status=state)
        page = _paginated(request, queryset, AdminSupplierSerializer)
        return Response(page)

    def put(self, request, supplier_id):
        try:
            profile = SupplierProfile.objects.get(pk=supplier_id)
        except SupplierProfile.DoesNotExist:
            return Response({'detail': 'Supplier not found.'}, status=status.HTTP_404_NOT_FOUND)
        decision = str(request.data.get('status', '')).upper()
        if decision not in {'APPROVED', 'REJECTED', 'SUSPENDED', 'UNDER_REVIEW'}:
            return Response({'status': 'Choose APPROVED, REJECTED, SUSPENDED, or UNDER_REVIEW.'}, status=status.HTTP_400_BAD_REQUEST)
        profile.verification_status = decision
        profile.rejection_reason = str(request.data.get('rejection_reason', '')).strip() if decision == 'REJECTED' else ''
        profile.reviewed_at = timezone.now()
        profile.save(update_fields=['verification_status', 'rejection_reason', 'reviewed_at', 'updated_at'])
        SupplierNotification.objects.create(
            supplier=profile,
            title=f'Supplier verification {decision.lower().replace("_", " ")}',
            message=profile.rejection_reason or f'Your supplier account is now {decision.lower().replace("_", " ")}.',
            notification_type='SUPPLIER_VERIFICATION',
        )
        return Response(AdminSupplierSerializer(profile).data)


from rest_framework import serializers


class AdminSupplierSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='pk')
    name = serializers.CharField(source='user.first_name')
    email = serializers.EmailField(source='user.email')
    status = serializers.CharField(source='verification_status')
    rejection_reason = serializers.CharField()
    store_name = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    def get_store_name(self, profile):
        try:
            return profile.business.store_name
        except SupplierBusiness.DoesNotExist:
            return ''