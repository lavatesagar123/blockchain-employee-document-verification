"""Root URL configuration for TrustDoc modular backend."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'status': 'ok', 'service': 'trustdoc-backend'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', HealthCheckView.as_view(), name='api-health'),
    path('api/auth/', include('apps.accounts.urls')),
    path('api/admin/', include('apps.admin_panel.urls')),
    path('api/companies/', include('apps.companies.urls')),
    path('api/hr/', include('apps.hr.urls')),
    path('api/employees/', include('apps.employees.urls')),
    path('api/employee/documents/', include('apps.documents.urls')),
    path('api/documents/', include('apps.documents.shared_urls')),
    path('api/verification/', include('apps.verification.urls')),
    path('api/blockchain/', include('apps.blockchain.urls')),
    path('api/audit-logs/', include('apps.audit_logs.urls')),
    path('api/dashboard/', include('apps.dashboard.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
