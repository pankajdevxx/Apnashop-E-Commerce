from rest_framework.permissions import BasePermission


class IsSupplier(BasePermission):
    message = 'A supplier account is required.'

    def has_permission(self, request, view):
        user = request.user
        try:
            return user.is_authenticated and user.profile.user_type == 'supplier' and hasattr(user, 'supplier_profile')
        except AttributeError:
            return False


class IsApprovedSupplier(IsSupplier):
    message = 'Your supplier account must be approved before using this feature.'

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.supplier_profile.verification_status == 'APPROVED'


class IsAdminUser(BasePermission):
    message = 'Administrator access is required.'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.is_staff or user.is_superuser or getattr(getattr(user, 'profile', None), 'user_type', '') == 'admin'