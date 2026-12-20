"""Shared VerificationService delegating to BlockchainVerificationService."""

from rest_framework import serializers

from apps.blockchain.services import BlockchainVerificationService
from apps.common.utils import validate_uploaded_file


class DocumentFileVerifySerializer(serializers.Serializer):
    """Validates POST /api/verification/verify/ payload."""

    verification_id = serializers.CharField(max_length=64)
    document_file = serializers.FileField(required=False, allow_null=True)

    def validate_document_file(self, value):
        return validate_uploaded_file(value, allowed_ext=('.pdf', '.png', '.jpg', '.jpeg'), max_mb=10)


class VerificationService:
    """Facade forwarding all verification requests to real smart contract + SHA-256 checks."""

    @staticmethod
    def verify_document(identifier: str, uploaded_file=None, actor=None, request=None) -> dict:
        return BlockchainVerificationService.verify_document(
            identifier=identifier,
            uploaded_file=uploaded_file,
            actor=actor,
            request=request,
        )
