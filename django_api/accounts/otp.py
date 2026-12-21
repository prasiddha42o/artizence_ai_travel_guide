import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status

from core.exceptions import ApiError

from .models import EmailOTP, User

logger = logging.getLogger(__name__)

OTP_LENGTH = 6
OTP_TTL = timedelta(minutes=5)
OTP_MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60
OTP_HOURLY_LIMIT = 5


def hash_code(email, code):
    message = f"{email}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def generate_code():
    return f"{secrets.randbelow(10**OTP_LENGTH):0{OTP_LENGTH}d}"


def check_rate_limit(email):
    """Allow one OTP per 60 seconds and five per hour for each email."""
    if not cache.add(f"otp:cooldown:{email}", 1, timeout=OTP_COOLDOWN_SECONDS):
        raise ApiError(
            "rate_limited",
            f"Please wait {OTP_COOLDOWN_SECONDS} seconds before requesting another code.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    hourly_key = f"otp:hourly:{email}"
    cache.add(hourly_key, 0, timeout=3600)
    if cache.incr(hourly_key) > OTP_HOURLY_LIMIT:
        raise ApiError(
            "rate_limited",
            "Too many codes requested. Try again in an hour.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )


def check_purpose(email, purpose):
    user_exists = User.objects.filter(email=email, is_verified=True).exists()
    if purpose == EmailOTP.Purpose.SIGNUP and user_exists:
        raise ApiError("account_exists", "An account with this email already exists. Log in instead.")
    if purpose == EmailOTP.Purpose.LOGIN and not user_exists:
        raise ApiError("account_not_found", "No account found for this email. Sign up instead.")


def request_otp(email, purpose):
    check_purpose(email, purpose)
    check_rate_limit(email)

    code = generate_code()
    EmailOTP.objects.create(
        email=email,
        code_hash=hash_code(email, code),
        purpose=purpose,
        expires_at=timezone.now() + OTP_TTL,
    )
    send_mail(
        subject="Your AI Travel Guide code",
        message=f"Your verification code is {code}. It expires in 5 minutes.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
    )
    logger.info("OTP sent to %s for %s", email, purpose)
    return code


def _invalid_code():
    return ApiError("otp_invalid", "Invalid or expired code.")


def verify_otp(email, purpose, code):
    """Check the latest unused code and return the user, creating it on signup."""
    otp = (
        EmailOTP.objects.filter(email=email, purpose=purpose, used_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if otp is None or otp.expires_at <= timezone.now():
        raise _invalid_code()
    if otp.attempts >= OTP_MAX_ATTEMPTS:
        raise ApiError("otp_locked", "Too many wrong attempts. Request a new code.")

    if not hmac.compare_digest(otp.code_hash, hash_code(email, code)):
        EmailOTP.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        raise _invalid_code()

    with transaction.atomic():
        # Marking the code used in a conditional update makes it single use under concurrent requests.
        claimed = EmailOTP.objects.filter(pk=otp.pk, used_at__isnull=True).update(used_at=timezone.now())
        if not claimed:
            raise _invalid_code()
        return _get_or_create_user(email, purpose)


def _get_or_create_user(email, purpose):
    if purpose == EmailOTP.Purpose.SIGNUP:
        user, _ = User.objects.get_or_create(email=email)
    else:
        user = User.objects.filter(email=email).first()
        if user is None:
            raise ApiError("account_not_found", "No account found for this email. Sign up instead.")

    if not user.is_active:
        raise ApiError("account_disabled", "This account is disabled.", status.HTTP_403_FORBIDDEN)
    if not user.is_verified:
        user.is_verified = True
        user.save(update_fields=["is_verified"])
    return user
