from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from pathlib import Path
import mimetypes

from .models import SupplierDocument


SUPPLIER_SECTIONS = {
    'dashboard': ('Dashboard', 'Overview and store performance'),
    'store': ('My Store', 'Manage storefront details and addresses'),
    'products': ('Products', 'Create and manage product listings'),
    'inventory': ('Inventory', 'Stock levels and stock history'),
    'orders': ('Orders', 'Fulfill orders containing your products'),
    'returns': ('Returns', 'Review product return requests'),
    'shipping': ('Shipping', 'Courier and tracking details'),
    'earnings': ('Earnings', 'Sales, commission, and settlement balances'),
    'payments': ('Payments', 'Supplier settlement history'),
    'reviews': ('Reviews', 'Customer feedback for your products'),
    'offers': ('Offers & Discounts', 'Manage product promotions'),
    'analytics': ('Analytics', 'Sales and product performance'),
    'verification': ('KYC & Verification', 'Supplier verification status and documents'),
    'notifications': ('Notifications', 'Order, verification, and payment alerts'),
    'settings': ('Settings', 'Profile and account preferences'),
}


@login_required(login_url='/supplier/access-required/')
def supplier_section(request, section):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.user_type != 'supplier' or not hasattr(request.user, 'supplier_profile'):
        return HttpResponseForbidden('Supplier access is required.')
    supplier = request.user.supplier_profile
    if section not in SUPPLIER_SECTIONS:
        return render(request, 'supplier/not_found.html', status=404)
    if supplier.verification_status != 'APPROVED' and section not in {'onboarding', 'verification', 'settings'}:
        return redirect('/supplier/onboarding/')
    title, subtitle = SUPPLIER_SECTIONS[section]
    return render(request, 'supplier/section.html', {
        'section': section,
        'title': title,
        'subtitle': subtitle,
        'verification_status': supplier.verification_status,
        'sections': SUPPLIER_SECTIONS,
    })


@login_required(login_url='/supplier/access-required/')
def supplier_onboarding_page(request):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.user_type != 'supplier' or not hasattr(request.user, 'supplier_profile'):
        return HttpResponseForbidden('Supplier access is required.')
    if request.user.supplier_profile.verification_status == 'APPROVED':
        return redirect('/supplier/dashboard/')
    return render(request, 'supplier/onboarding.html', {
        'sections': SUPPLIER_SECTIONS,
        'verification_status': request.user.supplier_profile.verification_status,
    })


def supplier_access_required(request):
    return render(request, 'supplier/access_required.html', status=401)


@login_required(login_url='/supplier/access-required/')
def supplier_document_download(request, document_id):
    document = get_object_or_404(SupplierDocument, pk=document_id)
    user_profile = getattr(request.user, 'profile', None)
    is_admin = request.user.is_staff or request.user.is_superuser or getattr(user_profile, 'user_type', '') == 'admin'
    if not is_admin and document.supplier.user_id != request.user.id:
        return HttpResponseForbidden('You cannot access this supplier document.')
    filename = Path(document.file.name).name
    response = FileResponse(
        document.file.open('rb'),
        as_attachment=True,
        filename=filename,
        content_type=mimetypes.guess_type(filename)[0] or 'application/octet-stream',
    )
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response