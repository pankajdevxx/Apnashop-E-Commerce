from pathlib import Path
from decimal import Decimal

from django.urls import reverse
from rest_framework import serializers

from .models import (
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
    SupplierReturn,
)


ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png'}
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024


class SupplierBusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierBusiness
        exclude = ('supplier',)
        read_only_fields = ('updated_at',)

    def validate_logo(self, value):
        return self._validate_store_file(value)

    def validate_banner(self, value):
        return self._validate_store_file(value)

    @staticmethod
    def _validate_store_file(value):
        if value and (Path(value.name).suffix.lower() not in {'.jpg', '.jpeg', '.png', '.webp'} or value.size > MAX_DOCUMENT_SIZE):
            raise serializers.ValidationError('Store images must be JPG, PNG, or WEBP and 10 MB or smaller.')
        return value


class SupplierBankAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierBankAccount
        exclude = ('supplier',)
        read_only_fields = ('updated_at',)


class SupplierDocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = SupplierDocument
        fields = ('id', 'document_type', 'file', 'download_url', 'uploaded_at')
        read_only_fields = ('uploaded_at',)

    def get_download_url(self, instance):
        return reverse('supplier_document_download', kwargs={'document_id': instance.pk})

    def validate_file(self, value):
        extension = Path(value.name).suffix.lower()
        if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
            raise serializers.ValidationError('Upload a PDF, JPG, JPEG, or PNG file.')
        if value.size > MAX_DOCUMENT_SIZE:
            raise serializers.ValidationError('Documents must be 10 MB or smaller.')
        return value


class SupplierProductWriteSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=100)
    category = serializers.CharField(max_length=100)
    subcategory = serializers.CharField(max_length=100, required=False, allow_blank=True)
    name = serializers.CharField(max_length=255)
    brand = serializers.CharField(max_length=100)
    description = serializers.CharField(required=False, allow_blank=True)
    image = serializers.URLField()
    image_urls = serializers.ListField(child=serializers.URLField(), required=False, allow_empty=True)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    mrp = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    discount = serializers.IntegerField(min_value=0, max_value=100, required=False, default=0)
    quantity = serializers.IntegerField(min_value=0, required=False, default=0)
    barcode = serializers.CharField(max_length=100, required=False, allow_blank=True)
    weight = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0, required=False, default=0)
    dimensions = serializers.DictField(required=False, default=dict)
    color = serializers.CharField(max_length=80, required=False, allow_blank=True)
    size = serializers.CharField(max_length=80, required=False, allow_blank=True)
    specifications = serializers.DictField(required=False, default=dict)
    tax_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False, default=0)
    return_policy = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_sku(self, value):
        queryset = Product.objects.filter(sku=value).exclude(sku=self.context.get('current_sku'))
        if queryset.exists():
            raise serializers.ValidationError('This SKU is already in use.')
        return value

    def validate(self, attrs):
        mrp = attrs.get('mrp')
        price = attrs.get('price')
        if mrp is not None and price is not None and mrp < price:
            raise serializers.ValidationError({'mrp': 'MRP must be greater than or equal to the sale price.'})
        if price is not None and price != price.to_integral_value():
            raise serializers.ValidationError({'price': 'Price must be a whole number of rupees.'})
        return attrs


class SupplierProductReadSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source='product.sku', read_only=True)
    name = serializers.CharField(source='product.name', read_only=True)
    category = serializers.CharField(source='product.category', read_only=True)
    brand = serializers.CharField(source='product.brand', read_only=True)
    price = serializers.IntegerField(source='product.price', read_only=True)
    discount = serializers.IntegerField(source='product.discount', read_only=True)
    image = serializers.URLField(source='product.image', read_only=True)
    quantity = serializers.IntegerField(source='product.supplier_inventory.quantity', read_only=True)

    class Meta:
        model = SupplierProduct
        fields = (
            'sku', 'name', 'category', 'subcategory', 'brand', 'description', 'image',
            'image_urls', 'price', 'mrp', 'discount', 'quantity', 'barcode', 'weight',
            'dimensions', 'color', 'size', 'specifications', 'tax_percent', 'return_policy',
            'status', 'rejection_reason', 'created_at', 'updated_at',
        )


class SupplierInventorySerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source='product.sku', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)
    status = serializers.CharField(source='stock_status', read_only=True)

    class Meta:
        model = SupplierInventory
        fields = ('id', 'sku', 'product_name', 'quantity', 'low_stock_threshold', 'status', 'updated_at')
        read_only_fields = ('id', 'updated_at')


class SupplierOrderSerializer(serializers.ModelSerializer):
    order_id = serializers.CharField(source='order.order_id', read_only=True)
    date = serializers.DateTimeField(source='order.date', read_only=True)
    shipping_address = serializers.CharField(source='order.shipping_address', read_only=True)
    payment_method = serializers.CharField(source='order.payment_method', read_only=True)
    items = serializers.SerializerMethodField()

    class Meta:
        model = SupplierOrder
        fields = (
            'id', 'order_id', 'date', 'status', 'shipping_address', 'payment_method', 'items',
            'courier_partner', 'tracking_number', 'shipping_charges', 'package_weight', 'estimated_delivery',
        )

    def get_items(self, fulfillment):
        rows = fulfillment.order.items.filter(product__supplier=fulfillment.supplier.user).select_related('product')
        return [{
            'sku': row.product.sku if row.product else '',
            'name': row.product_name,
            'price': row.price,
            'quantity': row.quantity,
        } for row in rows]


class SupplierReturnSerializer(serializers.ModelSerializer):
    order_id = serializers.CharField(source='fulfillment.order.order_id', read_only=True)
    product_name = serializers.CharField(source='order_item.product_name', read_only=True)
    customer = serializers.CharField(source='fulfillment.order.user.first_name', read_only=True)

    class Meta:
        model = SupplierReturn
        fields = ('id', 'order_id', 'product_name', 'customer', 'reason', 'status', 'resolution_note', 'requested_at', 'updated_at')
        read_only_fields = ('id', 'requested_at', 'updated_at')


class SupplierPaymentSerializer(serializers.ModelSerializer):
    order_id = serializers.CharField(source='order.order_id', read_only=True)

    class Meta:
        model = SupplierPayment
        fields = ('id', 'order_id', 'gross_amount', 'commission', 'net_amount', 'status', 'payment_date', 'settlement_date', 'reference')


class SupplierOfferSerializer(serializers.ModelSerializer):
    sku = serializers.SlugRelatedField(source='product', slug_field='sku', queryset=Product.objects.all())

    class Meta:
        model = SupplierOffer
        fields = ('id', 'sku', 'offer_type', 'title', 'coupon_code', 'discount_percent', 'sale_price', 'starts_at', 'ends_at', 'active', 'created_at')
        read_only_fields = ('id', 'created_at')

    def validate(self, attrs):
        request = self.context.get('request')
        product = attrs.get('product', getattr(self.instance, 'product', None))
        if request and product and product.supplier_id != request.user.id:
            raise serializers.ValidationError({'sku': 'You can only offer discounts on your own products.'})
        sale_price = attrs.get('sale_price')
        if product and sale_price is not None:
            try:
                mrp = product.supplier_details.mrp
            except SupplierProduct.DoesNotExist:
                mrp = Decimal(product.price)
            if sale_price < 0 or sale_price > mrp or sale_price > product.price:
                raise serializers.ValidationError({'sale_price': 'Sale price must be non-negative and cannot exceed the product price or MRP.'})
        if attrs.get('starts_at') and attrs.get('ends_at') and attrs['ends_at'] <= attrs['starts_at']:
            raise serializers.ValidationError({'ends_at': 'End time must be after start time.'})
        return attrs


class SupplierNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierNotification
        exclude = ('supplier',)
        read_only_fields = ('title', 'message', 'notification_type', 'created_at')