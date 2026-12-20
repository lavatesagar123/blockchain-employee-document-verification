"""Authentication and session service layer."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

User = get_user_model()


class AuthService:
    """Encapsulates authentication, token issuance, and user payload construction."""

    @staticmethod
    def authenticate_user(identifier: str, password: str):
        """Authenticate by email or Employee ID and validate active status."""
        if not identifier or not password:
            raise AuthenticationFailed('Email/User ID and password are required.')

        clean_identifier = identifier.strip()
        user = User.objects.filter(
            Q(email__iexact=clean_identifier) | Q(username__iexact=clean_identifier)
        ).first()

        # Also support login via Employee ID (e.g. EMP-1001)
        if user is None:
            from apps.employees.models import EmployeeProfile

            profile = (
                EmployeeProfile.objects.select_related('user')
                .filter(employee_id__iexact=clean_identifier)
                .first()
            )
            if profile:
                user = profile.user

        if user is None or not user.check_password(password):
            raise AuthenticationFailed('Invalid email/User ID or password.')

        if not user.is_active or user.status != User.STATUS_ACTIVE:
            raise PermissionDenied('Your account has been suspended or deactivated.')

        return user

    @staticmethod
    def generate_tokens_for_user(user) -> dict:
        """Issue SimpleJWT refresh and access tokens with role metadata."""
        refresh = RefreshToken.for_user(user)
        refresh['role'] = user.role
        refresh['email'] = user.email
        refresh['name'] = user.name

        access_token = str(refresh.access_token)
        return {
            'access': access_token,
            'refresh': str(refresh),
            'token': access_token,
        }

    @staticmethod
    def blacklist_refresh_token(refresh_token: str | None) -> None:
        """Blacklist a refresh token upon logout when provided."""
        if not refresh_token:
            return
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            # Already expired or invalid; logout should still clear client session
            pass

    @staticmethod
    def build_user_payload(user, request=None) -> dict:
        """Build the authenticated user dictionary expected by the React frontend."""
        avatar_url = None
        if getattr(user, 'avatar', None):
            try:
                raw_url = user.avatar.url
                avatar_url = request.build_absolute_uri(raw_url) if request else raw_url
            except ValueError:
                avatar_url = None

        payload = {
            'id': user.id,
            'username': user.username,
            'name': user.name,
            'email': user.email,
            'role': user.role,
            'status': user.status,
            'avatar': avatar_url,
            'date_joined': user.date_joined.isoformat() if user.date_joined else None,
        }

        if user.role == User.ROLE_EMPLOYEE:
            profile = getattr(user, 'employee_profile', None)
            if profile:
                company = profile.company
                company_name = company.name if company else profile.company_name
                payload.update({
                    'employee_id': profile.employee_id,
                    'phone': profile.phone,
                    'designation': profile.designation,
                    'department': profile.department,
                    'employment_type': profile.employment_type,
                    'location': profile.location,
                    'company_id': company.id if company else None,
                    'company_name': company_name,
                    'companyName': company_name,
                })
        elif user.role == User.ROLE_HR:
            hr_profile = getattr(user, 'hr_profile', None)
            if hr_profile:
                company = hr_profile.company
                payload.update({
                    'designation': hr_profile.designation,
                    'phone': hr_profile.phone,
                    'company_id': company.id if company else None,
                    'company_name': company.name if company else '',
                    'companyName': company.name if company else '',
                    'company_status': company.status if company else 'pending',
                    'companyStatus': company.status if company else 'pending',
                    'companyDetails': {
                        'id': company.id,
                        'name': company.name,
                        'registration_number': company.registration_number,
                        'email': company.email,
                        'phone': company.phone,
                        'website': company.website,
                        'address': company.address,
                        'city': company.city,
                        'tagline': company.tagline,
                        'status': company.status,
                        'remarks': company.remarks,
                    } if company else None,
                })

        return payload
