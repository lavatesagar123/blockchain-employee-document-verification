"""Database models tracking smart contract deployments and on-chain transactions."""

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class SmartContractDeployment(TimeStampedModel):
    """Stores deployed DocumentRegistry contract metadata and ABI."""

    objects = models.Manager()

    contract_name = models.CharField(max_length=100, default='DocumentRegistry')
    network = models.CharField(max_length=80, db_index=True)
    chain_id = models.PositiveBigIntegerField(default=0)
    contract_address = models.CharField(max_length=42, unique=True, db_index=True)
    deployer_address = models.CharField(max_length=42, blank=True, default='')
    deploy_tx_hash = models.CharField(max_length=66, blank=True, default='')
    block_number = models.PositiveBigIntegerField(null=True, blank=True)
    abi_json = models.JSONField(default=list)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'blockchain_contract_deployments'
        ordering = ['-created_at']
        verbose_name = 'Smart Contract Deployment'
        verbose_name_plural = 'Smart Contract Deployments'

    def __str__(self):
        return f'{self.contract_name} @ {self.contract_address} ({self.network})'


class BlockchainTransaction(TimeStampedModel):
    """Audit ledger for every real EVM transaction submitted by TrustDoc."""

    objects = models.Manager()

    ACTION_DEPLOY = 'deploy'
    ACTION_AUTHORIZE_COMPANY = 'authorize_company'
    ACTION_REVOKE_COMPANY = 'revoke_company'
    ACTION_REGISTER_DOCUMENT = 'register_document'
    ACTION_REISSUE_DOCUMENT = 'reissue_document'
    ACTION_REVOKE_DOCUMENT = 'revoke_document'

    ACTION_CHOICES = [
        (ACTION_DEPLOY, 'Deploy Contract'),
        (ACTION_AUTHORIZE_COMPANY, 'Authorize Company Issuer'),
        (ACTION_REVOKE_COMPANY, 'Revoke Company Issuer'),
        (ACTION_REGISTER_DOCUMENT, 'Register Document'),
        (ACTION_REISSUE_DOCUMENT, 'Reissue Document'),
        (ACTION_REVOKE_DOCUMENT, 'Revoke Document'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_FAILED = 'failed'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_FAILED, 'Failed'),
    ]

    tx_hash = models.CharField(max_length=66, blank=True, default='', db_index=True)
    action = models.CharField(max_length=40, choices=ACTION_CHOICES, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)

    network = models.CharField(max_length=80, blank=True, default='')
    chain_id = models.PositiveBigIntegerField(default=0)
    contract_address = models.CharField(max_length=42, blank=True, default='')
    block_number = models.PositiveBigIntegerField(null=True, blank=True)
    gas_used = models.PositiveBigIntegerField(null=True, blank=True)
    signer_address = models.CharField(max_length=42, blank=True, default='')

    company = models.ForeignKey(
        'employees.Company',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='blockchain_transactions',
    )
    document = models.ForeignKey(
        'documents.IssuedDocument',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='blockchain_transactions',
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='initiated_blockchain_transactions',
    )

    error_message = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'blockchain_transactions'
        ordering = ['-created_at']
        verbose_name = 'Blockchain Transaction'
        verbose_name_plural = 'Blockchain Transactions'

    def __str__(self):
        return f'{self.action} [{self.status}] {self.tx_hash or "no-tx"}'

