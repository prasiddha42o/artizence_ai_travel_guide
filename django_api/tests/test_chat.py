import httpx
import pytest

from billing.models import Plan
from chat.models import ChatMessage, ChatSession
from places.models import Place

pytestmark = pytest.mark.django_db


@pytest.fixture
def place():
    return Place.objects.create(
        google_place_id="gp_swayambhu", name="Swayambhunath", history="Old stupa.", facts=["a", "b", "c", "d"]
    )


@pytest.fixture
def session_id(auth_api, place):
    return auth_api.post("/api/v1/chat/sessions", {"place_id": place.id}, format="json").json()["id"]


def messages_url(session_id):
    return f"/api/v1/chat/sessions/{session_id}/messages"


def test_create_and_list_sessions(auth_api, place, session_id):
    sessions = auth_api.get("/api/v1/chat/sessions").json()

    assert sessions["count"] == 1
    assert sessions["results"][0]["title"] == "About Swayambhunath"
    assert sessions["results"][0]["place"]["id"] == place.id


def test_create_session_with_unknown_place(auth_api):
    response = auth_api.post("/api/v1/chat/sessions", {"place_id": 9999}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "place_id: Place not found."


def test_send_message_stores_question_and_answer(auth_api, fake_ai, session_id):
    fake_ai.set("/ai/chat", {"answer": "Early morning is best."})

    response = auth_api.post(messages_url(session_id), {"content": "When should I visit?"}, format="json")

    assert response.status_code == 201
    assert response.json()["assistant_message"]["content"] == "Early morning is best."
    sent = fake_ai.calls[0]["json"]
    assert sent["question"] == "When should I visit?"
    assert sent["place"]["name"] == "Swayambhunath"
    assert sent["history"] == []

    listed = auth_api.get(messages_url(session_id)).json()
    assert [m["role"] for m in listed["results"]] == ["user", "assistant"]


def test_only_last_ten_messages_are_sent(auth_api, fake_ai, session_id):
    fake_ai.set("/ai/chat", {"answer": "ok"})
    session = ChatSession.objects.get(pk=session_id)
    for i in range(12):
        ChatMessage.objects.create(session=session, role="user" if i % 2 == 0 else "assistant", content=f"m{i}")

    auth_api.post(messages_url(session_id), {"content": "next"}, format="json")

    history = fake_ai.calls[0]["json"]["history"]
    assert [m["content"] for m in history] == [f"m{i}" for i in range(2, 12)]


def test_other_user_cannot_read_or_post(other_api, fake_ai, session_id):
    fake_ai.set("/ai/chat", {"answer": "ok"})

    assert other_api.get(messages_url(session_id)).status_code == 404
    assert other_api.post(messages_url(session_id), {"content": "hi"}, format="json").status_code == 404
    assert other_api.get("/api/v1/chat/sessions").json()["count"] == 0
    assert fake_ai.calls == []


def test_daily_chat_limit(auth_api, fake_ai, session_id):
    fake_ai.set("/ai/chat", {"answer": "ok"})
    Plan.objects.filter(name="free").update(chat_limit=2)

    assert auth_api.post(messages_url(session_id), {"content": "one"}, format="json").status_code == 201
    assert auth_api.post(messages_url(session_id), {"content": "two"}, format="json").status_code == 201
    response = auth_api.post(messages_url(session_id), {"content": "three"}, format="json")

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "quota_exceeded"


def test_ai_down_returns_503_and_stores_nothing(auth_api, fake_ai, session_id):
    fake_ai.set("/ai/chat", error=httpx.ReadTimeout("timed out"))

    response = auth_api.post(messages_url(session_id), {"content": "hi"}, format="json")

    assert response.status_code == 503
    assert ChatMessage.objects.count() == 0
