from django.contrib import admin
from django.utils import timezone
from django.contrib import messages

from .models import (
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
)


@admin.register(SupplierProfile)
class SupplierProfileAdmin(admin.ModelAdmin):
	list_display = ('user', 'verification_status', 'created_at', 'submitted_at', 'reviewed_at')
	list_filter = ('verification_status', 'created_at')
	search_fields = ('user__username', 'user__email', 'user__first_name', 'business__store_name', 'business__gstin')
	readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'reviewed_at')
	actions = ('approve_suppliers', 'mark_under_review', 'suspend_suppliers')

	@admin.action(description='Approve selected suppliers')
	def approve_suppliers(self, request, queryset):
		queryset.update(verification_status='APPROVED', rejection_reason='', reviewed_at=timezone.now())
		for profile in queryset:
			SupplierNotification.objects.create(
				supplier=profile, title='Supplier verification approved',
				message='Your supplier account has been approved.', notification_type='SUPPLIER_VERIFICATION',
			)
		self.message_user(request, 'Selected suppliers approved.', messages.SUCCESS)

	@admin.action(description='Move selected suppliers under review')
	def mark_under_review(self, request, queryset):
		queryset.update(verification_status='UNDER_REVIEW', reviewed_at=timezone.now())
		self.message_user(request, 'Selected suppliers moved under review.', messages.SUCCESS)

	@admin.action(description='Suspend selected suppliers')
	def suspend_suppliers(self, request, queryset):
		queryset.update(verification_status='SUSPENDED', reviewed_at=timezone.now())
		self.message_user(request, 'Selected suppliers suspended.', messages.WARNING)


@admin.register(SupplierProduct)
class SupplierProductAdmin(admin.ModelAdmin):
	list_display = ('product', 'supplier_name', 'status', 'rejection_reason', 'created_at')
	list_filter = ('status', 'created_at')
	search_fields = ('product__sku', 'product__name', 'product__supplier__email')
	list_editable = ('status', 'rejection_reason')
	readonly_fields = ('created_at', 'updated_at')
	actions = ('approve_products', 'reject_products')

	@admin.display(description='Supplier')
	def supplier_name(self, obj):
		return obj.product.supplier.get_full_name() or obj.product.supplier.email

	@admin.action(description='Approve selected products')
	def approve_products(self, request, queryset):
		products = list(queryset.select_related('product__supplier'))
		queryset.update(status='APPROVED', rejection_reason='')
		for product in products:
			supplier = getattr(product.product.supplier, 'supplier_profile', None)
			if supplier and supplier.notify_products:
				SupplierNotification.objects.create(
					supplier=supplier, title='Product approved',
					message=f'{product.product.name} is now approved and can appear in the store.',
					notification_type='PRODUCT_APPROVED',
				)
		self.message_user(request, 'Selected products approved.', messages.SUCCESS)

	@admin.action(description='Reject selected products (set reason on each record)')
	def reject_products(self, request, queryset):
		products = list(queryset.select_related('product__supplier'))
		queryset.update(status='REJECTED')
		for product in products:
			supplier = getattr(product.product.supplier, 'supplier_profile', None)
			if supplier and supplier.notify_products:
				SupplierNotification.objects.create(
					supplier=supplier, title='Product rejected',
					message=product.rejection_reason or f'{product.product.name} needs changes before approval.',
					notification_type='PRODUCT_REJECTED',
				)
		self.message_user(request, 'Selected products rejected. Add rejection details to each product record.', messages.WARNING)


@admin.register(SupplierBusiness)
class SupplierBusinessAdmin(admin.ModelAdmin):
	list_display = ('store_name', 'supplier', 'business_type', 'business_email', 'city', 'state')
	search_fields = ('store_name', 'supplier__user__email', 'gstin', 'pan_number')


@admin.register(SupplierDocument)
class SupplierDocumentAdmin(admin.ModelAdmin):
	list_display = ('supplier', 'document_type', 'uploaded_at')
	list_filter = ('document_type', 'uploaded_at')
	search_fields = ('supplier__user__email', 'supplier__user__username')
	readonly_fields = ('uploaded_at',)


@admin.register(SupplierBankAccount)
class SupplierBankAccountAdmin(admin.ModelAdmin):
	list_display = ('supplier', 'account_holder_name', 'bank_name', 'ifsc_code')
	search_fields = ('supplier__user__email', 'account_holder_name', 'bank_name', 'ifsc_code')


@admin.register(SupplierInventory)
class SupplierInventoryAdmin(admin.ModelAdmin):
	list_display = ('product', 'quantity', 'low_stock_threshold', 'updated_at')
	search_fields = ('product__sku', 'product__name', 'product__supplier__email')


@admin.register(SupplierStockMovement)
class SupplierStockMovementAdmin(admin.ModelAdmin):
	list_display = ('inventory', 'quantity_change', 'changed_by', 'created_at')
	list_filter = ('created_at',)
	search_fields = ('inventory__product__sku', 'inventory__product__name', 'reason')
	readonly_fields = ('created_at',)


@admin.register(SupplierOrder)
class SupplierOrderAdmin(admin.ModelAdmin):
	list_display = ('order', 'supplier', 'status', 'courier_partner', 'tracking_number', 'updated_at')
	list_filter = ('status', 'updated_at')
	search_fields = ('order__order_id', 'supplier__user__email', 'tracking_number')


@admin.register(SupplierReturn)
class SupplierReturnAdmin(admin.ModelAdmin):
	list_display = ('fulfillment', 'order_item', 'status', 'requested_at')
	list_filter = ('status', 'requested_at')
	search_fields = ('fulfillment__order__order_id', 'fulfillment__supplier__user__email')


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
	list_display = ('order', 'supplier', 'gross_amount', 'commission', 'net_amount', 'status', 'settlement_date')
	list_filter = ('status', 'settlement_date')
	search_fields = ('order__order_id', 'supplier__user__email', 'reference')

	def save_model(self, request, obj, form, change):
		previous_status = None
		if change:
			previous_status = SupplierPayment.objects.get(pk=obj.pk).status
		super().save_model(request, obj, form, change)
		if obj.status == 'PAID' and previous_status != 'PAID' and obj.supplier.notify_payments:
			SupplierNotification.objects.create(
				supplier=obj.supplier, title='Payment released',
				message=f'Payment for order {obj.order.order_id} has been released.',
				notification_type='PAYMENT_RELEASED',
			)


@admin.register(SupplierOffer)
class SupplierOfferAdmin(admin.ModelAdmin):
	list_display = ('title', 'supplier', 'product', 'offer_type', 'discount_percent', 'sale_price', 'active', 'starts_at', 'ends_at')
	list_filter = ('active', 'starts_at', 'ends_at')
	search_fields = ('title', 'coupon_code', 'product__sku', 'supplier__user__email')


@admin.register(SupplierNotification)
class SupplierNotificationAdmin(admin.ModelAdmin):
	list_display = ('title', 'supplier', 'notification_type', 'read_at', 'created_at')
	list_filter = ('notification_type', 'read_at', 'created_at')
	search_fields = ('title', 'supplier__user__email', 'message')
