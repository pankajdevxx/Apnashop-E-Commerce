from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .jwt_utils import decode_jwt


class SupplierJWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts:
            return None
        if parts[0].lower() != b'bearer' or len(parts) != 2:
            raise AuthenticationFailed('Invalid authorization header.')

        try:
            token = parts[1].decode('utf-8')
            payload = decode_jwt(token, settings.SECRET_KEY)
            user = get_user_model().objects.get(pk=payload.get('user_id'), is_active=True)
        except Exception as exc:
            raise AuthenticationFailed('Invalid or expired access token.') from exc
        return user, token

    def authenticate_header(self, request):
        return 'Bearer'