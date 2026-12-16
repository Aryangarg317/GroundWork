import hashlib
import uuid

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from support.models import DocumentChunk, HelpDocument, Message, SupportUser, Ticket


PASSWORD = 'SupportDemo!23'
DEMO_NAMESPACE = uuid.UUID('b3fb978a-36d7-4370-b504-e185a48a2b4e')


def stable_id(label):
    return str(uuid.uuid5(DEMO_NAMESPACE, label))


def password_hash(password):
    salt = uuid.uuid4().hex
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex()
    return f'{salt}:{digest}'


class Command(BaseCommand):
    help = 'Create repeatable sample users, tickets, and help content for a demo.'

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        users = {}
        for role, name in (('admin', 'Demo Admin'), ('agent', 'Demo Agent'), ('customer', 'Demo Customer')):
            email = f'{role}@groundwork.local'
            user, created = SupportUser.objects.get_or_create(
                email=email,
                defaults={
                    'id': stable_id(f'user:{email}'),
                    'name': name,
                    'password_hash': password_hash(PASSWORD),
                    'role': role,
                    'created_at': now,
                },
            )
            users[role] = user
            if created:
                self.stdout.write(f'Created demo {role}: {email}')

        guide_text = (
            'Refunds usually appear on the original payment method within five to ten business days '
            'after approval. Banks may take longer to post the credit. If a refund is still missing '
            'after ten business days, ask the customer for the order number and approval date so an '
            'agent can investigate. Never promise that a refund has been issued unless the payment '
            'system confirms it.'
        )
        document, _ = HelpDocument.objects.get_or_create(
            id=stable_id('document:refund-guide'),
            defaults={'name': 'Refunds and payment timing.md', 'uploaded_by': users['admin'], 'created_at': now},
        )
        DocumentChunk.objects.get_or_create(
            id=stable_id('chunk:refund-guide:0'),
            defaults={'document': document, 'text': guide_text, 'position': 0},
        )

        samples = [
            ('refund-delay', 'Refund for my recent order is missing', 'waiting', 'high',
             'My refund was approved last week, but I still do not see it on my card.'),
            ('account-access', 'I cannot reset my account password', 'in_progress', 'normal',
             'The password reset email has not arrived. I checked my spam folder too.'),
            ('delivery-update', 'Where can I find delivery updates?', 'resolved', 'low',
             'I need help finding the tracking link for my order.'),
        ]
        for key, subject, status, priority, body in samples:
            ticket, _ = Ticket.objects.get_or_create(
                id=stable_id(f'ticket:{key}'),
                defaults={
                    'customer': users['customer'],
                    'subject': subject,
                    'status': status,
                    'priority': priority,
                    'assignee': users['agent'],
                    'created_at': now,
                    'updated_at': now,
                },
            )
            Message.objects.get_or_create(
                id=stable_id(f'message:{key}:customer'),
                defaults={
                    'ticket': ticket,
                    'author': users['customer'],
                    'body': body,
                    'kind': 'customer',
                    'approved': True,
                    'created_at': now,
                },
            )

        self.stdout.write(self.style.SUCCESS('Demo content is ready. Existing demo accounts and records were left intact.'))
