import os
from django.core.management.base import BaseCommand
from accounts.models import StaffProfile, User


class Command(BaseCommand):
    help = 'Seeds initial administrative and examiner users idempotently using environment variables.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset-passwords',
            action='store_true',
            help='Forcibly reset passwords to match current environment variables even if users already exist.',
        )

    def handle(self, *args, **options):
        reset_passwords = options.get('reset_passwords', False)
        self.stdout.write(self.style.NOTICE('Initializing DEVS user security seeder...'))

        admin_username = os.getenv('DEVS_ADMIN_USERNAME', 'admin')
        admin_email = os.getenv('DEVS_ADMIN_EMAIL', 'admin@college.edu')
        admin_password = os.getenv('DEVS_ADMIN_PASSWORD', 'jmc')

        examiner_username = os.getenv('DEVS_EXAMINER_USERNAME', 'examiner')
        examiner_email = os.getenv('DEVS_EXAMINER_EMAIL', 'examiner@college.edu')
        examiner_password = os.getenv('DEVS_EXAMINER_PASSWORD', 'jmc')

        # -------------------------------------------------------------
        # 1. Administrator Account Seeding
        # -------------------------------------------------------------
        admin_user = User.objects.filter(username=admin_username).first()
        if not admin_user:
            admin_user = User.objects.create_user(
                username=admin_username,
                email=admin_email,
                password=admin_password,
                role=User.Role.ADMIN,
                is_superuser=True,
                is_active=True,
            )
            self.stdout.write(self.style.SUCCESS(f"Created Administrator account: '{admin_username}' ({admin_email})"))
        else:
            updated = False
            if admin_user.role != User.Role.ADMIN or not admin_user.is_superuser or not admin_user.is_active:
                admin_user.role = User.Role.ADMIN
                admin_user.is_superuser = True
                admin_user.is_active = True
                updated = True
            if reset_passwords or not admin_user.check_password(admin_password):
                admin_user.set_password(admin_password)
                updated = True
                self.stdout.write(self.style.WARNING(f"Password synchronized for Administrator '{admin_username}'."))
            if updated:
                admin_user.save()
            self.stdout.write(f"Verified existing Administrator account: '{admin_username}'")

        # -------------------------------------------------------------
        # 2. Default Examiner Account Seeding
        # -------------------------------------------------------------
        examiner_user = User.objects.filter(username=examiner_username).first()
        if not examiner_user:
            examiner_user = User.objects.create_user(
                username=examiner_username,
                email=examiner_email,
                password=examiner_password,
                role=User.Role.EXAMINER,
                is_superuser=False,
                is_active=True,
            )
            self.stdout.write(self.style.SUCCESS(f"Created Examiner account: '{examiner_username}' ({examiner_email})"))
        else:
            user_updated = False
            if examiner_user.role != User.Role.EXAMINER or examiner_user.is_superuser or not examiner_user.is_active:
                examiner_user.role = User.Role.EXAMINER
                examiner_user.is_superuser = False
                examiner_user.is_active = True
                user_updated = True
            if reset_passwords or not examiner_user.check_password(examiner_password):
                examiner_user.set_password(examiner_password)
                user_updated = True
                self.stdout.write(self.style.WARNING(f"Password synchronized for Examiner '{examiner_username}'."))
            if user_updated:
                examiner_user.save()
            self.stdout.write(f"Verified existing Examiner account: '{examiner_username}'")

        StaffProfile.objects.get_or_create(
            user=examiner_user,
            defaults={
                'staff_id': 'STF-EXM-001',
                'staff_name': 'Examiner',
                'department': 'Computer Science and Engineering',
                'designation': 'Examiner',
                'phone_number': '',
            },
        )

        self.stdout.write(self.style.SUCCESS('DEVS User Management seeder completed successfully without duplicates.'))
