"""Domain exceptions for TrustDoc blockchain integration."""


class BlockchainError(Exception):
    """Base exception for blockchain operations."""


class BlockchainConfigurationError(BlockchainError):
    """Raised when RPC URL, private key, or contract address is not configured."""


class BlockchainUnavailableError(BlockchainError):
    """Raised when the configured EVM RPC node cannot be reached or times out."""


class BlockchainTransactionError(BlockchainError):
    """Raised when an EVM transaction fails to submit or reverts on-chain."""


class IssuerNotAuthorizedError(BlockchainError):
    """Raised when attempting to register on behalf of an unauthorized company/issuer."""

