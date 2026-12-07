from django.urls import path
from . import views
from . import supplier_api, supplier_pages

urlpatterns = [
    # Health Endpoint
    path('api/health/', views.health_api, name='health_api'),

    # Auth Endpoints
    path('api/auth/register/', views.register_api, name='register_api'),
    path('api/auth/login/', views.login_api, name='login_api'),
    path('api/auth/logout/', views.logout_api, name='logout_api'),
    path('api/auth/profile/', views.profile_api, name='profile_api'),
    path('api/supplier/register/', views.register_api, name='supplier_register_api'),

    # Product Endpoints
    path('api/products/', views.product_list_api, name='product_list_api'),
    path('api/products/create/', views.product_create_api, name='product_create_api'),
    path('api/products/<str:sku>/delete/', views.product_delete_api, name='product_delete_api'),
    path('api/products/<str:sku>/', views.product_detail_api, name='product_detail_api'),
    path('api/products/<str:sku>/review/', views.add_review_api, name='add_review_api'),

    # Order Endpoints
    path('api/orders/', views.user_orders_api, name='user_orders_api'),
    path('api/orders/place/', views.place_order_api, name='place_order_api'),

    # Admin Endpoints
    path('api/admin/users/', views.admin_users_list_api, name='admin_users_list_api'),
    path('api/admin/users/create/', views.admin_user_create_api, name='admin_user_create_api'),
    path('api/admin/users/<int:user_id>/update/', views.admin_user_update_api, name='admin_user_update_api'),
    path('api/admin/users/<int:user_id>/delete/', views.admin_user_delete_api, name='admin_user_delete_api'),

    # Supplier APIs
    path('api/supplier/profile/', supplier_api.SupplierProfileAPI.as_view(), name='supplier_profile_api'),
    path('api/supplier/settings/', supplier_api.SupplierSettingsAPI.as_view(), name='supplier_settings_api'),
    path('api/supplier/password/', supplier_api.SupplierPasswordAPI.as_view(), name='supplier_password_api'),
    path('api/supplier/onboarding/', supplier_api.SupplierOnboardingAPI.as_view(), name='supplier_onboarding_api'),
    path('api/supplier/store/', supplier_api.SupplierStoreAPI.as_view(), name='supplier_store_api'),
    path('api/supplier/dashboard/', supplier_api.SupplierDashboardAPI.as_view(), name='supplier_dashboard_api'),
    path('api/supplier/products/', supplier_api.SupplierProductsAPI.as_view(), name='supplier_products_api'),
    path('api/supplier/products/<str:sku>/', supplier_api.SupplierProductDetailAPI.as_view(), name='supplier_product_detail_api'),
    path('api/supplier/inventory/', supplier_api.SupplierInventoryAPI.as_view(), name='supplier_inventory_api'),
    path('api/supplier/inventory/<int:inventory_id>/', supplier_api.SupplierInventoryDetailAPI.as_view(), name='supplier_inventory_detail_api'),
    path('api/supplier/orders/', supplier_api.SupplierOrdersAPI.as_view(), name='supplier_orders_api'),
    path('api/supplier/orders/<str:order_id>/', supplier_api.SupplierOrderDetailAPI.as_view(), name='supplier_order_detail_api'),
    path('api/supplier/orders/<str:order_id>/status/', supplier_api.SupplierOrderDetailAPI.as_view(), name='supplier_order_status_api'),
    path('api/supplier/returns/', supplier_api.SupplierReturnsAPI.as_view(), name='supplier_returns_api'),
    path('api/supplier/returns/<int:return_id>/', supplier_api.SupplierReturnsAPI.as_view(), name='supplier_return_detail_api'),
    path('api/supplier/earnings/', supplier_api.SupplierEarningsAPI.as_view(), name='supplier_earnings_api'),
    path('api/supplier/payments/', supplier_api.SupplierPaymentsAPI.as_view(), name='supplier_payments_api'),
    path('api/supplier/reviews/', supplier_api.SupplierReviewsAPI.as_view(), name='supplier_reviews_api'),
    path('api/supplier/offers/', supplier_api.SupplierOffersAPI.as_view(), name='supplier_offers_api'),
    path('api/supplier/offers/<int:offer_id>/', supplier_api.SupplierOfferDetailAPI.as_view(), name='supplier_offer_detail_api'),
    path('api/supplier/analytics/', supplier_api.SupplierAnalyticsAPI.as_view(), name='supplier_analytics_api'),
    path('api/supplier/notifications/', supplier_api.SupplierNotificationsAPI.as_view(), name='supplier_notifications_api'),
    path('api/supplier/notifications/<int:notification_id>/read/', supplier_api.SupplierNotificationsAPI.as_view(), name='supplier_notification_read_api'),
    path('api/supplier/verification/', supplier_api.SupplierVerificationAPI.as_view(), name='supplier_verification_api'),
    path('api/admin/suppliers/', supplier_api.AdminSupplierReviewAPI.as_view(), name='admin_suppliers_api'),
    path('api/admin/suppliers/<int:supplier_id>/', supplier_api.AdminSupplierReviewAPI.as_view(), name='admin_supplier_review_api'),

    # Supplier pages
    path('supplier/access-required/', supplier_pages.supplier_access_required, name='supplier_access_required'),
    path('supplier/documents/<int:document_id>/download/', supplier_pages.supplier_document_download, name='supplier_document_download'),
    path('supplier/onboarding/', supplier_pages.supplier_onboarding_page, name='supplier_onboarding_page'),
    path('supplier/<str:section>/', supplier_pages.supplier_section, name='supplier_section'),
]
