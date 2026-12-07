import json
import random
import time
from functools import wraps
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.db.models import Q, Avg
from django.http import JsonResponse, HttpResponse, Http404
from django.utils.crypto import get_random_string
from django.views.decorators.csrf import csrf_exempt

from .models import (
    UserProfile, Product, Order, OrderItem, Review, SupplierProfile, SupplierBusiness,
    SupplierBankAccount, SupplierInventory, SupplierStockMovement, SupplierOrder, SupplierNotification,
)
from .forms import (
    UserRegistrationForm, UserLoginForm, UserProfileForm, 
    ProductForm, ReviewForm, OrderForm
)
from .catalog_seed import ensure_catalog_seeded, resolve_product_by_sku
from .jwt_utils import encode_jwt, decode_jwt
from .email_utils import send_registration_welcome_email


# Helper sanitizers
def _clean_text(value):
    return str(value or '').strip()

def _clean_email(value):
    return _clean_text(value).lower()

def _clean_phone(value):
    return ''.join(ch for ch in _clean_text(value) if ch.isdigit())

def _clean_int(value, default=0):
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return int(round(value))
    clean_str = ''.join(c for c in str(value) if c.isdigit() or c in '.-')
    try:
        return int(round(float(clean_str)))
    except (ValueError, TypeError):
        return default

def _clean_float(value, default=0.0):
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    clean_str = ''.join(c for c in str(value) if c.isdigit() or c in '.-')
    try:
        return float(clean_str)
    except (ValueError, TypeError):
        return default


# CORS & Method wrapper to handle preflight OPTIONS and JSON Responses
def api_view(allowed_methods):
    def decorator(view_func):
        @csrf_exempt
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            origin = request.headers.get('Origin') or request.META.get('HTTP_ORIGIN') or '*'
            
            # Handle Preflight OPTIONS
            if request.method == 'OPTIONS':
                response = HttpResponse()
                response['Access-Control-Allow-Origin'] = origin
                response['Access-Control-Allow-Methods'] = ', '.join(allowed_methods) + ', OPTIONS'
                response['Access-Control-Allow-Headers'] = 'Content-Type, X-CSRFToken, Authorization, Accept, Origin, User-Agent, X-Requested-With'
                if origin != '*':
                    response['Access-Control-Allow-Credentials'] = 'true'
                return response
            
            if request.method not in allowed_methods:
                response = JsonResponse({'success': False, 'error': f'Method {request.method} not allowed'}, status=405)
                response['Access-Control-Allow-Origin'] = origin
                return response
            
            # Parse Request Data (JSON or POST/GET)
            request.data = {}
            if request.content_type and request.content_type.split(';')[0] == 'application/json':
                try:
                    request.data = json.loads(request.body.decode('utf-8')) if request.body else {}
                except Exception:
                    request.data = {}
            else:
                if request.method == 'GET':
                    request.data = {k: v for k, v in request.GET.items()}
                else:
                    request.data = {k: v for k, v in request.POST.items()}
            
            # Try to authenticate using JWT Authorization header
            auth_header = request.headers.get('Authorization') or request.META.get('HTTP_AUTHORIZATION')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ', 1)[1].strip()
                if token and token != 'null' and token != 'undefined':
                    try:
                        payload = decode_jwt(token, settings.SECRET_KEY)
                        user_id = payload.get('user_id')
                        if user_id:
                            request.user = User.objects.get(pk=user_id)
                    except Exception:
                        # If invalid/expired token, request.user remains AnonymousUser
                        pass

            # Execute original view function
            try:
                response = view_func(request, *args, **kwargs)
                if not isinstance(response, HttpResponse):
                    response = JsonResponse(response)
            except Exception as e:
                response = JsonResponse({'success': False, 'error': str(e)}, status=500)
                
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Methods'] = ', '.join(allowed_methods) + ', OPTIONS'
            response['Access-Control-Allow-Headers'] = 'Content-Type, X-CSRFToken, Authorization, Accept, Origin, User-Agent, X-Requested-With'
            if origin != '*':
                response['Access-Control-Allow-Credentials'] = 'true'
            return response
        return _wrapped_view
    return decorator


# --- AUTH API VIEWS ---

