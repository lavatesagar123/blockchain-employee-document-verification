"""Web3.py integration for compiling, deploying, signing, and querying DocumentRegistry.sol."""

import json
import os
from datetime import datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from eth_account import Account
from eth_typing import ChecksumAddress
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from apps.blockchain.exceptions import (
    BlockchainConfigurationError,
    BlockchainTransactionError,
    BlockchainUnavailableError,
    IssuerNotAuthorizedError,
)
from apps.blockchain.models import BlockchainTransaction, SmartContractDeployment
from apps.blockchain.services.hash_service import HashService

SOLC_VERSION = '0.8.20'
CONTRACT_DIR = Path(__file__).resolve().parent.parent / 'contracts'
CONTRACT_SOL_PATH = CONTRACT_DIR / 'DocumentRegistry.sol'
CONTRACT_ARTIFACT_PATH = CONTRACT_DIR / 'DocumentRegistry.json'

ZERO_ADDRESS = '0x0000000000000000000000000000000000000000'
ZERO_BYTES32 = b'\x00' * 32

ONCHAIN_STATUS_MAP = {
    0: 'NONE',
    1: 'ACTIVE',
    2: 'REVOKED',
    3: 'SUPERSEDED',
}


def _normalize_hex_0x(value: str) -> str:
    clean = (value or '').strip()
    if not clean:
        return ''
    return clean if clean.startswith('0x') else f'0x{clean}'


