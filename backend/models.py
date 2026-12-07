from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.contrib.auth.models import User

# User profile extending built-in User with ApnaShop fields
class UserProfile(models.Model):
    USER_TYPE_CHOICES = (
        ('buyer', 'Buyer'),
        ('supplier', 'Supplier'),
        ('admin', 'Admin'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=20)
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES, default='buyer')
    address = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.user.username} ({self.get_user_type_display()})"

# Product Model
class Product(models.Model):
    sku = models.CharField(max_length=100, primary_key=True)  # e.g., 'mobiles-15'
    category = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    brand = models.CharField(max_length=100)
    price = models.IntegerField()  # Price in INR
    discount = models.IntegerField(default=0)  # discount percentage
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=5.0)
    image = models.URLField(max_length=500)
    in_stock = models.BooleanField(default=True)
    supplier = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='supplied_products')

    def __str__(self):
        return self.name

# Order Model
class Order(models.Model):
    order_id = models.CharField(max_length=50, primary_key=True)  # e.g. '#APN-123456'
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, default='Processing')
    subtotal = models.IntegerField()
    discount = models.IntegerField(default=0)
    total = models.IntegerField()
    payment_method = models.CharField(max_length=100, default='Cash on Delivery')
    shipping_address = models.TextField()

    def __str__(self):
        return self.order_id

# OrderItem Model
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField(max_length=255)
    price = models.IntegerField()
    quantity = models.IntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"

# Review Model
class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    name = models.CharField(max_length=100)
    email = models.EmailField()
    rating = models.IntegerField(default=5)
    comment = models.TextField()
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.name} for {self.product.name}"


class SupplierProfile(models.Model):
    VERIFICATION_STATUSES = (
        ('PENDING_VERIFICATION', 'Pending verification'),
        ('UNDER_REVIEW', 'Under review'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='supplier_profile')
    verification_status = models.CharField(max_length=24, choices=VERIFICATION_STATUSES, default='PENDING_VERIFICATION')
    rejection_reason = models.TextField(blank=True)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    notify_orders = models.BooleanField(default=True)
    notify_products = models.BooleanField(default=True)
    notify_payments = models.BooleanField(default=True)
    notify_reviews = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Supplier {self.user.username} ({self.verification_status})"


class SupplierBusiness(models.Model):
    BUSINESS_TYPES = (
        ('INDIVIDUAL', 'Individual'),
        ('PROPRIETORSHIP', 'Proprietorship'),
        ('PARTNERSHIP', 'Partnership'),
        ('PRIVATE_LIMITED', 'Private Limited'),
        ('OTHER', 'Other'),
    )
    supplier = models.OneToOneField(SupplierProfile, on_delete=models.CASCADE, related_name='business')
    store_name = models.CharField(max_length=160, blank=True)
    business_type = models.CharField(max_length=24, choices=BUSINESS_TYPES, blank=True)
    business_email = models.EmailField(blank=True)
    business_phone = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    logo = models.FileField(upload_to='suppliers/logos/', blank=True)
    banner = models.FileField(upload_to='suppliers/banners/', blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=12, blank=True)
    country = models.CharField(max_length=100, default='India')
    pickup_address = models.TextField(blank=True)
    return_address = models.TextField(blank=True)
    pan_number = models.CharField(max_length=20, blank=True)
    gstin = models.CharField(max_length=20, blank=True)
    business_registration_number = models.CharField(max_length=80, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.store_name or self.supplier.user.username


class SupplierDocument(models.Model):
    DOCUMENT_TYPES = (
        ('KYC_DOCUMENT', 'KYC document'),
        ('BUSINESS_PROOF', 'Business proof'),
        ('ADDRESS_PROOF', 'Address proof'),
    )
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPES)
    file = models.FileField(upload_to='suppliers/documents/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_document_type_display()} - {self.supplier.user.username}"


class SupplierBankAccount(models.Model):
    supplier = models.OneToOneField(SupplierProfile, on_delete=models.CASCADE, related_name='bank_account')
    account_holder_name = models.CharField(max_length=160, blank=True)
    bank_name = models.CharField(max_length=160, blank=True)
    account_number = models.CharField(max_length=40, blank=True)
    ifsc_code = models.CharField(max_length=20, blank=True)
    upi_id = models.CharField(max_length=120, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Bank account - {self.supplier.user.username}"


class SupplierProduct(models.Model):
    STATUSES = (
        ('DRAFT', 'Draft'),
        ('PENDING_APPROVAL', 'Pending approval'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('OUT_OF_STOCK', 'Out of stock'),
        ('DISABLED', 'Disabled'),
    )
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='supplier_details')
    subcategory = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    barcode = models.CharField(max_length=100, blank=True)
    image_urls = models.JSONField(default=list, blank=True)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    weight = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    dimensions = models.JSONField(default=dict, blank=True)
    color = models.CharField(max_length=80, blank=True)
    size = models.CharField(max_length=80, blank=True)
    specifications = models.JSONField(default=dict, blank=True)
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    return_policy = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default='PENDING_APPROVAL')
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.product.name} ({self.status})"


class SupplierInventory(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='supplier_inventory')
    quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def stock_status(self):
        if self.quantity == 0:
            return 'OUT_OF_STOCK'
        threshold = self.low_stock_threshold or self.product.supplier.supplier_profile.low_stock_threshold
        return 'LOW_STOCK' if self.quantity <= threshold else 'IN_STOCK'

    def __str__(self):
        return f"{self.product.sku}: {self.quantity}"


class SupplierStockMovement(models.Model):
    inventory = models.ForeignKey(SupplierInventory, on_delete=models.CASCADE, related_name='movements')
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    quantity_change = models.IntegerField()
    reason = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.inventory.product.sku}: {self.quantity_change:+d}"