def _build_unique_username(email, name):
    username = email.split('@')[0] if email and '@' in email else name.replace(' ', '_').lower()
    username = _clean_text(username) or 'user'
    username = username[:140]
    orig_username = username
    counter = 1
    while User.objects.filter(username=username).exists():
        username = f"{orig_username}{counter}"
        counter += 1
    return username

def _serialize_user(user, profile):
    data = {
        'name': user.first_name or user.username,
        'email': user.email,
        'phone': profile.phone if profile else '',
        'userType': profile.user_type if profile else 'buyer',
        'address': profile.address if profile else ''
    }
    if profile and profile.user_type == 'supplier' and hasattr(user, 'supplier_profile'):
        data['supplierStatus'] = user.supplier_profile.verification_status
    return data

def _build_auth_response(user, profile, message):
    token_payload = {
        'user_id': user.pk,
        'username': user.username,
        'email': user.email,
        'user_type': profile.user_type if profile else 'buyer',
        'exp': time.time() + 86400  # 24 hours
    }
    token = encode_jwt(token_payload, settings.SECRET_KEY)
    return {
        'success': True,
        'message': message,
        'token': token,
        'user': _serialize_user(user, profile)
    }

@api_view(['POST'])
def register_api(request):
    data = request.data
    name = _clean_text(data.get('name'))
    email = _clean_email(data.get('email'))
    phone = _clean_phone(data.get('phone'))
    username = _build_unique_username(email, name)

    form_data = {
        'username': username,
        'email': email,
        'phone': phone,
        'password': data.get('password') or '',
        'confirm_password': data.get('confirmPassword') or '',
        'user_type': data.get('userType') or 'buyer'
    }
    
    form = UserRegistrationForm(form_data)
    if form.is_valid():
        with transaction.atomic():
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                first_name=name
            )
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    'phone': form.cleaned_data['phone'],
                    'user_type': form.cleaned_data['user_type'],
                    'address': ''
                }
            )
            if form.cleaned_data['user_type'] == 'supplier':
                supplier_profile, _ = SupplierProfile.objects.get_or_create(user=user)
                SupplierBusiness.objects.get_or_create(supplier=supplier_profile)
                SupplierBankAccount.objects.get_or_create(supplier=supplier_profile)
        
        # Dispatch registration welcome email (asynchronously)
        send_registration_welcome_email(
            user_email=form.cleaned_data['email'],
            user_name=name,
            user_type=form.cleaned_data['user_type'],
            username=user.username,
            async_send=True
        )
        
        # Log user in if session is available
        if form.cleaned_data['user_type'] == 'supplier' and hasattr(request, 'session'):
            try:
                login(request, user)
            except Exception:
                pass
        return _build_auth_response(user, profile, 'Registration successful!')
    else:
        errors = {field: error_list[0] for field, error_list in form.errors.items()}
        return {'success': False, 'errors': errors}

@api_view(['POST'])
def login_api(request):
    data = request.data
    login_user = _clean_text(data.get('loginUser'))  # can be email or phone or username
    password = data.get('password') or ''
    requested_user_type = data.get('userType')

    # Find User by email or phone or username
    user = None
    if '@' in login_user:
        user = User.objects.filter(email__iexact=login_user).first()
    else:
        # Search by phone in UserProfile
        phone = _clean_phone(login_user)
        phone_query = Q(phone=login_user)
        if phone:
            phone_query |= Q(phone=phone)
        profile = UserProfile.objects.select_related('user').filter(phone_query).first()
        if profile:
            user = profile.user
            
    if not user:
        user = User.objects.filter(username__iexact=login_user).first()

    if user:
        # Authenticate
        authenticated_user = authenticate(username=user.username, password=password)
        if authenticated_user:
            profile, _ = UserProfile.objects.get_or_create(
                user=authenticated_user,
                defaults={
                    'user_type': 'buyer' if not (authenticated_user.is_staff or authenticated_user.is_superuser) else 'admin',
                    'phone': '',
                    'address': ''
                }
            )
            if profile.user_type == 'supplier':
                supplier_profile, _ = SupplierProfile.objects.get_or_create(user=authenticated_user)
                SupplierBusiness.objects.get_or_create(supplier=supplier_profile)
                SupplierBankAccount.objects.get_or_create(supplier=supplier_profile)
            if not requested_user_type or profile.user_type == requested_user_type:
                if hasattr(request, 'session'):
                    try:
                        login(request, authenticated_user)
                    except Exception:
                        pass
                display_name = authenticated_user.first_name or authenticated_user.username
                return _build_auth_response(authenticated_user, profile, f"Welcome back, {display_name}!")
            else:
                return {'success': False, 'error': f"Account found but not registered as a {requested_user_type}."}
    
    return {'success': False, 'error': 'Invalid credentials!'}

