from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response

from .models import ChatSession
from .serializers import ChatMessageSerializer, ChatSessionSerializer, SendMessageSerializer
from .services import send_message


class ChatSessionListCreateView(generics.ListCreateAPIView):
    serializer_class = ChatSessionSerializer

    def get_queryset(self):
        return ChatSession.objects.filter(user=self.request.user).select_related("place")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ChatMessageListCreateView(generics.ListAPIView):
    serializer_class = ChatMessageSerializer

    def get_session(self):
        return get_object_or_404(
            ChatSession.objects.select_related("place", "user"), pk=self.kwargs["pk"], user=self.request.user
        )

    def get_queryset(self):
        return self.get_session().messages.all()

    def post(self, request, pk):
        session = self.get_session()
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_message, assistant_message = send_message(session, serializer.validated_data["content"])
        return Response(
            {
                "user_message": ChatMessageSerializer(user_message).data,
                "assistant_message": ChatMessageSerializer(assistant_message).data,
            },
            status=status.HTTP_201_CREATED,
        )
