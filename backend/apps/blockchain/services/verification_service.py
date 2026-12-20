"""Blockchain-backed cryptographic verification service enforcing TrustDoc status rules."""

import os

from rest_framework import status as http_status
from rest_framework.exceptions import NotFound

from apps.audit_logs.services import AuditLogService
from apps.blockchain.exceptions import (
    BlockchainConfigurationError,
    BlockchainError,
    BlockchainUnavailableError,
)
from apps.blockchain.services.blockchain_service import BlockchainService
from apps.blockchain.services.hash_service import HashService
from apps.documents.models import IssuedDocument


class BlockchainVerificationError(Exception):
    """Carries an exact structured JSON verification payload without DRF ErrorDetail coercion."""

    def __init__(self, payload: dict, status_code: int):
        self.payload = payload
        self.status_code = status_code
        super().__init__(payload.get('detail', 'Verification failed'))


# Backward-compatible alias
BlockchainServiceUnavailableError = BlockchainVerificationError


class BlockchainVerificationService:
    """Queries MySQL metadata, stored PDF integrity, and DocumentRegistry.sol on-chain state."""

    @staticmethod
    def _log_verification(identifier: str, result_status: str, actor, request, metadata=None):
        try:
            actor_label = (
                'Super Admin' if (actor and getattr(actor, 'role', '') == 'superadmin') else 'Public Verifier'
            )
            AuditLogService.log(
                action='Document Verified',
                description=f'{actor_label} checked {identifier} -> {result_status}.',
                actor=actor if getattr(actor, 'is_authenticated', False) else None,
                target_type='document',
                target_id=identifier,
                metadata=metadata or {},
                request=request,
            )
        except Exception:
            pass

    @staticmethod
    def verify_document(identifier: str, uploaded_file=None, actor=None, request=None) -> dict:
        from apps.documents.services import DocumentService

        clean_id = (identifier or '').strip()

        try:
            doc = DocumentService.get_document_by_identifier(clean_id)
        except NotFound:
            BlockchainVerificationService._log_verification(
                clean_id, 'DOCUMENT NOT FOUND', actor, request, {'exists': False}
            )
            raise BlockchainVerificationError(
                {
                    'verification_status': 'DOCUMENT NOT FOUND',
                    'verification_code': 'DOCUMENT_NOT_FOUND',
                    'status': 'not_found',
                    'is_authentic': False,
                    'detail': f'No document record found for Verification ID: {clean_id}',
                },
                status_code=http_status.HTTP_404_NOT_FOUND,
            )

        # Compute hash of uploaded PDF or local stored PDF bytes
        uploaded_hash = ''
        if uploaded_file is not None:
            uploaded_hash = HashService.generate_file_hash(uploaded_file)
            computed_hash = uploaded_hash
        elif doc.file and hasattr(doc.file, 'path') and os.path.isfile(doc.file.path):
            with open(doc.file.path, 'rb') as fh:
                computed_hash = HashService.generate_file_hash(fh)
        else:
            computed_hash = (doc.file_hash or '').lower()

        # Query real blockchain smart contract (NEVER trust DB status alone)
        try:
            onchain = BlockchainService.verify_on_chain(
                verification_id=doc.verification_id,
                uploaded_hash_hex=computed_hash,
            )
        except (BlockchainConfigurationError, BlockchainUnavailableError, BlockchainError) as exc:
            BlockchainVerificationService._log_verification(
                doc.verification_id,
                'SERVICE UNAVAILABLE',
                actor,
                request,
                {'error': str(exc)},
            )
            raise BlockchainVerificationError(
                {
                    'verification_status': 'SERVICE UNAVAILABLE',
                    'verification_code': 'SERVICE_UNAVAILABLE',
                    'status': 'service_unavailable',
                    'is_authentic': False,
                    'verification_id': doc.verification_id,
                    'detail': str(exc) or 'Blockchain verification could not be completed.',
                },
                status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Never treat unregistered documents as authentic
        if not onchain['exists']:
            BlockchainVerificationService._log_verification(
                doc.verification_id,
                'DOCUMENT NOT FOUND',
                actor,
                request,
                {'exists_in_db': True, 'exists_on_chain': False},
            )
            raise BlockchainVerificationError(
                {
                    'verification_status': 'DOCUMENT NOT FOUND',
                    'verification_code': 'DOCUMENT_NOT_FOUND',
                    'status': 'not_found',
                    'is_authentic': False,
                    'verification_id': doc.verification_id,
                    'detail': f'Document "{doc.verification_id}" is not registered on the blockchain ledger.',
                },
                status_code=http_status.HTTP_404_NOT_FOUND,
            )

        stored_hash = onchain['stored_hash']
        hash_matches = bool(stored_hash and computed_hash and stored_hash == computed_hash)
        issuer_authorized = bool(
            onchain['issuer_authorized'] and doc.company and doc.company.status == 'approved'
        )
        onchain_status = onchain['onchain_status']  # ACTIVE | REVOKED | SUPERSEDED

        latest_reissue = doc.reissues.order_by('-version', '-created_at').first()
        superseded_by_id = latest_reissue.verification_id if latest_reissue else ''

        if not hash_matches:
            v_status = 'DOCUMENT MODIFIED'
            v_code = 'DOCUMENT_MODIFIED'
            ui_status = 'modified'
            is_authentic = False
            message = 'The uploaded PDF hash does not match the registered blockchain proof.'
        elif onchain_status == 'REVOKED' or doc.status == IssuedDocument.STATUS_REVOKED:
            v_status = 'REVOKED'
            v_code = 'REVOKED'
            ui_status = 'revoked'
            is_authentic = False
            message = 'The issuer has revoked this credential on the blockchain.'
        elif onchain_status == 'SUPERSEDED' or doc.status == IssuedDocument.STATUS_SUPERSEDED:
            v_status = 'REVOKED'
            v_code = 'SUPERSEDED'
            ui_status = 'superseded'
            is_authentic = False
            message = (
                f'This document version (v{doc.version}) has been superseded by {superseded_by_id}.'
                if superseded_by_id
                else f'This document version (v{doc.version}) has been superseded.'
            )
        elif not issuer_authorized:
            v_status = 'ISSUER UNVERIFIED'
            v_code = 'ISSUER_UNVERIFIED'
            ui_status = 'issuer_unverified'
            is_authentic = False
            message = 'Issuer authorization could not be established on the blockchain.'
        else:
            v_status = 'VERIFIED'
            v_code = 'VERIFIED'
            ui_status = 'verified'
            is_authentic = True
            message = 'The document matches the registered blockchain proof and was issued by an authorized company.'

        BlockchainVerificationService._log_verification(
            doc.verification_id,
            v_status,
            actor,
            request,
            {
                'verification_status': v_status,
                'hash_matches': hash_matches,
                'issuer_authorized': issuer_authorized,
                'onchain_status': onchain_status,
                'file_uploaded': bool(uploaded_file),
            },
        )

        return {
            'verification_id': doc.verification_id,
            'reference_number': doc.reference_number,
            'document_type': doc.document_type,
            'issuer_name': doc.resolved_issuer_name,
            'issuer_reg_no': doc.company.registration_number if doc.company else '',
            'recipient_name': doc.recipient_name,
            'employee_id': doc.employee_id,
            'designation': doc.designation,
            'issue_date': doc.issue_date.isoformat() if doc.issue_date else None,
            'status': ui_status,
            'verification_status': v_status,
            'verification_code': v_code,
            'message': message,
            'is_authentic': is_authentic,
            'blockchain_verified': True,
            'hash_matches': hash_matches,
            'issuer_authorized': issuer_authorized,
            'onchain_status': onchain_status,
            'original_blockchain_hash': stored_hash,
            'stored_file_hash': stored_hash,
            'uploaded_file_hash': uploaded_hash,
            'computed_file_hash': computed_hash,
            'file_hash': stored_hash,
            'transaction_hash': doc.transaction_hash,
            'block_number': doc.block_number,
            'contract_address': onchain['contract_address'] or doc.contract_address,
            'blockchain_network': onchain['network'] or doc.blockchain_network,
            'chain_id': onchain['chain_id'],
            'issuer_address': onchain['issuer_address'],
            'company_ref': onchain['company_ref'],
            'blockchain_timestamp': onchain['registered_at_iso'],
            'version': onchain['version'] or doc.version,
            'previous_version_id': onchain['previous_version_id'],
            'superseded_by_id': superseded_by_id,
            'revocation_reason': doc.revocation_reason,
        }

