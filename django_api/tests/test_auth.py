import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.cache import cache
from django.utils import timezone

from accounts.models import EmailOTP, User

pytestmark = pytest.mark.django_db

REQUEST_URL = "/api/v1/auth/otp/request"
VERIFY_URL = "/api/v1/auth/otp/verify"


def request_code(api, email="new@example.com", purpose="signup"):
    return api.post(REQUEST_URL, {"email": email, "purpose": purpose}, format="json")


def sent_code():
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)


def wrong_code(code):
    return "000000" if code != "000000" else "111111"


def verify(api, code, email="new@example.com", purpose="signup"):
    return api.post(VERIFY_URL, {"email": email, "purpose": purpose, "code": code}, format="json")


def test_request_sends_code_and_stores_only_hash(api):
    response = request_code(api)

    assert response.status_code == 202
    otp = EmailOTP.objects.get()
    assert otp.code_hash != sent_code()
    assert len(otp.code_hash) == 64


def test_signup_verify_creates_verified_user_with_profile_and_tokens(api):
    request_code(api, email="New@Example.com")

    response = verify(api, sent_code())

    assert response.status_code == 200
    assert {"access", "refresh"} <= response.json().keys()
    user = User.objects.get(email="new@example.com")
    assert user.is_verified
    assert user.profile is not None


def test_code_is_single_use(api):
    request_code(api)
    code = sent_code()

    assert verify(api, code).status_code == 200
    response = verify(api, code)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "otp_invalid"


def test_expired_code_is_rejected(api):
    request_code(api)
    EmailOTP.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

    response = verify(api, sent_code())

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "otp_invalid"


def test_wrong_code_counts_attempts_and_locks_after_five(api):
    request_code(api)
    code = sent_code()

    for _ in range(5):
        assert verify(api, wrong_code(code)).status_code == 400
    assert EmailOTP.objects.get().attempts == 5

    response = verify(api, code)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "otp_locked"


def test_second_request_within_a_minute_is_rate_limited(api):
    assert request_code(api).status_code == 202

    response = request_code(api)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"


def test_hourly_limit_of_five_requests(api):
    for _ in range(5):
        assert request_code(api).status_code == 202
        cache.delete("otp:cooldown:new@example.com")

    response = request_code(api)

    assert response.status_code == 429
    assert EmailOTP.objects.count() == 5


def test_login_requires_existing_account(api):
    response = request_code(api, email="nobody@example.com", purpose="login")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "account_not_found"


def test_signup_rejects_existing_account(api, user):
    response = request_code(api, email=user.email, purpose="signup")

    assert response.json()["error"]["code"] == "account_exists"


def test_login_flow_returns_tokens(api, user):
    request_code(api, email=user.email, purpose="login")

    response = verify(api, sent_code(), email=user.email, purpose="login")

    assert response.status_code == 200
    assert User.objects.count() == 1


def test_token_refresh(api):
    request_code(api)
    refresh = verify(api, sent_code()).json()["refresh"]

    response = api.post("/api/v1/auth/token/refresh", {"refresh": refresh}, format="json")

    assert response.status_code == 200
    assert "access" in response.json()


def test_me_requires_auth(api):
    response = api.get("/api/v1/me")

    assert response.status_code == 401
    assert "error" in response.json()


def test_me_patch_updates_profile_but_not_email(auth_api, user):
    response = auth_api.patch(
        "/api/v1/me", {"full_name": "Asha", "units": "imperial", "email": "x@example.com"}, format="json"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Asha"
    assert body["units"] == "imperial"
    assert body["email"] == user.email


def test_code_is_not_returned_in_response_by_default(api):
    response = request_code(api)

    assert "debug_code" not in response.json()


def test_code_returned_in_response_for_local_console_email(api, settings):
    settings.OTP_CODE_IN_RESPONSE = True

    response = request_code(api)

    assert response.json()["debug_code"] == sent_code()