@api_view(['POST'])
def logout_api(request):
    if hasattr(request, 'session'):
        try:
            logout(request)
        except Exception:
            pass
    return {'success': True, 'message': 'Logged out successfully!'}

@api_view(['GET', 'POST'])
def profile_api(request):
    # Support session-based user or fallback to query param for static pages
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user:
        email = _clean_email(request.data.get('email') or request.GET.get('email'))
        if email:
            user = User.objects.filter(email__iexact=email).first()
            
    if not user or not isinstance(user, User):
        return JsonResponse({'success': False, 'error': 'User not authenticated'}, status=401)

    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'phone': '', 'user_type': 'buyer', 'address': ''}
    )

    if request.method == 'POST':
        profile_data = request.data.copy()
        requested_user_type = profile_data.get('user_type')
        is_admin_user = profile.user_type == 'admin' or user.is_superuser or user.is_staff
        if requested_user_type == 'admin' and not is_admin_user:
            return {'success': False, 'error': 'Admin role cannot be selected from public profile settings.'}

        form = UserProfileForm(profile_data, instance=profile)
        if form.is_valid():
            # Support updating user email
            new_email = _clean_email(request.data.get('email'))
            if new_email and new_email != user.email:
                if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
                    return {'success': False, 'error': 'A user with this email address already exists.'}
                user.email = new_email
                user.save()
                
            form.save()
            # Also support updating user first name
            name = _clean_text(request.data.get('name'))
            if name:
                user.first_name = name
                user.save()
                
            # Generate new JWT Token with updated user type
            token_payload = {
                'user_id': user.pk,
                'username': user.username,
                'email': user.email,
                'user_type': profile.user_type,
                'exp': time.time() + 86400  # 24 hours
            }
            token = encode_jwt(token_payload, settings.SECRET_KEY)
            
            return {
                'success': True,
                'message': 'Profile updated successfully!',
                'token': token,
                'user': _serialize_user(user, profile)
            }
        return {'success': False, 'errors': form.errors}

    # GET Request
    return {
        'success': True,
        'user': _serialize_user(user, profile)
    }


# --- PRODUCT API VIEWS ---

@api_view(['GET'])
def health_api(request):
    try:
        connection.ensure_connection()
        product_count = Product.objects.count()
        return {
            'success': True,
            'status': 'healthy',
            'database': connection.vendor,
            'products': product_count,
        }
    except Exception as exc:
        return JsonResponse(
            {'success': False, 'status': 'unhealthy', 'error': str(exc)},
            status=503,
        )


@api_view(['GET'])
def product_list_api(request):
    data = request.data
    supplier_only = data.get('supplierOnly')
    if supplier_only not in ['true', True, 1, '1']:
        ensure_catalog_seeded()

    products = Product.objects.filter(
        Q(supplier__isnull=True) | Q(supplier_details__status='APPROVED') | Q(supplier_details__isnull=True)
    ).distinct()

    # 0. Filter by supplier (for supplier dashboard)
    if supplier_only in ['true', True, 1, '1']:
        user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
        if user and isinstance(user, User) and getattr(getattr(user, 'profile', None), 'user_type', '') == 'supplier':
            products = products.filter(supplier=user)
        else:
            return JsonResponse({'success': False, 'error': 'Supplier authentication is required.'}, status=403)

    # 1. Filter by category
    category = _clean_text(data.get('category'))
    if category:
        products = products.filter(category__iexact=category)

    # 2. Filter by Search Query
    search_query = _clean_text(data.get('search'))
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | 
            Q(brand__icontains=search_query) |
            Q(category__icontains=search_query)
        )

    # 3. Filter by Brand (comma separated list)
    brands_str = _clean_text(data.get('brands'))
    if brands_str:
        brands = [b.strip() for b in brands_str.split(',') if b.strip()]
        if brands:
            products = products.filter(brand__in=brands)

    # 4. Filter by Max Price
    max_price = data.get('maxPrice')
    if max_price:
        try:
            products = products.filter(price__lte=_clean_int(max_price))
        except ValueError:
            pass

    # 5. Filter by inStockOnly
    in_stock = data.get('inStockOnly')
    if in_stock in ['true', True, 1, '1']:
        products = products.filter(in_stock=True)

    # 6. Filter by Rating
    ratings_str = _clean_text(data.get('ratings'))
    if ratings_str:
        try:
            rating_floors = [_clean_float(r) for r in ratings_str.split(',') if r.strip()]
            if rating_floors:
                products = products.filter(rating__gte=min(rating_floors))
        except ValueError:
            pass

    # 7. Sorting
    sort_by = data.get('sort', 'popular')
    if sort_by == 'price-low':
        products = products.order_by('price')
    elif sort_by == 'price-high':
        products = products.order_by('-price')
    elif sort_by == 'discount':
        products = products.order_by('-discount')
    elif sort_by == 'rating':
        products = products.order_by('-rating')
    
    # Format product objects into dictionary list
    product_list = []
    for p in products:
        original_price = round(p.price / (1 - p.discount / 100)) if 0 < p.discount < 100 else p.price
        product_list.append({
            'id': p.sku,
            'category': p.category,
            'name': p.name,
            'brand': p.brand,
            'price': p.price,
            'originalPrice': original_price,
            'discount': p.discount,
            'rating': float(p.rating),
            'image': p.image,
            'inStock': p.in_stock
        })

    return {
        'success': True,
        'count': len(product_list),
        'products': product_list
    }

