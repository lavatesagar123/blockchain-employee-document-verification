"""Centralized DRF exception handling for consistent API error responses."""

import logging
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    PermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.blockchain.exceptions import (
    BlockchainConfigurationError,
    BlockchainTransactionError,
    BlockchainUnavailableError,
    IssuerNotAuthorizedError,
)
from apps.blockchain.services.verification_service import BlockchainVerificationError

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """Normalize Django/Blockchain exceptions into structured DRF error responses."""
    if isinstance(exc, BlockchainVerificationError):
        return Response(exc.payload, status=exc.status_code)
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, 'message_dict') else exc.messages
        exc = DRFValidationError(detail=detail)
    elif isinstance(exc, IssuerNotAuthorizedError):
        exc = PermissionDenied(detail={'verification_status': 'ISSUER UNVERIFIED', 'detail': str(exc)})
    elif isinstance(exc, (BlockchainUnavailableError, BlockchainConfigurationError)):
        api_exc = APIException(detail={'verification_status': 'SERVICE UNAVAILABLE', 'detail': str(exc)})
        api_exc.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        exc = api_exc
    elif isinstance(exc, BlockchainTransactionError):
        api_exc = APIException(detail={'verification_status': 'BLOCKCHAIN_TX_FAILED', 'detail': str(exc)})
        api_exc.status_code = status.HTTP_502_BAD_GATEWAY
        exc = api_exc

    response = exception_handler(exc, context)
    if response is None:
        logger.exception('Unhandled exception in API view %s', context.get('view'))
        return Response(
            {'detail': 'An unexpected internal server error occurred.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return response

