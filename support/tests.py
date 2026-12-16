import json
import uuid
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .models import Message, SupportUser, Ticket
from .views import create_session, password_matches


class SupportApiTests(TestCase):
    def setUp(self):
        self.customer = self.make_user('customer', 'customer@example.test')
        self.other_customer = self.make_user('customer', 'other@example.test')
        self.agent = self.make_user('agent', 'agent@example.test')
        self.ticket = self.make_ticket(self.customer, 'Refund not received', 'high', 'The refund is delayed.')
        self.other_ticket = self.make_ticket(self.other_customer, 'Password reset', 'normal', 'I cannot sign in.')

    @staticmethod
    def make_user(role, email):
        return SupportUser.objects.create(
            id=str(uuid.uuid4()), name=email.split('@')[0].title(), email=email,
            password_hash='unused', role=role, created_at=timezone.now(),
        )

    @staticmethod
    def make_ticket(customer, subject, priority, first_message):
        created = timezone.now()
        ticket = Ticket.objects.create(
            id=str(uuid.uuid4()), customer=customer, subject=subject, status='open',
            priority=priority, created_at=created, updated_at=created,
        )
        Message.objects.create(
            id=str(uuid.uuid4()), ticket=ticket, author=customer, body=first_message,
            kind='customer', approved=True, created_at=created,
        )
        return ticket

    def sign_in_as(self, user):
        self.client.cookies['session'] = create_session(user)

    def test_customer_only_sees_their_own_tickets(self):
        self.sign_in_as(self.customer)

        response = self.client.get('/api/tickets')

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['id'] for row in response.json()['tickets']], [self.ticket.id])
        hidden = self.client.get(f'/api/tickets/{self.other_ticket.id}')
        self.assertEqual(hidden.status_code, 404)

    def test_agent_can_search_and_filter_by_priority(self):
        self.sign_in_as(self.agent)

        response = self.client.get('/api/tickets', {'q': 'refund', 'priority': 'high'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['id'] for row in response.json()['tickets']], [self.ticket.id])

    def test_agent_can_approve_and_send_an_edited_draft(self):
        draft = Message.objects.create(
            id=str(uuid.uuid4()), ticket=self.ticket, author=self.agent,
            body='Original suggested answer.', kind='draft', approved=False,
            sources=json.dumps([{'label': 'S1', 'name': 'Refund guide', 'excerpt': 'Allow five days.'}]),
            created_at=timezone.now(),
        )
        self.sign_in_as(self.agent)

        response = self.client.post(
            f'/api/tickets/{self.ticket.id}/replies',
            data=json.dumps({'message': 'Edited and approved response.', 'draftId': draft.id}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 201)
        draft.refresh_from_db()
        self.assertTrue(draft.approved)
        sent = Message.objects.get(ticket=self.ticket, kind='agent')
        self.assertEqual(sent.body, 'Edited and approved response.')
        self.assertIn('Edited and approved response.', [item['body'] for item in response.json()['ticket']['messages']])

    def test_customers_cannot_send_agent_drafts(self):
        draft = Message.objects.create(
            id=str(uuid.uuid4()), ticket=self.ticket, author=self.agent,
            body='Private suggestion.', kind='draft', approved=False, created_at=timezone.now(),
        )
        self.sign_in_as(self.customer)

        response = self.client.post(
            f'/api/tickets/{self.ticket.id}/replies',
            data=json.dumps({'message': 'Try to send it', 'draftId': draft.id}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 403)
        draft.refresh_from_db()
        self.assertFalse(draft.approved)

    def test_password_hash_verification_rejects_wrong_password(self):
        import hashlib

        salt = 'legacy-salt'
        digest = hashlib.scrypt(b'correct horse', salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex()

        self.assertTrue(password_matches(f'{salt}:{digest}', 'correct horse'))
        self.assertFalse(password_matches(f'{salt}:{digest}', 'incorrect'))

    def test_demo_seed_is_repeatable_and_creates_a_valid_demo_login(self):
        output = StringIO()

        call_command('seed_demo', stdout=output)
        ticket_count = Ticket.objects.count()
        call_command('seed_demo', stdout=output)

        demo_agent = SupportUser.objects.get(email='agent@groundwork.local')
        self.assertTrue(password_matches(demo_agent.password_hash, 'SupportDemo!23'))
        self.assertEqual(Ticket.objects.count(), ticket_count)
