import json
import tempfile
import time
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, TestCase

from .models import (
    UserProfile, Product, Order, OrderItem, SupplierProfile, SupplierBusiness,
    SupplierProduct, SupplierInventory, SupplierOrder,
)
from .jwt_utils import encode_jwt
from .email_utils import send_registration_welcome_email, WELCOME_EMAIL_SUBJECT


class AuthApiTests(TestCase):
    def setUp(self):
        self.client = Client()

    def post_json(self, path, payload, headers=None):
        extra = headers or {}
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type='application/json',
            **extra
        )

    def test_register_saves_user_profile_and_returns_token(self):
        response = self.post_json('/api/auth/register/', {
            'name': 'Pankaj Buyer',
            'email': 'Pankaj.Buyer@Example.com',
            'phone': '98765 43210',
            'password': 'StrongPass123',
            'userType': 'buyer',
        })

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['token'])
        self.assertEqual(data['user']['email'], 'pankaj.buyer@example.com')
        self.assertEqual(data['user']['phone'], '9876543210')

        user = User.objects.get(email='pankaj.buyer@example.com')
        self.assertEqual(user.first_name, 'Pankaj Buyer')
        self.assertTrue(user.check_password('StrongPass123'))

        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.phone, '9876543210')
        self.assertEqual(profile.user_type, 'buyer')

    def test_login_requires_registered_account_and_matching_password(self):
        unknown_user = self.post_json('/api/auth/login/', {
            'loginUser': 'new@example.com',
            'password': 'StrongPass123',
        }).json()
        self.assertFalse(unknown_user['success'])

        self.post_json('/api/auth/register/', {
            'name': 'Registered User',
            'email': 'registered@example.com',
            'phone': '9876543210',
            'password': 'StrongPass123',
            'userType': 'buyer',
        })

        wrong_password = self.post_json('/api/auth/login/', {
            'loginUser': 'registered@example.com',
            'password': 'WrongPass123',
        }).json()
        matching_password = self.post_json('/api/auth/login/', {
            'loginUser': 'registered@example.com',
            'password': 'StrongPass123',
        }).json()

        self.assertFalse(wrong_password['success'])
        self.assertTrue(matching_password['success'])

    def test_login_reads_saved_user_by_email_and_phone(self):
        user = User.objects.create_user(
            username='supplier',
            email='supplier@example.com',
            password='StrongPass123',
            first_name='Supplier User'
        )
        UserProfile.objects.create(user=user, phone='9123456780', user_type='supplier')

        email_response = self.post_json('/api/auth/login/', {
            'loginUser': 'SUPPLIER@example.com',
            'password': 'StrongPass123',
        })
        phone_response = self.post_json('/api/auth/login/', {
            'loginUser': '91234 56780',
            'password': 'StrongPass123',
        })

        for response in (email_response, phone_response):
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(data['success'])
            self.assertTrue(data['token'])
            self.assertEqual(data['user']['email'], 'supplier@example.com')
            self.assertEqual(data['user']['phone'], '9123456780')
            self.assertEqual(data['user']['userType'], 'supplier')

    def test_register_rejects_duplicate_email_or_phone(self):
        existing = User.objects.create_user(
            username='existing',
            email='existing@example.com',
            password='StrongPass123',
        )
        UserProfile.objects.create(user=existing, phone='9000000000', user_type='buyer')

        duplicate_email = self.post_json('/api/auth/register/', {
            'name': 'Other User',
            'email': 'EXISTING@example.com',
            'phone': '9111111111',
            'password': 'StrongPass123',
            'userType': 'buyer',
        }).json()
        duplicate_phone = self.post_json('/api/auth/register/', {
            'name': 'Other User',
            'email': 'other@example.com',
            'phone': '90000 00000',
            'password': 'StrongPass123',
            'userType': 'buyer',
        }).json()

        self.assertFalse(duplicate_email['success'])
        self.assertIn('email', duplicate_email['errors'])
        self.assertFalse(duplicate_phone['success'])
        self.assertIn('phone', duplicate_phone['errors'])

    def test_cors_options_preflight(self):
        response = self.client.options(
            '/api/auth/register/',
            HTTP_ORIGIN='http://127.0.0.1:5500',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,authorization'
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Access-Control-Allow-Origin', response.headers)


class SupplierApiTests(TestCase):
    def setUp(self):
        self.client = Client()

    def make_supplier(self, username, status='APPROVED'):
        user = User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            password='StrongPass123',
            first_name=username.title(),
        )
        UserProfile.objects.create(user=user, phone='9876543210', user_type='supplier')
        profile = SupplierProfile.objects.create(user=user, verification_status=status)
        SupplierBusiness.objects.create(supplier=profile, store_name=f'{username} store')
        token = encode_jwt({
            'user_id': user.pk,
            'username': user.username,
            'email': user.email,
            'user_type': 'supplier',
            'exp': time.time() + 3600,
        }, settings.SECRET_KEY)
        return user, profile, token

    def make_product(self, user, sku, status='APPROVED'):
        product = Product.objects.create(
            sku=sku, category='Electronics', name=f'Product {sku}', brand='TestBrand',
            price=1200, discount=0, image=f'https://example.com/{sku}.jpg', in_stock=True,
            supplier=user,
        )
        SupplierProduct.objects.create(product=product, status=status, mrp=1200)
        SupplierInventory.objects.create(product=product, quantity=4)
        return product

    def test_supplier_registration_creates_pending_profile_and_checks_confirmation(self):
        with patch('backend.views.send_registration_welcome_email'):
            mismatch = self.client.post('/api/auth/register/', data=json.dumps({
                'name': 'New Vendor', 'email': 'vendor@example.com', 'phone': '9876543210',
                'password': 'StrongPass123', 'confirmPassword': 'DifferentPass123', 'userType': 'supplier',
            }), content_type='application/json').json()
            self.assertFalse(mismatch['success'])
            self.assertFalse(User.objects.filter(email='vendor@example.com').exists())

            response = self.client.post('/api/supplier/register/', data=json.dumps({
                'name': 'New Vendor', 'email': 'vendor@example.com', 'phone': '9876543210',
                'password': 'StrongPass123', 'confirmPassword': 'StrongPass123', 'userType': 'supplier',
            }), content_type='application/json')
        self.assertTrue(response.json()['success'])
        supplier = SupplierProfile.objects.get(user__email='vendor@example.com')
        self.assertEqual(supplier.verification_status, 'PENDING_VERIFICATION')
        self.assertTrue(SupplierBusiness.objects.filter(supplier=supplier).exists())
        self.assertEqual(self.client.session.get('_auth_user_id'), str(supplier.user_id))

    def test_unverified_supplier_is_limited_to_onboarding(self):
        user, profile, token = self.make_supplier('pending-vendor', 'PENDING_VERIFICATION')
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'}
        denied = self.client.get('/api/supplier/products/', **headers)
        allowed = self.client.get('/api/supplier/onboarding/', **headers)
        anonymous = self.client.get('/api/supplier/onboarding/')
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(anonymous.status_code, 401)

    def test_supplier_cannot_read_another_suppliers_products_or_orders(self):
        supplier_a, profile_a, token_a = self.make_supplier('vendor-a')
        supplier_b, profile_b, token_b = self.make_supplier('vendor-b')
        product_a = self.make_product(supplier_a, 'vendor-a-sku')
        product_b = self.make_product(supplier_b, 'vendor-b-sku')
        order_a = Order.objects.create(
            order_id='#APN-100101', user=supplier_a, subtotal=1200, discount=0,
            total=1200, shipping_address='A address',
        )
        order_b = Order.objects.create(
            order_id='#APN-100102', user=supplier_b, subtotal=1200, discount=0,
            total=1200, shipping_address='B address',
        )
        OrderItem.objects.create(order=order_a, product=product_a, product_name=product_a.name, price=1200, quantity=1)
        OrderItem.objects.create(order=order_b, product=product_b, product_name=product_b.name, price=1200, quantity=1)
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token_a}'}

        products = self.client.get('/api/supplier/products/', **headers).json()['results']
        orders = self.client.get('/api/supplier/orders/', **headers).json()['results']
        other_product = self.client.get('/api/supplier/products/vendor-b-sku/', **headers)
        other_order = self.client.get('/api/supplier/orders/%23APN-100102/', **headers)

        self.assertEqual([item['sku'] for item in products], ['vendor-a-sku'])
        self.assertEqual([item['order_id'] for item in orders], ['#APN-100101'])
        self.assertEqual(other_product.status_code, 404)
        self.assertEqual(other_order.status_code, 404)
        self.assertFalse(SupplierOrder.objects.filter(supplier=profile_a, order=order_b).exists())

    def test_pending_products_are_hidden_and_new_supplier_products_need_approval(self):
        supplier, profile, token = self.make_supplier('catalog-vendor')
        self.make_product(supplier, 'pending-sku', 'PENDING_APPROVAL')
        public_products = self.client.get('/api/products/').json()['products']
        self.assertNotIn('pending-sku', [item['id'] for item in public_products])

        payload = {
            'sku': 'new-pending-sku', 'category': 'Electronics', 'name': 'New Product',
            'brand': 'TestBrand', 'image': 'https://example.com/new.jpg',
            'price': '1000', 'mrp': '1200', 'discount': 5, 'quantity': 3,
        }
        response = self.client.post(
            '/api/supplier/products/', data=json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['status'], 'PENDING_APPROVAL')
        self.assertNotIn('new-pending-sku', [item['id'] for item in self.client.get('/api/products/').json()['products']])

    def test_buyer_cannot_access_supplier_or_admin_supplier_apis(self):
        buyer = User.objects.create_user(username='buyer-api', email='buyer-api@example.com', password='StrongPass123')
        UserProfile.objects.create(user=buyer, phone='9998887776', user_type='buyer')
        token = encode_jwt({'user_id': buyer.pk, 'exp': time.time() + 3600}, settings.SECRET_KEY)
        response = self.client.get('/api/supplier/dashboard/', HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(response.status_code, 403)

    def test_admin_can_review_supplier_and_supplier_is_notified(self):
        supplier, profile, token = self.make_supplier('review-vendor', 'UNDER_REVIEW')
        admin_user = User.objects.create_superuser(
            username='supplier-admin', email='supplier-admin@example.com', password='StrongPass123'
        )
        admin_token = encode_jwt({'user_id': admin_user.pk, 'exp': time.time() + 3600}, settings.SECRET_KEY)
        response = self.client.put(
            f'/api/admin/suppliers/{profile.pk}/',
            data=json.dumps({'status': 'REJECTED', 'rejection_reason': 'Upload a clearer PAN image.'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {admin_token}',
        )
        self.assertEqual(response.status_code, 200)
        profile.refresh_from_db()
        self.assertEqual(profile.verification_status, 'REJECTED')
        self.assertEqual(profile.notifications.get().notification_type, 'SUPPLIER_VERIFICATION')

    def test_kyc_document_download_is_private_to_owner_and_admin(self):
        supplier_a, profile_a, token_a = self.make_supplier('document-owner')
        supplier_b, profile_b, token_b = self.make_supplier('document-outsider')
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                from .models import SupplierDocument
                document = SupplierDocument.objects.create(
                    supplier=profile_a,
                    document_type='KYC_DOCUMENT',
                    file=SimpleUploadedFile('pan-proof.pdf', b'%PDF-1.4 test document', content_type='application/pdf'),
                )
                owner_response = Client()
                owner_response.force_login(supplier_a)
                download = owner_response.get(f'/supplier/documents/{document.pk}/download/')
                self.assertEqual(download.status_code, 200)
                self.assertEqual(b''.join(download.streaming_content), b'%PDF-1.4 test document')

                outsider_response = Client()
                outsider_response.force_login(supplier_b)
                denied = outsider_response.get(f'/supplier/documents/{document.pk}/download/')
                self.assertEqual(denied.status_code, 403)


class OrderApiTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='buyeruser',
            email='buyer@apnashop.com',
            password='StrongPassword123',
            first_name='Buyer Name'
        )
        self.profile = UserProfile.objects.create(
            user=self.user,
            phone='9876543210',
            user_type='buyer'
        )
        self.token = encode_jwt({
            'user_id': self.user.pk,
            'username': self.user.username,
            'email': self.user.email,
            'user_type': 'buyer',
            'exp': time.time() + 3600
        }, settings.SECRET_KEY)

        self.product = Product.objects.create(
            sku='test-sku-1',
            category='Mobiles',
            name='Test Smartphone',
            brand='TestBrand',
            price=15000,
            discount=10,
            rating=4.5,
            image='https://example.com/phone.jpg',
            in_stock=True
        )

    def test_place_order_authenticated_with_formatted_strings(self):
        payload = {
            'cartItems': [
                {
                    'id': 'test-sku-1',
                    'name': 'Test Smartphone',
                    'price': '₹1',
                    'quantity': '2',
                    'image': 'https://example.com/phone.jpg'
                }
            ],
            'shippingInfo': {
                'name': 'Buyer Name',
                'email': 'buyer@apnashop.com',
                'phone': '9876543210',
                'address': 'Flat 101, Galaxy Apts',
                'paymentMethod': 'Cash on Delivery'
            },
            'subtotal': '1',
            'discount': '3,000',
            'total': '1'
        }

        response = self.client.post(
            '/api/orders/place/',
            data=json.dumps(payload),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.token}'
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['orderId'].startswith('#APN-'))

        order = Order.objects.get(order_id=data['orderId'])
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.subtotal, 30000)
        self.assertEqual(order.discount, 3000)
        self.assertEqual(order.total, 27000)
        self.assertEqual(order.items.count(), 1)
        item = order.items.first()
        self.assertEqual(item.price, 15000)
        self.assertEqual(item.quantity, 2)

    def test_place_order_guest_without_email(self):
        payload = {
            'cartItems': [
                {
                    'id': 'test-sku-1',
                    'name': 'Test Smartphone',
                    'price': 15000,
                    'quantity': 1
                }
            ],
            'shippingInfo': {
                'name': 'Guest Customer',
                'email': '',
                'phone': '9998887776',
                'address': '456 Guest Lane',
                'paymentMethod': 'UPI / Net Banking'
            },
            'subtotal': 15000,
            'discount': 0,
            'total': 15000
        }

        response = self.client.post(
            '/api/orders/place/',
            data=json.dumps(payload),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['orderId'])

        order = Order.objects.get(order_id=data['orderId'])
        self.assertIsNotNone(order.user)
        self.assertEqual(order.user.profile.phone, '9998887776')

    def test_user_orders_list(self):
        # Create an order
        Order.objects.create(
            order_id='#APN-999001',
            user=self.user,
            subtotal=15000,
            discount=0,
            total=15000,
            payment_method='Cash on Delivery',
            shipping_address='Flat 101'
        )

        response = self.client.get(
            '/api/orders/',
            HTTP_AUTHORIZATION=f'Bearer {self.token}'
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(len(data['orders']), 1)
        self.assertEqual(data['orders'][0]['orderId'], '#APN-999001')


class EmailNotificationTests(TestCase):
    def setUp(self):
        self.client = Client()
        mail.outbox = []

    def test_send_registration_welcome_email_content_and_headers(self):
        success = send_registration_welcome_email(
            user_email='customer@example.com',
            user_name='Rahul Sharma',
            user_type='buyer',
            username='rahul_s',
            async_send=False
        )
        self.assertTrue(success)
        self.assertEqual(len(mail.outbox), 1)

        sent_mail = mail.outbox[0]
        self.assertEqual(sent_mail.subject, WELCOME_EMAIL_SUBJECT)
        self.assertIn('Welcome to ApnaShop - Registration Successful!', sent_mail.subject)
        self.assertEqual(sent_mail.to, ['customer@example.com'])
        self.assertIn('developerdailybuildup@gmail.com', sent_mail.from_email)
        
        # Check Plaintext content
        self.assertIn('Hello Rahul Sharma', sent_mail.body)
        self.assertIn('rahul_s', sent_mail.body)
        self.assertIn('customer@example.com', sent_mail.body)

        # Check HTML alternative
        self.assertEqual(len(sent_mail.alternatives), 1)
        html_body, mimetype = sent_mail.alternatives[0]
        self.assertEqual(mimetype, 'text/html')
        self.assertIn('Rahul Sharma', html_body)
        self.assertIn('Customer / Buyer', html_body)
        self.assertIn('developerdailybuildup@gmail.com', html_body)

    def test_send_registration_welcome_email_invalid_email_handled(self):
        success = send_registration_welcome_email(
            user_email='invalid-email-string',
            user_name='Test',
            async_send=False
        )
        self.assertFalse(success)
        self.assertEqual(len(mail.outbox), 0)

    def test_register_api_dispatches_welcome_email(self):
        response = self.client.post(
            '/api/auth/register/',
            data=json.dumps({
                'name': 'Priya Patel',
                'email': 'priya.patel@example.com',
                'phone': '9898989898',
                'password': 'StrongPassword123',
                'userType': 'supplier'
            }),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])

        # Wait briefly for thread or check outbox
        time.sleep(0.1)
        self.assertGreaterEqual(len(mail.outbox), 1)
        sent = mail.outbox[-1]
        self.assertEqual(sent.to, ['priya.patel@example.com'])
        self.assertEqual(sent.subject, WELCOME_EMAIL_SUBJECT)


