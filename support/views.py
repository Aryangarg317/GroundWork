import base64
import hashlib
import hmac
import json
import os
import queue
import re
import time
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from urllib.request import Request, urlopen
from django.db.models import Q

from django.conf import settings
from django.http import FileResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import events
from .models import DocumentChunk, DraftJob, HelpDocument, Message, SupportUser, Ticket


def now():
    return datetime.now(timezone.utc)


def token(value):
    return base64.urlsafe_b64encode(value).decode().rstrip('=')


def session_sign(payload):
    return token(hmac.new(settings.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).digest())


def create_session(user):
    payload = token(json.dumps({'sub': user.id, 'exp': int(time.time()) + 7 * 86400}, separators=(',', ':')).encode())
    return payload + '.' + session_sign(payload)


def current_user(request):
    try:
        payload, signature = request.COOKIES[settings.SESSION_COOKIE_NAME].split('.', 1)
        if not hmac.compare_digest(signature, session_sign(payload)):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if data['exp'] < time.time():
            return None
        return SupportUser.objects.filter(pk=data['sub']).first()
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None


def require_user(roles=None):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            user = current_user(request._request)
            if not user:
                return Response({'error': 'Please sign in.'}, status=401)
            if roles and user.role not in roles:
                return Response({'error': 'You do not have access to this action.'}, status=403)
            request.support_user = user
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


def user_json(user):
    return {'id': user.id, 'name': user.name, 'email': user.email, 'role': user.role}


def time_json(value):
    return value.isoformat().replace('+00:00', 'Z') if value else None


def message_json(message):
    try:
        sources = json.loads(message.sources or '[]')
    except (TypeError, json.JSONDecodeError):
        sources = []
    return {'id': message.id, 'author_id': message.author_id, 'body': message.body, 'kind': message.kind,
            'approved': message.approved, 'sources': sources, 'created_at': time_json(message.created_at),
            'author_name': message.author.name, 'author_role': message.author.role}


def ticket_json(ticket, include_drafts=True):
    messages = list(ticket.messages.select_related('author').order_by('created_at'))
    if not include_drafts:
        messages = [message for message in messages if message.kind != 'draft']
    return {'id': ticket.id, 'customer_id': ticket.customer_id, 'subject': ticket.subject, 'status': ticket.status,
            'priority': ticket.priority, 'assignee_id': ticket.assignee_id, 'customer_name': ticket.customer.name,
            'customer_email': ticket.customer.email, 'assignee_name': ticket.assignee.name if ticket.assignee_id else None,
            'created_at': time_json(ticket.created_at), 'updated_at': time_json(ticket.updated_at),
            'messages': [message_json(message) for message in messages]}


def ticket_queryset():
    return Ticket.objects.select_related('customer', 'assignee')


def get_visible_ticket(user, ticket_id):
    ticket = ticket_queryset().filter(pk=ticket_id).first()
    if ticket and user.role == 'customer' and ticket.customer_id != user.id:
        return None
    return ticket


def password_matches(stored, password):
    try:
        salt, expected = stored.split(':', 1)
        actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


@api_view(['POST'])
def login(request):
    email = str(request.data.get('email', '')).strip().lower()
    password = str(request.data.get('password', ''))
    user = SupportUser.objects.filter(email__iexact=email).first()
    if not user or not password_matches(user.password_hash, password):
        return Response({'error': 'Email or password is incorrect.'}, status=401)
    response = Response({'user': user_json(user)})
    response.set_cookie(settings.SESSION_COOKIE_NAME, create_session(user), max_age=7 * 86400,
                        httponly=True, samesite='Lax', secure=not settings.DEBUG, path='/')
    return response


@api_view(['POST'])
def logout(request):
    response = Response({'ok': True})
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path='/', samesite='Lax')
    return response


@api_view(['GET'])
def me(request):
    user = current_user(request._request)
    return Response({'user': user_json(user)}) if user else Response({'error': 'Please sign in.'}, status=401)


