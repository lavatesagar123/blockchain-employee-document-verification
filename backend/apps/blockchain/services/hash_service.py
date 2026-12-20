"""Cryptographic SHA-256 hashing, Solidity bytes32 encoding, and QR code helpers."""

import hashlib
import io

from django.conf import settings


class HashService:
    """Computes deterministic SHA-256 fingerprints, non-PII on-chain refs, and QR images."""

    @staticmethod
    def generate_document_hash(pdf_bytes: bytes) -> str:
        """Calculate the lowercase 64-char SHA-256 hex digest of raw PDF bytes."""
        return hashlib.sha256(pdf_bytes).hexdigest()

    @staticmethod
    def generate_file_hash(file_obj) -> str:
        """Compute SHA-256 hex digest for a file-like upload without corrupting cursor position."""
        hasher = hashlib.sha256()
        pos = None
        if hasattr(file_obj, 'tell'):
            try:
                pos = file_obj.tell()
            except Exception:
                pos = None
        if hasattr(file_obj, 'seek'):
            try:
                file_obj.seek(0)
            except Exception:
                pass

        if hasattr(file_obj, 'chunks'):
            for chunk in file_obj.chunks():
                hasher.update(chunk)
        else:
            while True:
                chunk = file_obj.read(65536)
                if not chunk:
                    break
                hasher.update(chunk)

        if pos is not None and hasattr(file_obj, 'seek'):
            try:
                file_obj.seek(pos)
            except Exception:
                pass
        return hasher.hexdigest()

    @staticmethod
    def to_bytes32(hex_hash: str) -> bytes:
        """Convert a 64-char hex digest (with optional 0x prefix) into Solidity bytes32."""
        clean = (hex_hash or '').strip().lower()
        if clean.startswith('0x'):
            clean = clean[2:]
        if len(clean) != 64:
            raise ValueError('SHA-256 hash must be 64 hexadecimal characters (32 bytes).')
        return bytes.fromhex(clean)

    @staticmethod
    def bytes32_to_hex(raw: bytes) -> str:
        """Convert a Solidity bytes32 value to lowercase 64-char hex string."""
        if not raw:
            return ''
        return bytes(raw).hex().lower()

    @staticmethod
    def compute_company_ref(company) -> bytes:
        """Derive non-PII bytes32 organization identifier for on-chain authorization checks."""
        seed = f'trustdoc:company:{company.id}:{company.registration_number.strip().upper()}'
        return hashlib.sha256(seed.encode('utf-8')).digest()

    @staticmethod
    def compute_document_ref(verification_id: str, version: int = 1) -> str:
        """Compute canonical 0x-prefixed bytes32 ledger reference for a Verification ID."""
        seed = f'trustdoc:doc:{verification_id.strip().upper()}:v{version}'
        return '0x' + hashlib.sha256(seed.encode('utf-8')).hexdigest()

    @staticmethod
    def build_verification_url(verification_id: str) -> str:
        base_url = getattr(settings, 'FRONTEND_BASE_URL', 'http://localhost:5173').rstrip('/')
        return f'{base_url}/verify?id={verification_id}'

    @staticmethod
    def generate_qr_code_png(verification_url: str) -> bytes:
        """Render a PNG QR code pointing to the public TrustDoc verification URL."""
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(verification_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color='#03392a', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        return buf.getvalue()

