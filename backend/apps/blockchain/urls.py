from django.urls import path

from .views import (
    AdminAuthorizeCompanyBlockchainView,
    BlockchainStatusView,
    BlockchainTransactionListView,
    DocumentOnChainProofView,
    DocumentQRCodeView,
    HRDocumentReissueView,
)

urlpatterns = [
    path('status/', BlockchainStatusView.as_view(), name='blockchain-status'),
    path('transactions/', BlockchainTransactionListView.as_view(), name='blockchain-transactions'),
    path(
        'companies/<int:company_id>/authorize/',
        AdminAuthorizeCompanyBlockchainView.as_view(),
        name='blockchain-company-authorize',
    ),
    path(
        'documents/<str:identifier>/reissue/',
        HRDocumentReissueView.as_view(),
        name='blockchain-document-reissue',
    ),
    path(
        'documents/<str:identifier>/qr/',
        DocumentQRCodeView.as_view(),
        name='blockchain-document-qr',
    ),
    path(
        'documents/<str:identifier>/proof/',
        DocumentOnChainProofView.as_view(),
        name='blockchain-document-proof',
    ),
]