@api_view(['GET'])
def product_detail_api(request, sku):
    ensure_catalog_seeded()
    product = resolve_product_by_sku(
        Product.objects.filter(
            Q(supplier__isnull=True) | Q(supplier_details__status='APPROVED') | Q(supplier_details__isnull=True)
        ),
        sku,
    )
    if not product:
        raise Http404('Product not found.')
    original_price = round(product.price / (1 - product.discount / 100)) if 0 < product.discount < 100 else product.price
    
    # Fetch reviews
    reviews = []
    for r in product.reviews.all().order_by('-date'):
        reviews.append({
            'name': r.name,
            'email': r.email,
            'rating': r.rating,
            'comment': r.comment,
            'date': r.date.strftime('%d %B %Y')
        })

    return {
        'success': True,
        'product': {
            'id': product.sku,
            'category': product.category,
            'name': product.name,
            'brand': product.brand,
            'price': product.price,
            'originalPrice': original_price,
            'discount': product.discount,
            'rating': float(product.rating),
            'image': product.image,
            'inStock': product.in_stock,
            'reviews': reviews
        }
    }

@api_view(['POST'])
def product_create_api(request):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or getattr(getattr(user, 'profile', None), 'user_type', '') != 'supplier':
        return JsonResponse({'success': False, 'error': 'Only suppliers can perform this action.'}, status=403)
    supplier_profile = getattr(user, 'supplier_profile', None)
    if not supplier_profile or supplier_profile.verification_status != 'APPROVED':
        return JsonResponse({'success': False, 'error': 'Supplier verification is required.'}, status=403)

    form = ProductForm(request.data)
    if form.is_valid():
        with transaction.atomic():
            product = form.save(commit=False)
            product.supplier = user
            product.save()
            original_price = round(product.price / (1 - product.discount / 100), 2) if product.discount else product.price
            SupplierProduct.objects.create(product=product, mrp=original_price, status='PENDING_APPROVAL')
            SupplierInventory.objects.create(product=product, quantity=1 if product.in_stock else 0)
        return {
            'success': True,
            'message': 'Product submitted for admin approval.',
            'product_id': product.sku
        }
    return {'success': False, 'errors': form.errors}

@api_view(['POST', 'DELETE'])
def product_delete_api(request, sku):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or getattr(getattr(user, 'profile', None), 'user_type', '') != 'supplier':
        return JsonResponse({'success': False, 'error': 'Only suppliers can perform this action.'}, status=403)

    product = get_object_or_404(Product, sku=sku)
    if product.supplier != user and not user.is_superuser:
        return JsonResponse({'success': False, 'error': 'You do not own this product.'}, status=403)

    product.delete()
    return {
        'success': True,
        'message': 'Product removed successfully!'
    }


# --- REVIEW API VIEWS ---