class SupplierOrder(models.Model):
    STATUSES = (
        ('NEW', 'New'),
        ('CONFIRMED', 'Confirmed'),
        ('PROCESSING', 'Processing'),
        ('PACKED', 'Packed'),
        ('SHIPPED', 'Shipped'),
        ('DELIVERED', 'Delivered'),
        ('CANCELLED', 'Cancelled'),
        ('RETURN_REQUESTED', 'Return requested'),
        ('RETURNED', 'Returned'),
        ('REFUNDED', 'Refunded'),
    )
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='supplier_fulfillments')
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name='orders')
    status = models.CharField(max_length=20, choices=STATUSES, default='NEW')
    courier_partner = models.CharField(max_length=120, blank=True)
    tracking_number = models.CharField(max_length=120, blank=True)
    shipping_charges = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    package_weight = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    estimated_delivery = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['order', 'supplier'], name='unique_supplier_order')]

    def __str__(self):
        return f"{self.order.order_id} - {self.supplier.user.username}"


class SupplierReturn(models.Model):
    STATUSES = (
        ('RETURN_REQUESTED', 'Return requested'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('PRODUCT_RECEIVED', 'Product received'),
        ('REFUND_INITIATED', 'Refund initiated'),
        ('REFUND_COMPLETED', 'Refund completed'),
    )
    fulfillment = models.ForeignKey(SupplierOrder, on_delete=models.CASCADE, related_name='returns')
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='supplier_returns')
    reason = models.TextField()
    status = models.CharField(max_length=24, choices=STATUSES, default='RETURN_REQUESTED')
    resolution_note = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Return for {self.fulfillment.order.order_id}"


class SupplierPayment(models.Model):
    STATUSES = (
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
    )
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name='payments')
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='supplier_payments')
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    commission = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=STATUSES, default='PENDING')
    payment_date = models.DateTimeField(null=True, blank=True)
    settlement_date = models.DateTimeField(null=True, blank=True)
    reference = models.CharField(max_length=120, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['supplier', 'order'], name='unique_supplier_payment_order')]

    def __str__(self):
        return f"{self.order.order_id} - {self.supplier.user.username}"


class SupplierOffer(models.Model):
    OFFER_TYPES = (
        ('PRODUCT_DISCOUNT', 'Product discount'),
        ('COUPON', 'Coupon'),
        ('PROMOTIONAL', 'Promotional offer'),
        ('FLASH_SALE', 'Flash sale'),
    )
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name='offers')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='supplier_offers')
    offer_type = models.CharField(max_length=20, choices=OFFER_TYPES, default='PRODUCT_DISCOUNT')
    title = models.CharField(max_length=160)
    coupon_code = models.CharField(max_length=40, blank=True)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class SupplierNotification(models.Model):
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=160)
    message = models.TextField()
    notification_type = models.CharField(max_length=40, default='ADMIN_MESSAGE')
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.supplier.user.username}"
