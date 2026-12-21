from django.urls import path

from .views import ChatMessageListCreateView, ChatSessionListCreateView

urlpatterns = [
    path("chat/sessions", ChatSessionListCreateView.as_view(), name="chat-sessions"),
    path("chat/sessions/<int:pk>/messages", ChatMessageListCreateView.as_view(), name="chat-messages"),
]