@api_view(['GET', 'POST'])
@require_user()
def tickets(request):
    user = request.support_user
    is_team = user.role in ('agent', 'admin')
    if request.method == 'GET':
        queryset = ticket_queryset().all() if is_team else ticket_queryset().filter(customer_id=user.id)
        status = request.query_params.get('status')
        if status in ('open', 'in_progress', 'waiting', 'resolved'):
            queryset = queryset.filter(status=status)
        priority = request.query_params.get('priority')
        if priority in ('low', 'normal', 'high'):
            queryset = queryset.filter(priority=priority)
        search = request.query_params.get('q', '').strip()[:100]
        if search:
            queryset = queryset.filter(
                Q(subject__icontains=search)
                | Q(customer__name__icontains=search)
                | Q(customer__email__icontains=search)
                | Q(messages__body__icontains=search)
            ).distinct()
        rows = []
        for item in queryset.order_by('-updated_at'):
            count = item.messages.filter(kind='draft', approved=False).count() if is_team else 0
            rows.append({'id': item.id, 'customer_id': item.customer_id, 'subject': item.subject,
                         'status': item.status, 'priority': item.priority, 'assignee_id': item.assignee_id,
                         'customer_name': item.customer.name, 'assignee_name': item.assignee.name if item.assignee_id else None,
                         'created_at': time_json(item.created_at), 'updated_at': time_json(item.updated_at),
                         'pending_draft': count})
        return Response({'tickets': rows})
    if user.role != 'customer':
        return Response({'error': 'Only customers can create tickets.'}, status=403)
    subject = str(request.data.get('subject', '')).strip()
    text = str(request.data.get('message', '')).strip()
    if not subject or len(subject) > 160 or not text or len(text) > 6000:
        return Response({'error': 'Add a subject (up to 160 characters) and message (up to 6,000 characters).'}, status=400)
    created = now()
    ticket = Ticket.objects.create(id=str(uuid.uuid4()), customer_id=user.id, subject=subject, status='open',
                                   priority='normal', created_at=created, updated_at=created)
    Message.objects.create(id=str(uuid.uuid4()), ticket=ticket, author=user, body=text, kind='customer', approved=True, created_at=created)
    events.publish('ticket.created', {'ticketId': ticket.id}, customer_id=user.id)
    ticket = ticket_queryset().get(pk=ticket.id)
    return Response({'ticket': ticket_json(ticket)}, status=201)


@api_view(['GET', 'PATCH'])
@require_user()
def ticket_detail(request, ticket_id):
    user = request.support_user
    ticket = get_visible_ticket(user, ticket_id)
    if not ticket:
        return Response({'error': 'Ticket not found.'}, status=404)
    if request.method == 'GET':
        return Response({'ticket': ticket_json(ticket, include_drafts=user.role != 'customer')})
    if user.role not in ('agent', 'admin'):
        return Response({'error': 'Agent access required.'}, status=403)
    status = request.data.get('status', ticket.status)
    if status not in ('open', 'in_progress', 'waiting', 'resolved'):
        return Response({'error': 'Invalid ticket status.'}, status=400)
    assignee_id = request.data.get('assigneeId', ticket.assignee_id)
    if assignee_id is not None and not SupportUser.objects.filter(pk=assignee_id, role__in=['agent', 'admin']).exists():
        return Response({'error': 'Assignee must be an agent or admin.'}, status=400)
    ticket.status = status
    ticket.assignee_id = assignee_id
    ticket.updated_at = now()
    ticket.save(update_fields=['status', 'assignee_id', 'updated_at'])
    events.publish('ticket.updated', {'ticketId': ticket.id}, customer_id=ticket.customer_id)
    return Response({'ticket': ticket_json(ticket_queryset().get(pk=ticket.id))})


