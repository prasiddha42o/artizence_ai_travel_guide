from django.db import transaction

from billing.quota import check_chat_quota
from core import ai_client

from .models import ChatMessage

HISTORY_LIMIT = 10
PLACE_FIELDS = [
    "name",
    "address",
    "history",
    "architecture",
    "significance",
    "visitor_info",
    "facts",
    "opening_hours",
    "website",
]


def place_record(place):
    return {field: getattr(place, field) for field in PLACE_FIELDS}


def recent_history(session):
    messages = session.messages.order_by("-created_at", "-id")[:HISTORY_LIMIT]
    return [{"role": m.role, "content": m.content} for m in reversed(messages)]


def send_message(session, content):
    """Ask ai_service about the session's place, then store the question and answer together."""
    check_chat_quota(session.user)

    result = ai_client.chat(place_record(session.place), recent_history(session), content)

    with transaction.atomic():
        user_message = ChatMessage.objects.create(session=session, role=ChatMessage.Role.USER, content=content)
        assistant_message = ChatMessage.objects.create(
            session=session, role=ChatMessage.Role.ASSISTANT, content=result["answer"]
        )
    return user_message, assistant_message
