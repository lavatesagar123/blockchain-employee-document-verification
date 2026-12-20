"""Serializers for blockchain transactions, contract deployments, and authorization actions."""

from rest_framework import serializers
from web3 import Web3

from apps.blockchain.models import BlockchainTransaction, SmartContractDeployment


class SmartContractDeploymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SmartContractDeployment
        fields = [
            'id',
            'contract_name',
            'network',
            'chain_id',
            'contract_address',
            'deployer_address',
            'deploy_tx_hash',
            'block_number',
            'is_active',
            'created_at',
        ]
        read_only_fields = fields


class BlockchainTransactionSerializer(serializers.ModelSerializer):
    document_verification_id = serializers.SerializerMethodField()
    company_name = serializers.SerializerMethodField()

    class Meta:
        model = BlockchainTransaction
        fields = [
            'id',
            'tx_hash',
            'action',
            'status',
            'network',
            'chain_id',
            'contract_address',
            'block_number',
            'gas_used',
            'signer_address',
            'company',
            'company_name',
            'document',
            'document_verification_id',
            'error_message',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_document_verification_id(self, obj):
        return obj.document.verification_id if obj.document else ''

    def get_company_name(self, obj):
        return obj.company.name if obj.company else ''


class CompanyWalletAuthorizeSerializer(serializers.Serializer):
    wallet_address = serializers.CharField(max_length=42, required=False, allow_blank=True, default='')

    def validate_wallet_address(self, value):
        clean = (value or '').strip()
        if clean and not Web3.is_address(clean):
            raise serializers.ValidationError('Invalid EVM wallet address format.')
        return Web3.to_checksum_address(clean) if clean else ''

