from django.urls import path

from ecosystem.urls import urlpatterns as base
from .live import events

urlpatterns = [path("chat/events/", events), *base]
