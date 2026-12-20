"""Live ephemeral Ganache EVM helper for blockchain smart-contract & API tests."""

import glob
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

from django.test import override_settings
from eth_account import Account
from web3 import Web3

from apps.blockchain.services import BlockchainService


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def _resolve_ganache_cmd(port: int, private_key_hex: str) -> list[str]:
    accounts_arg = f'0x{private_key_hex},1000000000000000000000'
    base_args = ['--port', str(port), '--chain.chainId', '1337', '--wallet.accounts', accounts_arg, '--quiet']

    # Prefer cached CLI JS directly via node for sub-2s startup
    local_app_data = os.environ.get('LOCALAPPDATA', '')
    if local_app_data:
        pattern = str(
            Path(local_app_data) / 'npm-cache' / '_npx' / '*' / 'node_modules' / 'ganache' / 'dist' / 'node' / 'cli.js'
        )
        matches = glob.glob(pattern)
        if matches and shutil.which('node'):
            return ['node', matches[0], *base_args]

    ganache_bin = shutil.which('ganache')
    if ganache_bin:
        return [ganache_bin, *base_args]

    npx_bin = shutil.which('npx.cmd') or shutil.which('npx')
    if npx_bin:
        return [npx_bin, '--yes', 'ganache', *base_args]

    raise RuntimeError('Neither ganache nor node/npx was found to run the local EVM node for tests.')


class GanacheEVMTestMixin:
    """Starts an isolated local Ganache EVM JSON-RPC node and deploys DocumentRegistry.sol once per class."""

    evm_process = None
    evm_rpc_url = ''
    evm_signer_key = ''
    evm_contract_address = ''
    _evm_settings_override = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        acct = Account.create()
        pk_hex = acct.key.hex().lstrip('0x')
        port = _find_free_port()
        cmd = _resolve_ganache_cmd(port=port, private_key_hex=pk_hex)

        cls.evm_process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.addClassCleanup(cls._stop_ganache)

        cls.evm_rpc_url = f'http://127.0.0.1:{port}'
        cls.evm_signer_key = f'0x{pk_hex}'

        w3 = Web3(Web3.HTTPProvider(cls.evm_rpc_url))
        deadline = time.time() + 15
        connected = False
        while time.time() < deadline:
            if cls.evm_process.poll() is not None:
                raise RuntimeError('Ganache test EVM process exited prematurely.')
            if w3.is_connected():
                connected = True
                break
            time.sleep(0.25)

        if not connected:
            raise RuntimeError(f'Timed out waiting for local Ganache EVM at {cls.evm_rpc_url}.')

        cls._evm_settings_override = override_settings(
            BLOCKCHAIN_ENABLED=True,
            BLOCKCHAIN_NETWORK='ganache-local',
            BLOCKCHAIN_CHAIN_ID=1337,
            BLOCKCHAIN_RPC_URL=cls.evm_rpc_url,
            BLOCKCHAIN_PRIVATE_KEY=cls.evm_signer_key,
            BLOCKCHAIN_CONTRACT_ADDRESS='',
            BLOCKCHAIN_TX_TIMEOUT=60,
        )
        cls._evm_settings_override.enable()
        cls.addClassCleanup(cls._evm_settings_override.disable)

        deployment = BlockchainService.deploy_contract(network_name='ganache-local')
        cls.evm_contract_address = deployment.contract_address
        cls._addr_override = override_settings(BLOCKCHAIN_CONTRACT_ADDRESS=cls.evm_contract_address)
        cls._addr_override.enable()
        cls.addClassCleanup(cls._addr_override.disable)

    @classmethod
    def _stop_ganache(cls):
        if cls.evm_process and cls.evm_process.poll() is None:
            cls.evm_process.terminate()
            try:
                cls.evm_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.evm_process.kill()

