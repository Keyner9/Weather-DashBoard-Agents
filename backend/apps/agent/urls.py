from django.urls import path

from . import views

urlpatterns = [
    path("agent/chat/", views.chat, name="agent-chat"),
    path("agent/conversations/<uuid:conversation_id>/", views.conversation_detail, name="agent-conversation"),
]
