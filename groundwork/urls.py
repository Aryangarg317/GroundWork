from django.urls import include, path
from support.views import home

urlpatterns = [
    path('', home),
    path('api/', include('support.urls')),
]
