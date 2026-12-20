"""End-to-end blockchain smart contract, hashing, QR, issuance, reissue, and verification tests."""

import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.blockchain.models import BlockchainTransaction, SmartContractDeployment
from apps.blockchain.services import BlockchainService, HashService
from apps.blockchain.test_utils import GanacheEVMTestMixin
from apps.documents.models import IssuedDocument
from apps.employees.models import Company, EmployeeProfile
from apps.hr.models import HRProfile

User = get_user_model()


class BlockchainWorkflowTests(GanacheEVMTestMixin, APITestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.temp_dir.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

        self.admin_user = User.objects.create_superuser(
            email='admin@chain.local',
            username='chain_admin',
            name='Chain Admin',
            password='AdminPassword123',
        )
        self.company = Company.objects.create(
            name='PolyChain Systems',
            registration_number='CIN-CHAIN-901',
            email='hr@polychain.io',
            city='Bengaluru',
            status=Company.STATUS_PENDING,
        )
        self.hr_user = User.objects.create_user(
            email='hr@polychain.io',
            password='HrPassword123',
            name='Neha Kapoor',
            role=User.ROLE_HR,
        )
        HRProfile.objects.create(user=self.hr_user, company=self.company, designation='Head HR')

        self.emp_user = User.objects.create_user(
            email='rohit@polychain.io',
            password='EmpPassword123',
            name='Rohit Sharma',
            role=User.ROLE_EMPLOYEE,
        )
        self.emp_profile = EmployeeProfile.objects.create(
            user=self.emp_user,
            company=self.company,
            employee_id='PC-EMP-101',
            designation='Protocol Engineer',
        )

    def _approve_and_authorize_company(self):
        self.client.force_authenticate(user=self.admin_user)
        res = self.client.post(
            reverse('admin-company-approve', kwargs={'company_id': self.company.id}),
            {'remarks': 'KYC verified'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.company.refresh_from_db()
        self.assertTrue(self.company.blockchain_authorized)
        self.assertTrue(self.company.blockchain_auth_tx_hash.startswith('0x'))

    def test_hash_sensitivity_qr_generation_and_deploy_command(self):
        h1 = HashService.generate_document_hash(b'%PDF-1.4 sample content A')
        h2 = HashService.generate_document_hash(b'%PDF-1.4 sample content B')
        self.assertEqual(len(h1), 64)
        self.assertNotEqual(h1, h2)

        # Verify deploy_contract command deploys a real contract on Ganache
        call_command('deploy_contract', network='ganache-local')
        latest = SmartContractDeployment.objects.filter(is_active=True).first()
        self.assertIsNotNone(latest)
        self.assertTrue(latest.contract_address.startswith('0x'))
        self.assertTrue(latest.deploy_tx_hash.startswith('0x'))
        self.assertGreater(latest.block_number, 0)

        # Verify status endpoint reports connected EVM node
        status_res = self.client.get(reverse('blockchain-status'))
        self.assertEqual(status_res.status_code, status.HTTP_200_OK)
        self.assertTrue(status_res.data['connected'])
        self.assertEqual(status_res.data['chain_id'], 1337)

    def test_full_issue_hash_register_qr_verify_tamper_revoke_and_suspend_flow(self):
        # 1. Pending company cannot issue
        self.client.force_authenticate(user=self.hr_user)
        blocked = self.client.post(
            reverse('hr-document-list-create'),
            {
                'document_type': 'offer_letter',
                'recipient_name': 'Rohit Sharma',
                'recipient_email': 'rohit@polychain.io',
                'designation': 'Protocol Engineer',
            },
            format='json',
        )
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)

        # 2. Super Admin approves company -> authorizes on DocumentRegistry.sol
        self._approve_and_authorize_company()

        # 3. HR issues document -> generates PDF -> SHA-256 -> registers on DocumentRegistry.sol
        self.client.force_authenticate(user=self.hr_user)
        issue_res = self.client.post(
            reverse('hr-document-list-create'),
            {
                'document_type': 'experience_letter',
                'recipient_name': 'Rohit Sharma',
                'recipient_email': 'rohit@polychain.io',
                'employee_id': 'PC-EMP-101',
                'designation': 'Protocol Engineer',
                'start_date': '2024-01-10',
                'end_date': '2026-06-30',
                'custom_description': 'Completed blockchain platform core architecture.',
            },
            format='json',
        )
        self.assertEqual(issue_res.status_code, status.HTTP_201_CREATED)
        vid = issue_res.data['verification_id']
        self.assertEqual(issue_res.data['blockchain_status'], 'confirmed')
        self.assertTrue(issue_res.data['transaction_hash'].startswith('0x'))
        self.assertGreater(issue_res.data['block_number'], 0)
        self.assertEqual(issue_res.data['contract_address'], self.evm_contract_address)
        self.assertEqual(len(issue_res.data['file_hash']), 64)

        # Confirm ZERO employee PII was written on-chain
        _, contract, _ = BlockchainService.get_contract()
        onchain_tuple = contract.functions.getDocument(vid).call()
        # (documentHash, issuer, companyRef, documentType, timestamp, status, version, previousVersionId)
        self.assertEqual(HashService.bytes32_to_hex(onchain_tuple[0]), issue_res.data['file_hash'])
        self.assertEqual(onchain_tuple[3], 'experience_letter')
        self.assertEqual(onchain_tuple[5], 1)  # DocStatus.Active
        self.assertEqual(onchain_tuple[6], 1)  # version 1

        # 4. QR PNG endpoint returns valid PNG
        self.client.force_authenticate(user=None)
        qr_res = self.client.get(reverse('blockchain-document-qr', kwargs={'identifier': vid}))
        self.assertEqual(qr_res.status_code, status.HTTP_200_OK)
        self.assertEqual(qr_res['Content-Type'], 'image/png')
        self.assertTrue(qr_res.content.startswith(b'\x89PNG'))

        # 5. Download stored PDF & verify uploaded exact PDF -> VERIFIED
        self.client.force_authenticate(user=self.emp_user)
        dl_res = self.client.get(reverse('employee-document-download', kwargs={'identifier': vid}))
        self.assertEqual(dl_res.status_code, status.HTTP_200_OK)
        exact_pdf = b''.join(dl_res.streaming_content)
        self.assertEqual(HashService.generate_document_hash(exact_pdf), issue_res.data['file_hash'])

        self.client.force_authenticate(user=None)
        verify_ok = self.client.post(
            reverse('public-verify-file'),
            {
                'verification_id': vid,
                'document_file': SimpleUploadedFile('exp.pdf', exact_pdf, content_type='application/pdf'),
            },
            format='multipart',
        )
        self.assertEqual(verify_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_ok.data['verification_status'], 'VERIFIED')
        self.assertTrue(verify_ok.data['is_authentic'])
        self.assertTrue(verify_ok.data['hash_matches'])
        self.assertTrue(verify_ok.data['issuer_authorized'])

        # 6. Modify 1 byte of PDF -> DOCUMENT MODIFIED
        tampered_pdf = exact_pdf + b' '
        verify_tampered = self.client.post(
            reverse('public-verify-file'),
            {
                'verification_id': vid,
                'document_file': SimpleUploadedFile('tampered.pdf', tampered_pdf, content_type='application/pdf'),
            },
            format='multipart',
        )
        self.assertEqual(verify_tampered.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_tampered.data['verification_status'], 'DOCUMENT MODIFIED')
        self.assertFalse(verify_tampered.data['is_authentic'])
        self.assertFalse(verify_tampered.data['hash_matches'])

        # 7. Suspend company -> on-chain revokeCompany -> ISSUER UNVERIFIED
        self.client.force_authenticate(user=self.admin_user)
        sus_res = self.client.post(
            reverse('admin-company-suspend', kwargs={'company_id': self.company.id}),
            {'remarks': 'Temporary suspension'},
            format='json',
        )
        self.assertEqual(sus_res.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=None)
        verify_unauth = self.client.get(reverse('public-verify-id', kwargs={'verification_id': vid}))
        self.assertEqual(verify_unauth.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_unauth.data['verification_status'], 'ISSUER UNVERIFIED')
        self.assertFalse(verify_unauth.data['is_authentic'])
        self.assertFalse(verify_unauth.data['issuer_authorized'])

        # Reactivate -> returns to VERIFIED before revoking document
        self.client.force_authenticate(user=self.admin_user)
        self.client.post(reverse('admin-company-reactivate', kwargs={'company_id': self.company.id}), {}, format='json')

        # 8. Revoke document -> REVOKED
        self.client.force_authenticate(user=self.hr_user)
        rev_res = self.client.post(
            reverse('document-revoke', kwargs={'identifier': vid}),
            {'reason': 'End date typo corrected via reissue'},
            format='json',
        )
        self.assertEqual(rev_res.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=None)
        verify_rev = self.client.get(reverse('public-verify-id', kwargs={'verification_id': vid}))
        self.assertEqual(verify_rev.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_rev.data['verification_status'], 'REVOKED')
        self.assertFalse(verify_rev.data['is_authentic'])

    def test_reissue_preserves_v1_proof_and_supersedes_on_chain(self):
        self._approve_and_authorize_company()
        self.client.force_authenticate(user=self.hr_user)

        v1_res = self.client.post(
            reverse('hr-document-list-create'),
            {
                'document_type': 'offer_letter',
                'recipient_name': 'Rohit Sharma',
                'recipient_email': 'rohit@polychain.io',
                'employee_id': 'PC-EMP-101',
                'designation': 'Software Engineer',
                'compensation': 'INR 12,00,000',
            },
            format='json',
        )
        self.assertEqual(v1_res.status_code, status.HTTP_201_CREATED)
        v1_vid = v1_res.data['verification_id']
        v1_tx = v1_res.data['transaction_hash']
        v1_hash = v1_res.data['file_hash']

        # Reissue corrected v2
        v2_res = self.client.post(
            reverse('blockchain-document-reissue', kwargs={'identifier': v1_vid}),
            {
                'document_type': 'offer_letter',
                'recipient_name': 'Rohit Sharma',
                'recipient_email': 'rohit@polychain.io',
                'employee_id': 'PC-EMP-101',
                'designation': 'Senior Protocol Engineer',
                'compensation': 'INR 16,00,000',
                'remarks': 'Updated title & compensation',
            },
            format='json',
        )
        self.assertEqual(v2_res.status_code, status.HTTP_201_CREATED)
        v2_vid = v2_res.data['verification_id']
        self.assertEqual(v2_res.data['version'], 2)
        self.assertEqual(v2_res.data['previous_verification_id'], v1_vid)
        self.assertNotEqual(v2_res.data['transaction_hash'], v1_tx)
        self.assertNotEqual(v2_res.data['file_hash'], v1_hash)

        # v1 DB row retains its historical transaction_hash & file_hash, status -> superseded
        v1_doc = IssuedDocument.objects.get(verification_id=v1_vid)
        self.assertEqual(v1_doc.status, IssuedDocument.STATUS_SUPERSEDED)
        self.assertEqual(v1_doc.transaction_hash, v1_tx)
        self.assertEqual(v1_doc.file_hash, v1_hash)

        # v1 verification reports SUPERSEDED; v2 reports VERIFIED
        self.client.force_authenticate(user=None)
        check_v1 = self.client.get(reverse('public-verify-id', kwargs={'verification_id': v1_vid}))
        self.assertEqual(check_v1.status_code, status.HTTP_200_OK)
        self.assertEqual(check_v1.data['onchain_status'], 'SUPERSEDED')
        self.assertEqual(check_v1.data['superseded_by_id'], v2_vid)
        self.assertFalse(check_v1.data['is_authentic'])

        check_v2 = self.client.get(reverse('public-verify-id', kwargs={'verification_id': v2_vid}))
        self.assertEqual(check_v2.status_code, status.HTTP_200_OK)
        self.assertEqual(check_v2.data['verification_status'], 'VERIFIED')
        self.assertTrue(check_v2.data['is_authentic'])
        self.assertEqual(check_v2.data['previous_version_id'], v1_vid)

        # Confirm transaction audit trail records in MySQL/DB
        tx_res = self.client.get(reverse('blockchain-transactions'))
        self.assertEqual(tx_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(user=self.admin_user)
        tx_admin = self.client.get(reverse('blockchain-transactions'))
        self.assertEqual(tx_admin.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(BlockchainTransaction.objects.filter(status='confirmed').count(), 3)

    def test_not_found_and_service_unavailable_statuses(self):
        missing = self.client.get(reverse('public-verify-id', kwargs={'verification_id': 'VC-DOES-NOT-EXIST'}))
        self.assertEqual(missing.status_code, status.HTTP_404_NOT_FOUND)

        # DB row that was never anchored on-chain must NOT verify as authentic
        unregistered = IssuedDocument.objects.create(
            verification_id='VC-2026-UNANCHORED',
            reference_number='TD/HR/2026/9999',
            document_type=IssuedDocument.TYPE_OFFER,
            company=self.company,
            issuer_name=self.company.name,
            recipient_name='Fake Check',
            recipient_email='fake@polychain.io',
            designation='Engineer',
            file_hash='a' * 64,
            blockchain_status=IssuedDocument.BLOCKCHAIN_UNREGISTERED,
        )
        res_unreg = self.client.get(
            reverse('public-verify-id', kwargs={'verification_id': unregistered.verification_id})
        )
        self.assertEqual(res_unreg.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res_unreg.data['verification_status'], 'DOCUMENT NOT FOUND')

        # Unreachable RPC returns HTTP 503 SERVICE UNAVAILABLE
        self._approve_and_authorize_company()
        self.client.force_authenticate(user=self.hr_user)
        issued = self.client.post(
            reverse('hr-document-list-create'),
            {
                'document_type': 'offer_letter',
                'recipient_name': 'Rohit Sharma',
                'recipient_email': 'rohit@polychain.io',
                'designation': 'Engineer',
            },
            format='json',
        )
        vid = issued.data['verification_id']

        self.client.force_authenticate(user=None)
        with override_settings(BLOCKCHAIN_RPC_URL='http://127.0.0.1:59999'):
            unavail = self.client.get(reverse('public-verify-id', kwargs={'verification_id': vid}))
            self.assertEqual(unavail.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
            self.assertEqual(unavail.data['verification_status'], 'SERVICE UNAVAILABLE')
            self.assertFalse(unavail.data['is_authentic'])

