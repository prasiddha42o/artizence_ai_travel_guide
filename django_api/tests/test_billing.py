import hashlib
import hmac
import json

import pytest

from billing.models import Payment, Plan, Subscription

pytestmark = pytest.mark.django_db

WEBHOOK_URL = "/api/v1/payments/webhook"


def signed_post(api, payload, secret="test-webhook-secret"):
    body = json.dumps(payload).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return api.post(WEBHOOK_URL, body, content_type="application/json", HTTP_X_MOCK_SIGNATURE=signature)


def paid_event(provider_ref):
    return {"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {"id": provider_ref}}}


def checkout_pro(auth_api):
    pro = Plan.objects.get(name="pro")
    return auth_api.post("/api/v1/subscriptions/checkout", {"plan_id": pro.id}, format="json")


def test_plans_are_public(api):
    names = [plan["name"] for plan in api.get("/api/v1/plans").json()]

    assert names == ["free", "pro"]


def test_free_plan_by_default(auth_api):
    body = auth_api.get("/api/v1/subscriptions/me").json()

    assert body["plan"]["name"] == "free"
    assert body["subscription"] is None
    assert body["usage"] == {"scans_today": 0, "daily_scan_limit": 5, "chats_today": 0, "chat_limit": 20}


def test_checkout_rejects_free_plan(auth_api):
    free = Plan.objects.get(name="free")

    response = auth_api.post("/api/v1/subscriptions/checkout", {"plan_id": free.id}, format="json")

    assert response.json()["error"]["code"] == "invalid_plan"


def test_checkout_and_webhook_activate_pro(api, auth_api):
    checkout = checkout_pro(auth_api)
    assert checkout.status_code == 201
    provider_ref = checkout.json()["provider_ref"]
    assert checkout.json()["checkout_url"].endswith(provider_ref)

    response = signed_post(api, paid_event(provider_ref))

    assert response.json() == {"status": "activated"}
    me = auth_api.get("/api/v1/subscriptions/me").json()
    assert me["plan"]["name"] == "pro"
    assert me["subscription"]["status"] == "active"
    assert me["subscription"]["current_period_end"] is not None


def test_webhook_is_idempotent_on_provider_ref(api, auth_api):
    provider_ref = checkout_pro(auth_api).json()["provider_ref"]

    first = signed_post(api, paid_event(provider_ref))
    second = signed_post(api, paid_event(provider_ref))

    assert first.json()["status"] == "activated"
    assert second.json()["status"] == "already_processed"
    assert Payment.objects.filter(provider_ref=provider_ref, status="succeeded").count() == 1
    assert Subscription.objects.filter(status="active").count() == 1


def test_webhook_rejects_bad_signature(api, auth_api):
    provider_ref = checkout_pro(auth_api).json()["provider_ref"]

    response = signed_post(api, paid_event(provider_ref), secret="wrong")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_signature"
    assert Subscription.objects.get().status == "pending"


def test_expired_checkout_marks_payment_failed(api, auth_api):
    provider_ref = checkout_pro(auth_api).json()["provider_ref"]

    response = signed_post(api, {**paid_event(provider_ref), "type": "checkout.session.expired"})

    assert response.json()["status"] == "failed"
    assert Payment.objects.get().status == "failed"
    assert Subscription.objects.get().status == "canceled"


def test_cannot_buy_current_plan_again(api, auth_api):
    signed_post(api, paid_event(checkout_pro(auth_api).json()["provider_ref"]))

    response = checkout_pro(auth_api)

    assert response.json()["error"]["code"] == "already_subscribed"