@api_view(['POST'])
@require_user()
def ticket_replies(request, ticket_id):
    user = request.support_user
    ticket = get_visible_ticket(user, ticket_id)
    if not ticket:
        return Response({'error': 'Ticket not found or access denied.'}, status=404)
    text = str(request.data.get('message', '')).strip()
    if not text or len(text) > 6000:
        return Response({'error': 'Reply must contain 1–6,000 characters.'}, status=400)
    draft_id = request.data.get('draftId')
    if draft_id and user.role == 'customer':
        return Response({'error': 'Customers cannot send agent drafts.'}, status=403)
    if draft_id:
        draft = Message.objects.filter(pk=draft_id, ticket_id=ticket.id, kind='draft', approved=False).first()
        if not draft:
            return Response({'error': 'Draft not found.'}, status=404)
        draft.approved = True
        draft.save(update_fields=['approved'])
    Message.objects.create(id=str(uuid.uuid4()), ticket=ticket, author=user, body=text,
                           kind='customer' if user.role == 'customer' else 'agent', approved=True, created_at=now())
    ticket.status = 'open' if user.role == 'customer' else ('resolved' if request.data.get('resolve') else 'waiting')
    ticket.updated_at = now()
    ticket.save(update_fields=['status', 'updated_at'])
    events.publish('ticket.updated', {'ticketId': ticket.id}, customer_id=ticket.customer_id)
    return Response({'ticket': ticket_json(ticket_queryset().get(pk=ticket.id))}, status=201)


@api_view(['POST'])
@require_user(['agent', 'admin'])
def queue_draft(request, ticket_id):
    ticket = ticket_queryset().filter(pk=ticket_id).first()
    if not ticket:
        return Response({'error': 'Ticket not found.'}, status=404)
    if not retrieve(f"{ticket.subject} " + ' '.join(ticket.messages.filter(kind='customer').values_list('body', flat=True))):
        return Response({'error': 'No relevant help document found. Upload a guide related to this question first.'}, status=422)
    job = DraftJob.objects.create(id=str(uuid.uuid4()), ticket=ticket, status='queued', created_at=now())
    events.publish('ticket.updated', {'ticketId': ticket.id, 'message': 'Draft queued.'}, customer_id=ticket.customer_id, agent_only=True)
    return Response({'jobId': job.id, 'status': 'queued'}, status=202)


@api_view(['GET'])
@require_user(['agent', 'admin'])
def job_status(request, job_id):
    job = DraftJob.objects.filter(pk=job_id).first()
    if not job:
        return Response({'error': 'Job not found.'}, status=404)
    return Response({'job': {'id': job.id, 'status': job.status, 'attempts': job.attempts, 'error': job.error}})


@api_view(['GET', 'POST'])
@require_user(['agent', 'admin'])
def documents(request):
    user = request.support_user
    if request.method == 'GET':
        rows = HelpDocument.objects.select_related('uploaded_by').order_by('-created_at')
        return Response({'documents': [{'id': doc.id, 'name': doc.name, 'created_at': time_json(doc.created_at),
                                        'uploaded_by': doc.uploaded_by.name, 'chunks': doc.chunks.count()} for doc in rows]})
    name = str(request.data.get('name', '')).strip()
    text = str(request.data.get('text', '')).strip()
    if not name or len(name) > 200 or not text or len(text) > 1_000_000:
        return Response({'error': 'Provide a filename and text document up to 1 MB.'}, status=400)
    doc = HelpDocument.objects.create(id=str(uuid.uuid4()), name=name, uploaded_by=user, created_at=now())
    paragraphs = [paragraph.strip() for paragraph in re.split(r'\n\s*\n', text) if paragraph.strip()]
    position = 0
    for paragraph in paragraphs:
        words = paragraph.split()
        start = 0
        while start < len(words):
            chunk = ' '.join(words[start:start + 220])
            DocumentChunk.objects.create(id=str(uuid.uuid4()), document=doc, text=chunk, position=position)
            position += 1
            start += 180
    events.publish('documents.updated', {'documentId': doc.id}, agent_only=True)
    return Response({'document': {'id': doc.id, 'name': doc.name, 'created_at': time_json(doc.created_at)}}, status=201)


@api_view(['DELETE'])
@require_user(['admin'])
def delete_document(request, document_id):
    doc = HelpDocument.objects.filter(pk=document_id).first()
    if not doc:
        return Response({'error': 'Document not found.'}, status=404)
    doc.chunks.all().delete()
    doc.delete()
    events.publish('documents.updated', {'documentId': document_id}, agent_only=True)
    return Response({'ok': True})


def tokenize(text):
    return [word for word in re.findall(r"[a-z0-9']+", text.lower()) if len(word) > 2]


