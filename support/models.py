from django.db import models


class Role(models.TextChoices):
    CUSTOMER = 'customer', 'Customer'
    AGENT = 'agent', 'Agent'
    ADMIN = 'admin', 'Admin'


class TicketStatus(models.TextChoices):
    OPEN = 'open', 'Open'
    IN_PROGRESS = 'in_progress', 'In progress'
    WAITING = 'waiting', 'Waiting'
    RESOLVED = 'resolved', 'Resolved'


class TicketPriority(models.TextChoices):
    LOW = 'low', 'Low'
    NORMAL = 'normal', 'Normal'
    HIGH = 'high', 'High'


class MessageKind(models.TextChoices):
    CUSTOMER = 'customer', 'Customer'
    AGENT = 'agent', 'Agent'
    DRAFT = 'draft', 'Draft'


class SupportUser(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    name = models.CharField(max_length=160)
    email = models.EmailField(unique=True)
    password_hash = models.CharField(max_length=200)
    role = models.CharField(max_length=16, choices=Role.choices)
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'users'
        constraints = [models.CheckConstraint(condition=models.Q(role__in=Role.values), name='user_role_valid')]


class Ticket(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    customer = models.ForeignKey(SupportUser, db_column='customer_id', related_name='tickets', on_delete=models.DO_NOTHING)
    subject = models.CharField(max_length=160)
    status = models.CharField(max_length=24, choices=TicketStatus.choices, default=TicketStatus.OPEN)
    priority = models.CharField(max_length=16, choices=TicketPriority.choices, default=TicketPriority.NORMAL)
    assignee = models.ForeignKey(SupportUser, db_column='assignee_id', related_name='assigned_tickets', null=True, blank=True, on_delete=models.DO_NOTHING)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = 'tickets'
        indexes = [
            models.Index(fields=['status', 'updated_at'], name='ticket_status_updated_idx'),
            models.Index(fields=['priority', 'updated_at'], name='ticket_priority_updated_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(status__in=TicketStatus.values), name='ticket_status_valid'),
            models.CheckConstraint(condition=models.Q(priority__in=TicketPriority.values), name='ticket_priority_valid'),
        ]


class Message(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    ticket = models.ForeignKey(Ticket, db_column='ticket_id', related_name='messages', on_delete=models.DO_NOTHING)
    author = models.ForeignKey(SupportUser, db_column='author_id', related_name='messages', on_delete=models.DO_NOTHING)
    body = models.TextField()
    kind = models.CharField(max_length=16, choices=MessageKind.choices)
    approved = models.BooleanField(default=False)
    sources = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'messages'
        indexes = [models.Index(fields=['ticket', 'kind', 'approved'], name='message_review_idx')]
        constraints = [models.CheckConstraint(condition=models.Q(kind__in=MessageKind.values), name='message_kind_valid')]


class HelpDocument(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    name = models.CharField(max_length=200)
    uploaded_by = models.ForeignKey(SupportUser, db_column='uploaded_by', related_name='documents', on_delete=models.DO_NOTHING)
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'documents'


class DocumentChunk(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    document = models.ForeignKey(HelpDocument, db_column='document_id', related_name='chunks', on_delete=models.DO_NOTHING)
    text = models.TextField()
    position = models.IntegerField()

    class Meta:
        db_table = 'chunks'
        indexes = [models.Index(fields=['document', 'position'], name='chunk_document_position_idx')]


class DraftJob(models.Model):
    id = models.CharField(primary_key=True, max_length=36)
    ticket = models.ForeignKey(Ticket, db_column='ticket_id', related_name='jobs', on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=16)
    attempts = models.IntegerField(default=0)
    error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'jobs'
        indexes = [models.Index(fields=['status', 'created_at'], name='job_status_created_idx')]
