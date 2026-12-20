"""Management command to compile and deploy DocumentRegistry.sol to an EVM network."""

from django.core.management.base import BaseCommand

from apps.blockchain.services import BlockchainService


class Command(BaseCommand):
    help = 'Compile DocumentRegistry.sol and deploy it via configured Web3 RPC and signer private key.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--network',
            type=str,
            default=None,
            help='Optional network label (e.g., polygon-amoy, sepolia, local-evm).',
        )

    def handle(self, *args, **options):
        deployment = BlockchainService.deploy_contract(network_name=options.get('network'))
        self.stdout.write(
            self.style.SUCCESS(
                f'Deployed {deployment.contract_name} on {deployment.network} '
                f'(chain_id={deployment.chain_id})\n'
                f'  Contract Address: {deployment.contract_address}\n'
                f'  Deploy Tx Hash  : {deployment.deploy_tx_hash}\n'
                f'  Block Number    : {deployment.block_number}\n'
                f'  Deployer        : {deployment.deployer_address}'
            )
        )