@api_view(['POST'])
def add_review_api(request, sku):
    ensure_catalog_seeded()
    product = resolve_product_by_sku(Product.objects, sku)
    if not product:
        raise Http404('Product not found.')
    form = ReviewForm(request.data)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.save()
        
        # Update product average rating dynamically
        avg_rating = product.reviews.all().aggregate(Avg('rating'))['rating__avg']
        if avg_rating is not None:
            product.rating = round(avg_rating, 1)
            product.save()

        return {
            'success': True,
            'message': 'Review submitted successfully!',
            'rating': float(product.rating),
            'review': {
                'name': review.name,
                'rating': review.rating,
                'comment': review.comment,
                'date': review.date.strftime('%d %B %Y')
            }
        }
    return {'success': False, 'errors': {field: error_list[0] for field, error_list in form.errors.items()}}


# --- ORDER API VIEWS ---

@api_view(['POST'])
def place_order_api(request):
    ensure_catalog_seeded()
    data = request.data
    cart_items = data.get('cartItems', [])
    shipping_info = data.get('shippingInfo', {})

    if not cart_items:
        return {'success': False, 'error': 'Cart is empty.'}

    validated_items = []
    public_products = Product.objects.filter(
        Q(supplier__isnull=True) | Q(supplier_details__status='APPROVED') | Q(supplier_details__isnull=True)
    )
    for item in cart_items:
        product_sku = _clean_text(item.get('id'))
        product = resolve_product_by_sku(public_products, product_sku) if product_sku else None
        quantity = _clean_int(item.get('quantity', 1), default=0)
        if not product or quantity < 1:
            return {'success': False, 'error': 'Cart contains an unavailable product or invalid quantity.'}
        inventory = SupplierInventory.objects.filter(product=product).first()
        if inventory and quantity > inventory.quantity:
            return {'success': False, 'error': f'Only {inventory.quantity} units of {product.name} are available.'}
        if not inventory and not product.in_stock:
            return {'success': False, 'error': f'{product.name} is out of stock.'}
        validated_items.append({'product': product, 'quantity': quantity, 'inventory': inventory})

    # Authenticate User via request.user or shippingInfo email/phone
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    
    if not user:
        email = _clean_email(shipping_info.get('email'))
        phone = _clean_phone(shipping_info.get('phone'))
        name = _clean_text(shipping_info.get('name')) or 'Customer'
        
        if email:
            user = User.objects.filter(email__iexact=email).first()
        if not user and phone:
            profile_match = UserProfile.objects.select_related('user').filter(phone=phone).first()
            if profile_match:
                user = profile_match.user
                
        if not user:
            # Auto register buyer account
            base_username = email.split('@')[0] if email and '@' in email else f"user_{phone or random.randint(1000, 9999)}"
            username = _build_unique_username(email or f"{base_username}@apnashop.local", name)
            user = User.objects.create_user(
                username=username,
                email=email or f"{username}@apnashop.local",
                password=get_random_string(16),
                first_name=name
            )
            UserProfile.objects.get_or_create(
                user=user,
                defaults={'phone': phone, 'user_type': 'buyer', 'address': _clean_text(shipping_info.get('address'))}
            )

    if not user or not isinstance(user, User):
        return {'success': False, 'error': 'Could not identify or register a user for this order.'}

    # Generate unique order_id
    order_id = f"#APN-{random.randint(100000, 999999)}"
    while Order.objects.filter(order_id=order_id).exists():
        order_id = f"#APN-{random.randint(100000, 999999)}"
    
    payment_method = _clean_text(shipping_info.get('paymentMethod')) or 'Cash on Delivery'
    name_str = _clean_text(shipping_info.get('name')) or user.first_name or user.username
    addr_str = _clean_text(shipping_info.get('address')) or 'No address provided'
    phone_str = _clean_phone(shipping_info.get('phone')) or (getattr(getattr(user, 'profile', None), 'phone', ''))
    shipping_address = f"{name_str}, {addr_str}, Phone: {phone_str}".strip(', ')

    # Create Order
    with transaction.atomic():
        locked_items = []
        for line in validated_items:
            product = Product.objects.select_for_update().filter(
                Q(supplier__isnull=True) | Q(supplier_details__status='APPROVED') | Q(supplier_details__isnull=True),
                sku=line['product'].sku,
            ).first()
            if not product:
                return {'success': False, 'error': 'A cart product is no longer available.'}
            inventory = SupplierInventory.objects.select_for_update().filter(product=product).first()
            quantity = line['quantity']
            if inventory and quantity > inventory.quantity:
                return {'success': False, 'error': f'Only {inventory.quantity} units of {product.name} are available.'}
            if not inventory and not product.in_stock:
                return {'success': False, 'error': f'{product.name} is out of stock.'}
            locked_items.append({'product': product, 'quantity': quantity, 'inventory': inventory})
        validated_items = locked_items
        subtotal = sum(item['product'].price * item['quantity'] for item in validated_items)
        discount = min(max(0, _clean_int(data.get('discount', 0))), subtotal)
        total = subtotal - discount
        order = Order.objects.create(
            order_id=order_id,
            user=user,
            subtotal=subtotal,
            discount=discount,
            total=total,
            payment_method=payment_method,
            shipping_address=shipping_address
        )

        supplier_profiles = {}
        for line in validated_items:
            product = line['product']
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name[:250],
                price=product.price,
                quantity=line['quantity']
            )
            inventory = line['inventory']
            if inventory:
                inventory.quantity -= line['quantity']
                inventory.save(update_fields=['quantity', 'updated_at'])
                product.in_stock = inventory.quantity > 0
                product.save(update_fields=['in_stock'])
                SupplierStockMovement.objects.create(
                    inventory=inventory,
                    changed_by=user,
                    quantity_change=-line['quantity'],
                    reason=f'Order {order.order_id}',
                )
            if product.supplier_id:
                supplier_profile = SupplierProfile.objects.filter(user_id=product.supplier_id).first()
                if supplier_profile:
                    supplier_profiles[supplier_profile.pk] = supplier_profile
        for supplier_profile in supplier_profiles.values():
            SupplierOrder.objects.get_or_create(order=order, supplier=supplier_profile)
            if supplier_profile.notify_orders:
                SupplierNotification.objects.create(
                    supplier=supplier_profile,
                    title='New order received',
                    message=f"Order {order.order_id} contains products from your store.",
                    notification_type='NEW_ORDER',
                )

    return {
        'success': True,
        'message': 'Order placed successfully!',
        'orderId': order_id
    }