class BlockchainService:
    """Stateless service bridging TrustDoc Django models and the DocumentRegistry smart contract."""

    @staticmethod
    def compile_contract(save_artifact: bool = True, force_recompile: bool = False) -> dict:
        """Compile DocumentRegistry.sol (or load cached ABI + bytecode artifact)."""
        if CONTRACT_ARTIFACT_PATH.exists() and not force_recompile:
            with open(CONTRACT_ARTIFACT_PATH, 'r', encoding='utf-8') as fh:
                artifact = json.load(fh)
            if artifact.get('abi') and artifact.get('bytecode'):
                return artifact

        import solcx

        installed = [str(v) for v in solcx.get_installed_solc_versions()]
        if SOLC_VERSION not in installed:
            solcx.install_solc(SOLC_VERSION)
        solcx.set_solc_version(SOLC_VERSION)

        compiled = solcx.compile_files(
            [str(CONTRACT_SOL_PATH)],
            output_values=['abi', 'bin'],
            solc_version=SOLC_VERSION,
        )

        target_key = None
        for key in compiled.keys():
            if key.endswith(':DocumentRegistry'):
                target_key = key
                break
        if target_key is None:
            raise BlockchainConfigurationError('DocumentRegistry contract symbol not found in compilation output.')

        contract_data = compiled[target_key]
        artifact = {
            'contract_name': 'DocumentRegistry',
            'solc_version': SOLC_VERSION,
            'abi': contract_data['abi'],
            'bytecode': _normalize_hex_0x(contract_data['bin']),
        }

        if save_artifact:
            CONTRACT_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(CONTRACT_ARTIFACT_PATH, 'w', encoding='utf-8') as fh:
                json.dump(artifact, fh, indent=2)

        return artifact

    @staticmethod
    def get_config() -> dict:
        rpc_url = (getattr(settings, 'BLOCKCHAIN_RPC_URL', '') or os.environ.get('BLOCKCHAIN_RPC_URL', '')).strip()
        private_key = (
            getattr(settings, 'BLOCKCHAIN_PRIVATE_KEY', '') or os.environ.get('BLOCKCHAIN_PRIVATE_KEY', '')
        ).strip()
        contract_address = (
            getattr(settings, 'BLOCKCHAIN_CONTRACT_ADDRESS', '')
            or os.environ.get('BLOCKCHAIN_CONTRACT_ADDRESS', '')
        ).strip()
        network = (
            getattr(settings, 'BLOCKCHAIN_NETWORK', '') or os.environ.get('BLOCKCHAIN_NETWORK', 'polygon-amoy')
        ).strip()
        chain_id_raw = getattr(settings, 'BLOCKCHAIN_CHAIN_ID', None) or os.environ.get('BLOCKCHAIN_CHAIN_ID', '')
        chain_id = int(chain_id_raw) if str(chain_id_raw).strip().isdigit() else None

        enabled_setting = getattr(settings, 'BLOCKCHAIN_ENABLED', None)
        if enabled_setting is None:
            enabled_env = os.environ.get('BLOCKCHAIN_ENABLED', '')
            enabled = enabled_env.lower() == 'true' if enabled_env else bool(rpc_url)
        else:
            enabled = bool(enabled_setting)

        timeout = int(getattr(settings, 'BLOCKCHAIN_TX_TIMEOUT', 120) or 120)

        return {
            'enabled': enabled,
            'rpc_url': rpc_url,
            'private_key': private_key,
            'contract_address': contract_address,
            'network': network,
            'chain_id': chain_id,
            'timeout': timeout,
        }

    @staticmethod
    def is_configured(require_signer: bool = False) -> bool:
        cfg = BlockchainService.get_config()
        if not cfg['enabled'] or not cfg['rpc_url']:
            return False
        if require_signer and not cfg['private_key']:
            return False
        return True

    @staticmethod
    def get_web3() -> Web3:
        cfg = BlockchainService.get_config()
        if not cfg['enabled'] or not cfg['rpc_url']:
            raise BlockchainConfigurationError('Blockchain RPC URL is not configured in environment variables.')

        try:
            w3 = Web3(Web3.HTTPProvider(cfg['rpc_url'], request_kwargs={'timeout': 15}))
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
            if not w3.is_connected():
                raise BlockchainUnavailableError(f"Unable to connect to EVM RPC at {cfg['rpc_url']}.")
            return w3
        except BlockchainUnavailableError:
            raise
        except Exception as exc:
            raise BlockchainUnavailableError(f'Blockchain node connection failed: {exc}') from exc

    @staticmethod
    def get_signer_account():
        cfg = BlockchainService.get_config()
        pk = cfg['private_key']
        if not pk:
            raise BlockchainConfigurationError('BLOCKCHAIN_PRIVATE_KEY is not configured.')
        try:
            return Account.from_key(pk)
        except Exception as exc:
            raise BlockchainConfigurationError(f'Invalid BLOCKCHAIN_PRIVATE_KEY: {exc}') from exc

    @staticmethod
    def resolve_contract_address() -> ChecksumAddress:
        cfg = BlockchainService.get_config()
        addr = cfg['contract_address']
        if not addr:
            deployment = SmartContractDeployment.objects.filter(is_active=True).order_by('-created_at').first()
            if deployment:
                addr = deployment.contract_address
        if not addr or not Web3.is_address(addr):
            raise BlockchainConfigurationError(
                'DocumentRegistry contract address is not configured. Deploy the contract or set BLOCKCHAIN_CONTRACT_ADDRESS.'
            )
        return Web3.to_checksum_address(addr)

    @staticmethod
    def get_contract(w3: Web3 | None = None):
        w3 = w3 or BlockchainService.get_web3()
        contract_address = BlockchainService.resolve_contract_address()
        artifact = BlockchainService.compile_contract(save_artifact=True)

        try:
            code = w3.eth.get_code(contract_address)
        except Exception as exc:
            raise BlockchainUnavailableError(f'Failed to inspect contract code on-chain: {exc}') from exc

        if not code or code == b'\x00' or code == b'':
            raise BlockchainConfigurationError(
                f'No deployed smart contract bytecode found at {contract_address} on connected network.'
            )

        contract = w3.eth.contract(address=contract_address, abi=artifact['abi'])
        return w3, contract, contract_address

    @staticmethod
    def _build_gas_params(w3: Web3) -> dict:
        """Select EIP-1559 or legacy gas pricing compatible with both Polygon Amoy and local EVM."""
        try:
            latest_block = w3.eth.get_block('latest')
            base_fee = latest_block.get('baseFeePerGas')
        except Exception:
            base_fee = None

        if base_fee is not None:
            try:
                priority_fee = w3.eth.max_priority_fee
            except Exception:
                priority_fee = w3.to_wei(2, 'gwei')
            max_fee = max(base_fee * 2 + priority_fee, priority_fee + base_fee)
            return {
                'maxPriorityFeePerGas': priority_fee,
                'maxFeePerGas': max_fee,
            }

        return {'gasPrice': w3.eth.gas_price}

    @staticmethod
    def _sign_and_send_tx(
        w3: Web3,
        tx_builder,
        action: str,
        contract_address: str = '',
        company=None,
        document=None,
        actor=None,
    ) -> tuple[dict, BlockchainTransaction]:
        cfg = BlockchainService.get_config()
        acct = BlockchainService.get_signer_account()
        chain_id = cfg['chain_id'] or w3.eth.chain_id
        network = cfg['network'] or f'chain-{chain_id}'

        tx_record = BlockchainTransaction.objects.create(
            action=action,
            status=BlockchainTransaction.STATUS_PENDING,
            network=network,
            chain_id=chain_id,
            contract_address=contract_address,
            signer_address=acct.address,
            company=company,
            document=document,
            initiated_by=actor if getattr(actor, 'is_authenticated', False) else None,
        )

        try:
            nonce = w3.eth.get_transaction_count(acct.address, 'pending')
            tx_params = {
                'from': acct.address,
                'nonce': nonce,
                'chainId': chain_id,
                **BlockchainService._build_gas_params(w3),
            }
            try:
                estimated = tx_builder.estimate_gas({'from': acct.address})
                tx_params['gas'] = int(estimated * 1.25)
            except Exception as est_exc:
                raise BlockchainTransactionError(f'Transaction simulation reverted: {est_exc}') from est_exc

            built_tx = tx_builder.build_transaction(tx_params)
            signed_tx = acct.sign_transaction(built_tx)
            raw_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            tx_hash_hex = _normalize_hex_0x(raw_hash.hex())

            tx_record.tx_hash = tx_hash_hex
            tx_record.save(update_fields=['tx_hash', 'updated_at'])

            receipt = w3.eth.wait_for_transaction_receipt(raw_hash, timeout=cfg['timeout'])
            receipt_tx_hash = _normalize_hex_0x(receipt['transactionHash'].hex())
            block_num = int(receipt['blockNumber'])
            gas_used = receipt.get('gasUsed', 0)
            contract_addr = receipt.get('contractAddress') or contract_address

            if receipt.get('status') != 1:
                tx_record.status = BlockchainTransaction.STATUS_FAILED
                tx_record.block_number = block_num
                tx_record.gas_used = gas_used
                tx_record.error_message = 'EVM transaction reverted during execution (status=0).'
                tx_record.save(
                    update_fields=['status', 'block_number', 'gas_used', 'error_message', 'updated_at']
                )
                raise BlockchainTransactionError(tx_record.error_message)

            tx_record.status = BlockchainTransaction.STATUS_CONFIRMED
            tx_record.tx_hash = receipt_tx_hash
            tx_record.block_number = block_num
            tx_record.gas_used = gas_used
            if contract_addr:
                tx_record.contract_address = contract_addr
            tx_record.save(
                update_fields=[
                    'status',
                    'tx_hash',
                    'block_number',
                    'gas_used',
                    'contract_address',
                    'updated_at',
                ]
            )

            return {
                'tx_hash': receipt_tx_hash,
                'block_number': block_num,
                'gas_used': gas_used,
                'contract_address': tx_record.contract_address,
                'network': network,
                'chain_id': chain_id,
                'signer_address': acct.address,
            }, tx_record

        except BlockchainTransactionError:
            raise
        except Exception as exc:
            tx_record.status = BlockchainTransaction.STATUS_FAILED
            tx_record.error_message = str(exc)
            tx_record.save(update_fields=['status', 'error_message', 'updated_at'])
            raise BlockchainUnavailableError(f'Blockchain transaction failed: {exc}') from exc

    @staticmethod
    def deploy_contract(network_name: str | None = None, actor=None) -> SmartContractDeployment:
        """Compile and deploy DocumentRegistry.sol to the active Web3 EVM network."""
        artifact = BlockchainService.compile_contract(save_artifact=True, force_recompile=True)
        w3 = BlockchainService.get_web3()
        cfg = BlockchainService.get_config()
        acct = BlockchainService.get_signer_account()
        chain_id = cfg['chain_id'] or w3.eth.chain_id
        network = network_name or cfg['network'] or f'chain-{chain_id}'

        contract_factory = w3.eth.contract(abi=artifact['abi'], bytecode=artifact['bytecode'])
        tx_builder = contract_factory.constructor()

        receipt_meta, _ = BlockchainService._sign_and_send_tx(
            w3=w3,
            tx_builder=tx_builder,
            action=BlockchainTransaction.ACTION_DEPLOY,
            actor=actor,
        )

        deployed_addr = Web3.to_checksum_address(receipt_meta['contract_address'])
        SmartContractDeployment.objects.filter(is_active=True).update(is_active=False)

        deployment = SmartContractDeployment.objects.create(
            contract_name='DocumentRegistry',
            network=network,
            chain_id=chain_id,
            contract_address=deployed_addr,
            deployer_address=acct.address,
            deploy_tx_hash=receipt_meta['tx_hash'],
            block_number=receipt_meta['block_number'],
            abi_json=artifact['abi'],
            is_active=True,
        )
        return deployment

    @staticmethod
    def authorize_company(company, actor=None) -> dict:
        """Authorize an approved company on DocumentRegistry.sol."""
        w3, contract, contract_address = BlockchainService.get_contract()
        company_ref = HashService.compute_company_ref(company)
        wallet_addr = (
            Web3.to_checksum_address(company.wallet_address)
            if company.wallet_address and Web3.is_address(company.wallet_address)
            else ZERO_ADDRESS
        )

        tx_builder = contract.functions.authorizeCompany(company_ref, wallet_addr)
        meta, _ = BlockchainService._sign_and_send_tx(
            w3=w3,
            tx_builder=tx_builder,
            action=BlockchainTransaction.ACTION_AUTHORIZE_COMPANY,
            contract_address=contract_address,
            company=company,
            actor=actor,
        )

        company.blockchain_authorized = True
        company.blockchain_auth_tx_hash = meta['tx_hash']
        company.save(update_fields=['blockchain_authorized', 'blockchain_auth_tx_hash', 'updated_at'])
        return meta

    @staticmethod
    def revoke_company(company, actor=None) -> dict:
        """Revoke an organization's issuing permission on DocumentRegistry.sol."""
        w3, contract, contract_address = BlockchainService.get_contract()
        company_ref = HashService.compute_company_ref(company)
        wallet_addr = (
            Web3.to_checksum_address(company.wallet_address)
            if company.wallet_address and Web3.is_address(company.wallet_address)
            else ZERO_ADDRESS
        )

        tx_builder = contract.functions.revokeCompany(company_ref, wallet_addr)
        meta, _ = BlockchainService._sign_and_send_tx(
            w3=w3,
            tx_builder=tx_builder,
            action=BlockchainTransaction.ACTION_REVOKE_COMPANY,
            contract_address=contract_address,
            company=company,
            actor=actor,
        )

        company.blockchain_authorized = False
        company.blockchain_auth_tx_hash = meta['tx_hash']
        company.save(update_fields=['blockchain_authorized', 'blockchain_auth_tx_hash', 'updated_at'])
        return meta

    @staticmethod
    def register_document(document, actor=None) -> dict:
        """Register the SHA-256 hash of an issued document on DocumentRegistry.sol."""
        if not document.company or document.company.status != 'approved':
            raise IssuerNotAuthorizedError('Company must be Super-Admin approved before on-chain registration.')
        if not document.file_hash:
            raise BlockchainConfigurationError('Document SHA-256 hash must be computed before blockchain registration.')

        w3, contract, contract_address = BlockchainService.get_contract()
        company_ref = HashService.compute_company_ref(document.company)

        # Ensure company authorization exists on-chain before registering
        is_company_auth = contract.functions.authorizedCompanies(company_ref).call()
        if not is_company_auth:
            raise IssuerNotAuthorizedError(
                f'Company "{document.company.name}" is not authorized on DocumentRegistry ({contract_address}).'
            )

        doc_hash_bytes32 = HashService.to_bytes32(document.file_hash)
        prev_vid = document.previous_document.verification_id if document.previous_document else ''
        action = (
            BlockchainTransaction.ACTION_REISSUE_DOCUMENT
            if prev_vid
            else BlockchainTransaction.ACTION_REGISTER_DOCUMENT
        )

        # If previous version was never confirmed on the active contract (e.g. old local chain or pending tx),
        # register the new version without linking an on-chain previousVersionId so Solidity does not revert.
        if prev_vid:
            prev_exists = contract.functions.verifyDocument(prev_vid, b'\x00' * 32).call()[0]
            if not prev_exists:
                prev_vid = ''

        tx_builder = contract.functions.registerDocument(
            document.verification_id,
            doc_hash_bytes32,
            company_ref,
            document.document_type,
            int(document.version or 1),
            prev_vid,
        )

        try:
            meta, _ = BlockchainService._sign_and_send_tx(
                w3=w3,
                tx_builder=tx_builder,
                action=action,
                contract_address=contract_address,
                company=document.company,
                document=document,
                actor=actor,
            )
        except Exception as exc:
            document.blockchain_status = document.BLOCKCHAIN_FAILED
            document.blockchain_error = str(exc)
            document.save(update_fields=['blockchain_status', 'blockchain_error', 'updated_at'])
            raise

        document.transaction_hash = meta['tx_hash']
        document.block_number = meta['block_number']
        document.contract_address = meta['contract_address']
        document.blockchain_network = meta['network']
        document.blockchain_doc_ref = HashService.compute_document_ref(
            document.verification_id, int(document.version or 1)
        )
        document.issuer_wallet_address = meta['signer_address']
        document.blockchain_status = document.BLOCKCHAIN_CONFIRMED
        document.blockchain_error = ''
        document.blockchain_registered_at = timezone.now()
        document.save(
            update_fields=[
                'transaction_hash',
                'block_number',
                'contract_address',
                'blockchain_network',
                'blockchain_doc_ref',
                'issuer_wallet_address',
                'blockchain_status',
                'blockchain_error',
                'blockchain_registered_at',
                'updated_at',
            ]
        )

        return meta

    @staticmethod
    def revoke_document(document, reason: str, actor=None) -> dict:
        """Revoke an existing document on DocumentRegistry.sol."""
        w3, contract, contract_address = BlockchainService.get_contract()

        tx_builder = contract.functions.revokeDocument(document.verification_id, reason.strip())
        meta, _ = BlockchainService._sign_and_send_tx(
            w3=w3,
            tx_builder=tx_builder,
            action=BlockchainTransaction.ACTION_REVOKE_DOCUMENT,
            contract_address=contract_address,
            company=document.company,
            document=document,
            actor=actor,
        )
        return meta

    @staticmethod
    def verify_on_chain(verification_id: str, uploaded_hash_hex: str = '') -> dict:
        """Query DocumentRegistry.sol to retrieve proof, issuer authorization, and hash match."""
        w3, contract, contract_address = BlockchainService.get_contract()
        cfg = BlockchainService.get_config()
        chain_id = cfg['chain_id'] or w3.eth.chain_id
        network = cfg['network'] or f'chain-{chain_id}'

        uploaded_bytes32 = (
            HashService.to_bytes32(uploaded_hash_hex) if uploaded_hash_hex else ZERO_BYTES32
        )

        exists, hash_matches, issuer_authorized, status_code, issuer_addr, stored_bytes32, ts, version = (
            contract.functions.verifyDocument(verification_id, uploaded_bytes32).call()
        )

        doc_details = contract.functions.getDocument(verification_id).call()
        # (documentHash, issuer, companyRef, documentType, timestamp, status, version, previousVersionId)
        company_ref_hex = HashService.bytes32_to_hex(doc_details[2])
        doc_type = doc_details[3]
        prev_version_id = doc_details[7]

        return {
            'exists': bool(exists),
            'hash_matches': bool(hash_matches),
            'issuer_authorized': bool(issuer_authorized),
            'onchain_status_code': int(status_code),
            'onchain_status': ONCHAIN_STATUS_MAP.get(int(status_code), 'UNKNOWN'),
            'issuer_address': issuer_addr,
            'stored_hash': HashService.bytes32_to_hex(stored_bytes32),
            'company_ref': f'0x{company_ref_hex}' if company_ref_hex else '',
            'document_type': doc_type,
            'registered_timestamp': ts,
            'registered_at_iso': (
                datetime.fromtimestamp(ts, tz=dt_timezone.utc).isoformat() if ts else None
            ),
            'version': int(version),
            'previous_version_id': prev_version_id,
            'contract_address': contract_address,
            'network': network,
            'chain_id': chain_id,
        }

    @staticmethod
    def get_status_summary() -> dict:
        """Return safe, non-secret diagnostics for configured network & active deployment."""
        cfg = BlockchainService.get_config()
        deployment = SmartContractDeployment.objects.filter(is_active=True).order_by('-created_at').first()
        connected = False
        chain_id = cfg['chain_id']
        latest_block = None
        signer_address = ''
        error = ''

        if cfg['private_key']:
            try:
                signer_address = Account.from_key(cfg['private_key']).address
            except Exception:
                signer_address = ''

        if cfg['enabled'] and cfg['rpc_url']:
            try:
                w3 = BlockchainService.get_web3()
                connected = True
                chain_id = w3.eth.chain_id
                latest_block = w3.eth.block_number
            except Exception as exc:
                error = str(exc)
        else:
            error = 'Blockchain RPC not configured.'

        contract_address = cfg['contract_address'] or (deployment.contract_address if deployment else '')

        return {
            'enabled': cfg['enabled'],
            'connected': connected,
            'network': cfg['network'],
            'chain_id': chain_id,
            'latest_block': latest_block,
            'contract_address': contract_address,
            'signer_address': signer_address,
            'rpc_configured': bool(cfg['rpc_url']),
            'signer_configured': bool(cfg['private_key']),
            'active_deployment': (
                {
                    'network': deployment.network,
                    'chain_id': deployment.chain_id,
                    'contract_address': deployment.contract_address,
                    'deploy_tx_hash': deployment.deploy_tx_hash,
                    'block_number': deployment.block_number,
                    'created_at': deployment.created_at.isoformat(),
                }
                if deployment
                else None
            ),
            'error': error,
        }