def retrieve(question, limit=5):
    terms = set(tokenize(question))
    if not terms:
        return []
    chunks = list(DocumentChunk.objects.select_related('document').all())
    scored = []
    for chunk in chunks:
        words = tokenize(chunk.text)
        if not words:
            continue
        frequency = {word: words.count(word) for word in terms if word in words}
        score = sum((count / len(words)) * __import__('math').log(1 + len(chunks) / (1 + sum(word in tokenize(other.text) for other in chunks))) for word, count in frequency.items())
        if score > 0:
            scored.append({'id': chunk.id, 'text': chunk.text, 'name': chunk.document.name, 'score': score})
    return sorted(scored, key=lambda item: item['score'], reverse=True)[:limit]


def generate_draft(ticket_id):
    ticket = ticket_queryset().get(pk=ticket_id)
    question = '\n'.join(ticket.messages.filter(kind='customer').values_list('body', flat=True))
    context = retrieve(ticket.subject + '\n' + question)
    if not context:
        raise ValueError('No matching help document was found. Upload relevant guidance before generating a draft.')
    provider = os.environ.get('AI_PROVIDER', 'local').lower()
    sources = [{'label': f'S{index + 1}', 'name': item['name'], 'chunkId': item['id'], 'excerpt': item['text'][:240]}
               for index, item in enumerate(context[:2] if provider == 'local' else context)]
    snippets = '\n\n'.join(f"[S{i + 1}] {item['name']}\n{item['text']}" for i, item in enumerate(context))
    prompt = f'Ticket subject: {ticket.subject}\nCustomer message:\n{question}\n\nHelp excerpts:\n{snippets}'
    system = 'Draft a concise, friendly customer support reply using only the supplied excerpts. If they do not answer the customer, say so and ask a focused question. Never claim an action has been taken. Include citation markers such as [S1]. This draft is for a human agent.'
    if provider == 'local':
        excerpt = '\n\n'.join(f"{source['excerpt']}{'…' if len(source['excerpt']) >= 240 else ''} [S{index + 1}]" for index, source in enumerate(sources))
        text = f'Hi, thanks for reaching out about “{ticket.subject}”.\n\nHere’s the relevant guidance from our help documents:\n\n{excerpt}\n\nIf this doesn’t resolve the issue, reply here and our support team will be happy to help.'
    elif provider in ('ollama', 'openai'):
        if provider == 'ollama':
            url = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/') + '/api/chat'
            payload = {'model': os.environ.get('OLLAMA_MODEL', 'llama3.2'), 'stream': False,
                       'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]}
            key_name = None
        else:
            url = 'https://api.openai.com/v1/chat/completions'
            key_name = os.environ.get('OPENAI_API_KEY')
            if not key_name:
                raise ValueError('Set OPENAI_API_KEY in .env to use the paid OpenAI API provider.')
            payload = {'model': os.environ.get('OPENAI_MODEL', 'gpt-4o-mini'), 'temperature': 0.2,
                       'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}]}
        headers = {'Content-Type': 'application/json'}
        if key_name:
            headers['Authorization'] = f'Bearer {key_name}'
        request = Request(url, data=json.dumps(payload).encode(), headers=headers, method='POST')
        with urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode())
        text = result.get('message', {}).get('content', '').strip() if provider == 'ollama' else result['choices'][0]['message']['content'].strip()
    else:
        raise ValueError('Unknown AI_PROVIDER. Use local, ollama, or openai.')
    return text, sources


def events_stream(request):
    user = current_user(request)
    if not user:
        return JsonResponse({'error': 'Please sign in.'}, status=401)
    channel = queue.Queue(maxsize=100)
    listener = (user, channel)
    with events.lock:
        events.listeners.add(listener)
    def stream():
        try:
            yield 'event: connected\ndata: {}\n\n'
            while True:
                try:
                    item = channel.get(timeout=25)
                    yield f"event: {item['event']}\ndata: {json.dumps(item['data'], ensure_ascii=False)}\n\n"
                except queue.Empty:
                    yield ': ping\n\n'
        finally:
            with events.lock:
                events.listeners.discard(listener)
    response = StreamingHttpResponse(stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


def home(request):
    return FileResponse(open(settings.BASE_DIR / 'public' / 'index.html', 'rb'), content_type='text/html; charset=utf-8')