class CatalogAndHealthApiTests(TestCase):
    def test_seed_catalog_and_legacy_sku_resolution(self):
        from .catalog_seed import resolve_product_by_sku, seed_catalog_products
        from .models import Product

        created = seed_catalog_products(per_category=2)
        self.assertEqual(created, 36)
        self.assertEqual(Product.objects.count(), 36)

        # Idempotent re-run should not duplicate records
        seed_catalog_products(per_category=2)
        self.assertEqual(Product.objects.count(), 36)

        resolved_home = resolve_product_by_sku(Product.objects.all(), 'home & kitchen-1')
        self.assertIsNotNone(resolved_home)
        self.assertEqual(resolved_home.sku, 'home-kitchen-1')

        resolved_baby = resolve_product_by_sku(Product.objects.all(), 'baby-products-1')
        self.assertIsNotNone(resolved_baby)
        self.assertEqual(resolved_baby.sku, 'baby-1')

        resolved_pets = resolve_product_by_sku(Product.objects.all(), 'pet-supplies-1')
        self.assertIsNotNone(resolved_pets)
        self.assertEqual(resolved_pets.sku, 'pets-1')

    def test_health_and_product_endpoints(self):
        from .catalog_seed import seed_catalog_products
        from .models import Product

        seed_catalog_products(per_category=2)
        Product.objects.create(
            sku='edge-discount-100',
            category='Mobiles',
            name='Free Promo Item',
            brand='TestBrand',
            price=999,
            discount=100,
            rating='4.5',
            in_stock=True,
        )

        health_res = self.client.get('/api/health/')
        self.assertEqual(health_res.status_code, 200)
        health_data = health_res.json()
        self.assertTrue(health_data['success'])
        self.assertEqual(health_data['status'], 'healthy')
        self.assertIn(health_data['database'], {'sqlite', 'postgresql', 'mysql'})
        self.assertEqual(health_data['products'], 37)

        list_res = self.client.get('/api/products/?category=Mobiles')
        self.assertEqual(list_res.status_code, 200)
        list_data = list_res.json()
        self.assertTrue(list_data['success'])
        self.assertGreaterEqual(len(list_data['products']), 2)

        detail_res = self.client.get('/api/products/home%20%26%20kitchen-1/')
        self.assertEqual(detail_res.status_code, 200)
        self.assertEqual(detail_res.json()['product']['id'], 'home-kitchen-1')

        edge_res = self.client.get('/api/products/edge-discount-100/')
        self.assertEqual(edge_res.status_code, 200)
        self.assertEqual(edge_res.json()['product']['originalPrice'], 999)
