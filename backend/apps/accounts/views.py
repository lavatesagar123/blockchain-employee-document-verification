"""Authentication API views."""

from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from .permissions import IsActiveUser
from .serializers import LoginSerializer, LogoutSerializer
from .services import AuthService


class LoginView(APIView):
    """POST /api/auth/login/ — Authenticate user and issue JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = AuthService.authenticate_user(
            identifier=serializer.validated_data['identifier'],
            password=serializer.validated_data['password'],
        )
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])

        tokens = AuthService.generate_tokens_for_user(user)
        user_payload = AuthService.build_user_payload(user, request=request)

        try:
            from apps.audit_logs.services import AuditLogService

            AuditLogService.log(
                action='User Login',
                description=f'{user.role.upper()} user {user.email} signed in.',
                actor=user,
                target_type='auth',
                target_id=str(user.id),
                request=request,
            )
        except Exception:
            pass

        return Response(
            {
                **tokens,
                'user': user_payload,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """POST /api/auth/logout/ — Blacklist refresh token and terminate session."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AuthService.blacklist_refresh_token(serializer.validated_data.get('refresh'))
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET /api/auth/me/ — Return authenticated user's profile and role metadata."""

    permission_classes = [IsActiveUser]

    def get(self, request):
        return Response(AuthService.build_user_payload(request.user, request=request), status=status.HTTP_200_OK)


class AvatarUploadView(APIView):
    """POST/DELETE /api/auth/avatar/ — Upload, replace, or remove the current user's avatar image."""

    permission_classes = [IsActiveUser]
    parser_classes = [MultiPartParser, FormParser]
    ALLOWED_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
    MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

    def post(self, request):
        file_obj = request.FILES.get('avatar')
        if not file_obj:
            return Response(
                {'error': 'Please provide an image file under the "avatar" field.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if file_obj.content_type not in self.ALLOWED_CONTENT_TYPES:
            return Response(
                {'error': 'Unsupported file type. Allowed formats: JPEG, PNG, WEBP, GIF.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if file_obj.size > self.MAX_FILE_SIZE:
            return Response(
                {'error': 'Image size must be 5 MB or less.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user
        if user.avatar:
            user.avatar.delete(save=False)
        user.avatar = file_obj
        user.save(update_fields=['avatar', 'updated_at'])

        return Response(AuthService.build_user_payload(user, request=request), status=status.HTTP_200_OK)

    def delete(self, request):
        user = request.user
        if user.avatar:
            user.avatar.delete(save=False)
            user.avatar = None
            user.save(update_fields=['avatar', 'updated_at'])
        return Response(AuthService.build_user_payload(user, request=request), status=status.HTTP_200_OK)


class CustomTokenRefreshView(TokenRefreshView):
    """POST /api/auth/refresh/ — Refresh JWT access token."""

    permission_classes = [AllowAny]