@api_view(['GET'])
def user_orders_api(request):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user:
        email = _clean_email(request.data.get('email') or request.GET.get('email'))
        if email:
            user = User.objects.filter(email__iexact=email).first()

    if not user or not isinstance(user, User):
        return JsonResponse({'success': False, 'error': 'User not authenticated', 'orders': []}, status=200)

    profile = getattr(user, 'profile', None)
    orders_list = []
    
    if profile and profile.user_type == 'supplier':
        # Return orders containing their products
        items = OrderItem.objects.filter(product__supplier=user).order_by('-order__date')
        orders_dict = {}
        for item in items:
            o = item.order
            if o.order_id not in orders_dict:
                orders_dict[o.order_id] = {
                    'orderId': o.order_id,
                    'date': o.date.strftime('%d %b %Y, %I:%M %p'),
                    'status': o.status,
                    'progressClass': f"progress-{o.status.lower()}",
                    'paymentMethod': o.payment_method,
                    'shippingAddress': o.shipping_address,
                    'subtotal': 0,
                    'discount': 0,
                    'total': 0,
                    'items': []
                }
            
            orig_price = round(item.product.price / (1 - item.product.discount / 100)) if item.product and 0 < item.product.discount < 100 else item.price
            orders_dict[o.order_id]['items'].append({
                'id': item.product.sku if item.product else '',
                'name': item.product_name,
                'price': item.price,
                'originalPrice': orig_price,
                'quantity': item.quantity,
                'image': item.product.image if item.product else ''
            })
            orders_dict[o.order_id]['subtotal'] += item.price * item.quantity
            orders_dict[o.order_id]['total'] += item.price * item.quantity
        orders_list = list(orders_dict.values())
    else:
        # Buyer: return all their orders
        orders = Order.objects.filter(user=user).order_by('-date')
        for o in orders:
            items = []
            for item in o.items.all():
                orig_price = round(item.product.price / (1 - item.product.discount / 100)) if item.product and 0 < item.product.discount < 100 else item.price
                items.append({
                    'id': item.product.sku if item.product else '',
                    'name': item.product_name,
                    'price': item.price,
                    'originalPrice': orig_price,
                    'quantity': item.quantity,
                    'image': item.product.image if item.product else ''
                })
            
            orders_list.append({
                'orderId': o.order_id,
                'date': o.date.strftime('%d %b %Y, %I:%M %p'),
                'status': o.status,
                'progressClass': f"progress-{o.status.lower()}",
                'paymentMethod': o.payment_method,
                'shippingAddress': o.shipping_address,
                'subtotal': o.subtotal,
                'discount': o.discount,
                'total': o.total,
                'items': items
            })

    return {
        'success': True,
        'orders': orders_list
    }


