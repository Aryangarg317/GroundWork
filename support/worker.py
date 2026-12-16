import os
import threading
import time
import uuid

from django.db import close_old_connections

from . import events
from .models import DraftJob, Message, SupportUser, Ticket
from .views import generate_draft, now

_worker_started = False
_start_lock = threading.Lock()
_job_lock = threading.Lock()


def process_one():
    if not _job_lock.acquire(blocking=False):
        return
    try:
        close_old_connections()
        job = DraftJob.objects.filter(status='queued').order_by('created_at').first()
        if not job:
            return
        job.status = 'running'
        job.attempts += 1
        job.save(update_fields=['status', 'attempts'])
        try:
            text, sources = generate_draft(job.ticket_id)
            agent = SupportUser.objects.filter(role__in=['agent', 'admin']).order_by('role').first()
            if not agent:
                raise ValueError('Create an agent account before generating drafts.')
            Message.objects.filter(ticket_id=job.ticket_id, kind='draft').delete()
            Message.objects.create(id=str(uuid.uuid4()), ticket_id=job.ticket_id, author=agent, body=text,
                                   kind='draft', approved=False, sources=__import__('json').dumps(sources), created_at=now())
            Ticket.objects.filter(pk=job.ticket_id).update(updated_at=now())
            job.status = 'done'
            job.error = None
            job.save(update_fields=['status', 'error'])
            ticket = Ticket.objects.only('customer_id').get(pk=job.ticket_id)
            events.publish('ticket.updated', {'ticketId': job.ticket_id, 'message': 'Draft is ready for review.'},
                           customer_id=ticket.customer_id, agent_only=True)
        except Exception as exc:
            job.status = 'failed'
            job.error = str(exc)[:500]
            job.save(update_fields=['status', 'error'])
            ticket = Ticket.objects.only('customer_id').get(pk=job.ticket_id)
            events.publish('ticket.updated', {'ticketId': job.ticket_id, 'error': job.error},
                           customer_id=ticket.customer_id, agent_only=True)
    finally:
        close_old_connections()
        _job_lock.release()


def start_worker():
    global _worker_started
    is_gunicorn = os.path.basename(os.sys.argv[0]).startswith('gunicorn')
    if is_gunicorn and os.environ.get('ENABLE_DRAFT_WORKER') != 'true':
        return
    # Django's autoreloader starts one application process with RUN_MAIN=true.
    # In non-reloading runserver mode, start the worker directly.
    if 'runserver' not in os.sys.argv and not is_gunicorn:
        return
    if os.environ.get('RUN_MAIN') != 'true' and '--noreload' not in os.sys.argv:
        return
    with _start_lock:
        if _worker_started:
            return
        _worker_started = True

    def loop():
        from .models import DraftJob
        close_old_connections()
        DraftJob.objects.filter(status='running').update(status='queued')
        while True:
            try:
                process_one()
            except Exception as exc:
                print(f'Background draft worker: {exc}')
            time.sleep(0.7)

    threading.Thread(target=loop, name='groundwork-draft-worker', daemon=True).start()
