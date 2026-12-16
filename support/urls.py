from django.urls import path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import views


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    return Response({'ok': True, 'service': 'groundwork-support-desk', 'backend': 'django'})


urlpatterns = [
    path('health', health),
    path('login', views.login),
    path('logout', views.logout),
    path('me', views.me),
    path('tickets', views.tickets),
    path('tickets/<str:ticket_id>', views.ticket_detail),
    path('tickets/<str:ticket_id>/replies', views.ticket_replies),
    path('tickets/<str:ticket_id>/draft', views.queue_draft),
    path('jobs/<str:job_id>', views.job_status),
    path('documents', views.documents),
    path('documents/<str:document_id>', views.delete_document),
    path('events', views.events_stream),
]
