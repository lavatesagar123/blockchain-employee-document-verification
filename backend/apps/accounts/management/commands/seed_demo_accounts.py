"""Management command to seed HR and Employee accounts cleanly without hardcoding credentials in code.

Credentials can be supplied via command-line arguments or environment variables.
If omitted, secure random passwords will be generated automatically at runtime.
"""

import os
import secrets
import string
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.employees.models import Company, EmployeeProfile
from apps.hr.models import HRProfile

User = get_user_model()


def generate_secure_password(length: int = 14) -> str:
    """Generate a random secure password with letters, digits, and safe punctuation."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in pwd)
            and any(c.isupper() for c in pwd)
            and any(c.isdigit() for c in pwd)
            and any(c in "!@#$%^&*" for c in pwd)
        ):
            return pwd


class Command(BaseCommand):
    help = "Seed or update an HR Administrator and an Employee account without hardcoded credentials."

    def add_arguments(self, parser):
        parser.add_argument("--hr-email", type=str, default=None, help="HR account email")
        parser.add_argument("--hr-username", type=str, default=None, help="HR account username")
        parser.add_argument("--hr-password", type=str, default=None, help="HR account password")
        parser.add_argument("--hr-name", type=str, default="Priya Sharma", help="HR manager full name")

        parser.add_argument("--emp-email", type=str, default=None, help="Employee account email")
        parser.add_argument("--emp-username", type=str, default=None, help="Employee account username")
        parser.add_argument("--emp-password", type=str, default=None, help="Employee account password")
        parser.add_argument("--emp-name", type=str, default="Rahul Verma", help="Employee full name")
        parser.add_argument("--emp-id", type=str, default="EMP-2026-001", help="Employee unique ID")

        parser.add_argument("--company-name", type=str, default="Acme Technologies Pvt Ltd")
        parser.add_argument("--company-reg", type=str, default="CIN-U72200MH2024PTC123456")

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Company
        company_name = (options.get("company_name") or os.environ.get("SEED_COMPANY_NAME") or "Acme Technologies Pvt Ltd").strip()
        company_reg = (options.get("company_reg") or os.environ.get("SEED_COMPANY_REG") or "CIN-U72200MH2024PTC123456").strip()

        company, created_company = Company.objects.get_or_create(
            registration_number=company_reg,
            defaults={
                "name": company_name,
                "email": "contact@acmetech.local",
                "phone": "+91 22 12345678",
                "website": "https://acmetech.local",
                "industry": "Information Technology",
                "city": "Mumbai",
                "state": "Maharashtra",
                "country": "India",
                "status": Company.STATUS_APPROVED,
                "blockchain_authorized": True,
            },
        )
        if not created_company and company.status != Company.STATUS_APPROVED:
            company.status = Company.STATUS_APPROVED
            company.blockchain_authorized = True
            company.save()

        # 2. HR Credentials
        hr_email = (
            options.get("hr_email")
            or os.environ.get("HR_EMAIL")
            or "hr@acmetech.local"
        ).strip().lower()
        hr_username = (
            options.get("hr_username")
            or os.environ.get("HR_USERNAME")
            or hr_email.split("@")[0]
        ).strip()
        hr_password = (
            options.get("hr_password")
            or os.environ.get("HR_PASSWORD")
            or generate_secure_password()
        )
        hr_name = (options.get("hr_name") or "Priya Sharma").strip()

        hr_user = User.objects.filter(email__iexact=hr_email).first() or User.objects.filter(username__iexact=hr_username).first()
        if hr_user:
            hr_user.email = hr_email
            hr_user.username = hr_username
            hr_user.name = hr_name
            hr_user.role = User.ROLE_HR
            hr_user.status = User.STATUS_ACTIVE
            hr_user.is_active = True
            hr_user.set_password(hr_password)
            hr_user.save()
        else:
            hr_user = User.objects.create_user(
                email=hr_email,
                username=hr_username,
                name=hr_name,
                role=User.ROLE_HR,
                status=User.STATUS_ACTIVE,
                password=hr_password,
            )

        HRProfile.objects.update_or_create(
            user=hr_user,
            defaults={
                "company": company,
                "designation": "Head of Human Resources",
                "phone": "+91 98765 43210",
                "is_primary": True,
            },
        )

        # 3. Employee Credentials
        emp_email = (
            options.get("emp_email")
            or os.environ.get("EMP_EMAIL")
            or "emp@acmetech.local"
        ).strip().lower()
        emp_username = (
            options.get("emp_username")
            or os.environ.get("EMP_USERNAME")
            or emp_email.split("@")[0]
        ).strip()
        emp_password = (
            options.get("emp_password")
            or os.environ.get("EMP_PASSWORD")
            or generate_secure_password()
        )
        emp_name = (options.get("emp_name") or "Rahul Verma").strip()
        emp_id = (options.get("emp_id") or os.environ.get("EMP_ID") or "EMP-2026-001").strip()

        emp_user = User.objects.filter(email__iexact=emp_email).first() or User.objects.filter(username__iexact=emp_username).first()
        if emp_user:
            emp_user.email = emp_email
            emp_user.username = emp_username
            emp_user.name = emp_name
            emp_user.role = User.ROLE_EMPLOYEE
            emp_user.status = User.STATUS_ACTIVE
            emp_user.is_active = True
            emp_user.set_password(emp_password)
            emp_user.save()
        else:
            emp_user = User.objects.create_user(
                email=emp_email,
                username=emp_username,
                name=emp_name,
                role=User.ROLE_EMPLOYEE,
                status=User.STATUS_ACTIVE,
                password=emp_password,
            )

        EmployeeProfile.objects.update_or_create(
            user=emp_user,
            defaults={
                "company": company,
                "company_name": company.name,
                "employee_id": emp_id,
                "phone": "+91 91234 56789",
                "designation": "Senior Software Engineer",
                "department": "Engineering",
                "employment_type": EmployeeProfile.EMPLOYMENT_FULL_TIME,
                "joining_date": "2024-01-15",
                "location": "Mumbai, India",
            },
        )

        self.stdout.write(self.style.SUCCESS("Demo accounts provisioned successfully."))
        self.stdout.write(f"COMPANY: {company.name} ({company.registration_number})")
        self.stdout.write(f"HR_EMAIL: {hr_email}")
        self.stdout.write(f"HR_USERNAME: {hr_username}")
        self.stdout.write(f"HR_PASSWORD: {hr_password}")
        self.stdout.write(f"EMP_EMAIL: {emp_email}")
        self.stdout.write(f"EMP_USERNAME: {emp_username}")
        self.stdout.write(f"EMP_ID: {emp_id}")
        self.stdout.write(f"EMP_PASSWORD: {emp_password}")

