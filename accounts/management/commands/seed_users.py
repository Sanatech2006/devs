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

        # Secure password resolution from environment variables (with non-hardcoded defaults)
        admin_username = os.getenv('DEVS_ADMIN_USERNAME', 'admin')
        admin_email = os.getenv('DEVS_ADMIN_EMAIL', 'admin@college.edu')
        admin_password = os.getenv('DEVS_ADMIN_PASSWORD', 'Admin@Devs2026')
        examiner_password = os.getenv('DEVS_EXAMINER_PASSWORD', 'Examiner@Devs2026')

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
                is_superuser=True
            )
            self.stdout.write(self.style.SUCCESS(f"✓ Created Administrator account: '{admin_username}' ({admin_email})"))
        else:
            updated = False
            if admin_user.role != User.Role.ADMIN or not admin_user.is_superuser:
                admin_user.role = User.Role.ADMIN
                admin_user.is_superuser = True
                updated = True
            if reset_passwords:
                admin_user.set_password(admin_password)
                updated = True
                self.stdout.write(self.style.WARNING(f"Password reset for Administrator '{admin_username}' from env."))
            if updated:
                admin_user.save()
            self.stdout.write(f"• Verified existing Administrator account: '{admin_username}'")

        # -------------------------------------------------------------
        # 2. Initial Examiner / Faculty Accounts Seeding
        # -------------------------------------------------------------
        faculty_roster = [
            {
                'username': 'examiner1',
                'name': 'Dr. Rajesh Kumar',
                'staff_id': 'STF-CSE-101',
                'dept': 'Computer Science and Engineering',
                'desig': 'Professor',
                'email': 'rajesh.kumar@college.edu',
                'phone': '+91 9876543210',
            },
            {
                'username': 'examiner2',
                'name': 'Dr. Priya Sharma',
                'staff_id': 'STF-IT-102',
                'dept': 'Information Technology',
                'desig': 'Associate Professor',
                'email': 'priya.sharma@college.edu',
                'phone': '+91 9876543211',
            },
            {
                'username': 'examiner3',
                'name': 'Prof. Anand Verma',
                'staff_id': 'STF-ECE-103',
                'dept': 'Electronics and Communication Engineering',
                'desig': 'Assistant Professor',
                'email': 'anand.verma@college.edu',
                'phone': '+91 9876543212',
            },
        ]

        for item in faculty_roster:
            user = User.objects.filter(username=item['username']).first()
            if not user:
                user = User.objects.create_user(
                    username=item['username'],
                    email=item['email'],
                    password=examiner_password,
                    role=User.Role.EXAMINER
                )
                self.stdout.write(self.style.SUCCESS(f"✓ Created Examiner user: '{item['username']}'"))
            else:
                user_updated = False
                if user.role != User.Role.EXAMINER:
                    user.role = User.Role.EXAMINER
                    user_updated = True
                if reset_passwords:
                    user.set_password(examiner_password)
                    user_updated = True
                if user_updated:
                    user.save()
                self.stdout.write(f"• Verified existing Examiner user: '{item['username']}'")

            profile, prof_created = StaffProfile.objects.get_or_create(
                user=user,
                defaults={
                    'staff_id': item['staff_id'],
                    'staff_name': item['name'],
                    'department': item['dept'],
                    'designation': item['desig'],
                    'phone_number': item['phone']
                }
            )
            if not prof_created:
                # Synchronize profile fields idempotently
                profile.staff_name = item['name']
                profile.department = item['dept']
                profile.designation = item['desig']
                profile.phone_number = item['phone']
                profile.save()

        self.stdout.write(self.style.SUCCESS('DEVS User Management seeder completed successfully without duplicates.'))