# --- ADMIN API VIEWS ---

@api_view(['GET'])
def admin_users_list_api(request):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or (getattr(getattr(user, 'profile', None), 'user_type', '') != 'admin' and not user.is_superuser and not user.is_staff):
        return JsonResponse({'success': False, 'error': 'Only administrators can perform this action.'}, status=403)
    
    users_data = []
    for u in User.objects.all().order_by('-date_joined'):
        profile = getattr(u, 'profile', None)
        users_data.append({
            'id': u.pk,
            'username': u.username,
            'name': u.first_name or u.username,
            'email': u.email,
            'phone': profile.phone if profile else '',
            'userType': profile.user_type if profile else 'buyer',
            'address': profile.address if profile else '',
            'dateJoined': u.date_joined.strftime('%d %b %Y')
        })
    return {'success': True, 'users': users_data}

@api_view(['POST'])
def admin_user_create_api(request):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or (getattr(getattr(user, 'profile', None), 'user_type', '') != 'admin' and not user.is_superuser and not user.is_staff):
        return JsonResponse({'success': False, 'error': 'Only administrators can perform this action.'}, status=403)
    
    data = request.data
    email = _clean_email(data.get('email', ''))
    name = _clean_text(data.get('name', ''))
    username = _build_unique_username(email, name)
        
    if email and User.objects.filter(email__iexact=email).exists():
        return {'success': False, 'error': 'A user with this email address already exists.'}
        
    try:
        new_user = User.objects.create_user(
            username=username,
            email=email,
            password=data.get('password', 'ApnaShopUserPass123'),
            first_name=name
        )
        UserProfile.objects.create(
            user=new_user,
            phone=_clean_phone(data.get('phone', '')),
            user_type=data.get('userType', 'buyer'),
            address=_clean_text(data.get('address', ''))
        )
        if email:
            send_registration_welcome_email(
                user_email=email,
                user_name=name,
                user_type=data.get('userType', 'buyer'),
                username=username,
                async_send=True
            )
        return {'success': True, 'message': 'User created successfully!'}
    except Exception as e:
        return {'success': False, 'error': str(e)}

@api_view(['POST'])
def admin_user_update_api(request, user_id):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or (getattr(getattr(user, 'profile', None), 'user_type', '') != 'admin' and not user.is_superuser and not user.is_staff):
        return JsonResponse({'success': False, 'error': 'Only administrators can perform this action.'}, status=403)
        
    target_user = get_object_or_404(User, pk=user_id)
    profile, _ = UserProfile.objects.get_or_create(user=target_user)
    
    data = request.data
    email = _clean_email(data.get('email'))
    if email and email != target_user.email:
        if User.objects.filter(email__iexact=email).exclude(pk=target_user.pk).exists():
            return {'success': False, 'error': 'A user with this email address already exists.'}
        target_user.email = email
        
    name = _clean_text(data.get('name'))
    if name:
        target_user.first_name = name
        
    password = data.get('password')
    if password:
        target_user.set_password(password)
        
    target_user.save()
    
    if 'phone' in data:
        profile.phone = _clean_phone(data.get('phone'))
    if 'userType' in data:
        profile.user_type = data.get('userType')
    if 'address' in data:
        profile.address = _clean_text(data.get('address'))
        
    profile.save()
    return {'success': True, 'message': 'User details updated successfully!'}

@api_view(['POST', 'DELETE'])
def admin_user_delete_api(request, user_id):
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if not user or (getattr(getattr(user, 'profile', None), 'user_type', '') != 'admin' and not user.is_superuser and not user.is_staff):
        return JsonResponse({'success': False, 'error': 'Only administrators can perform this action.'}, status=403)
        
    target_user = get_object_or_404(User, pk=user_id)
    if target_user == user:
        return {'success': False, 'error': 'You cannot delete your own admin account.'}
        
    target_user.delete()
    return {'success': True, 'message': 'User deleted successfully!'}
