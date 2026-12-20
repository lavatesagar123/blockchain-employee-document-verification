"""API views for blockchain diagnostics, company authorization, proof inspection, QR PNGs, and tx history."""

from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.blockchain.models import BlockchainTransaction
from apps.blockchain.serializers import (
    BlockchainTransactionSerializer,
    CompanyWalletAuthorizeSerializer,
)
from apps.blockchain.services import BlockchainService, BlockchainVerificationService, HashService
from apps.common.pagination import paginated_response
from apps.common.permissions import IsApprovedHRAdmin, IsDocumentOwnerOrAuthorized, IsSuperAdmin
from apps.companies.services import CompanyService
from apps.documents.serializers import DocumentIssuanceSerializer, EmployeeDocumentSerializer
from apps.documents.services import DocumentService


class BlockchainStatusView(APIView):
    """GET /api/blockchain/status/ — Non-secret network & active smart contract status."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(BlockchainService.get_status_summary(), status=status.HTTP_200_OK)


class BlockchainTransactionListView(APIView):
    """GET /api/blockchain/transactions/ — Admin or HR filtered list of real EVM transactions."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = BlockchainTransaction.objects.select_related('company', 'document').all()
        action = (request.query_params.get('action') or '').strip()
        tx_status = (request.query_params.get('status') or '').strip()
        if action:
            qs = qs.filter(action=action)
        if tx_status:
            qs = qs.filter(status=tx_status)
        return paginated_response(request, qs, BlockchainTransactionSerializer)


class AdminAuthorizeCompanyBlockchainView(APIView):
    """POST /api/blockchain/companies/<company_id>/authorize/ — Authorize approved company on DocumentRegistry."""

    permission_classes = [IsSuperAdmin]

    def post(self, request, company_id):
        company = CompanyService.get_company_or_404(company_id)
        if company.status != 'approved':
            return Response(
                {'detail': 'Approve the company before authorizing it on the blockchain.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = CompanyWalletAuthorizeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wallet_addr = serializer.validated_data.get('wallet_address', '')
        if wallet_addr:
            company.wallet_address = wallet_addr
            company.save(update_fields=['wallet_address', 'updated_at'])

        meta = BlockchainService.authorize_company(company=company, actor=request.user)
        return Response(
            {
                'company_id': company.id,
                'company_name': company.name,
                'wallet_address': company.wallet_address,
                'blockchain_authorized': company.blockchain_authorized,
                **meta,
            },
            status=status.HTTP_200_OK,
        )


class HRDocumentReissueView(APIView):
    """POST /api/blockchain/documents/<identifier>/reissue/ — Issue corrected new version preserving history."""

    permission_classes = [IsApprovedHRAdmin, IsDocumentOwnerOrAuthorized]

    def post(self, request, identifier):
        previous_doc = DocumentService.get_document_by_identifier(identifier)
        self.check_object_permissions(request, previous_doc)

        serializer = DocumentIssuanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reissued = DocumentService.reissue_document(
            hr_user=request.user,
            previous_document=previous_doc,
            validated_data=serializer.validated_data,
            request=request,
        )
        return Response(EmployeeDocumentSerializer(reissued).data, status=status.HTTP_201_CREATED)


class DocumentQRCodeView(APIView):
    """GET /api/blockchain/documents/<identifier>/qr/ — Serve verification QR PNG image."""

    permission_classes = [AllowAny]

    def get(self, request, identifier):
        document = DocumentService.get_document_by_identifier(identifier)
        verify_url = HashService.build_verification_url(document.verification_id)
        png_bytes = HashService.generate_qr_code_png(verify_url)
        return HttpResponse(png_bytes, content_type='image/png')


class DocumentOnChainProofView(APIView):
    """GET /api/blockchain/documents/<identifier>/proof/ — Query live smart contract proof."""

    permission_classes = [AllowAny]

    def get(self, request, identifier):
        result = BlockchainVerificationService.verify_document(
            identifier=identifier,
            actor=request.user if request.user.is_authenticated else None,
            request=request,
        )
        return Response(result, status=status.HTTP_200_OK)

