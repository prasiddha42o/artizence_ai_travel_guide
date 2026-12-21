"""Checkout and webhook handling.

PAYMENTS_MODE=stripe uses Stripe Checkout in test mode. Each payment activates the plan for one period.
PAYMENTS_MODE=mock returns a fake checkout URL. The webhook then expects the same event shape as Stripe,
signed with HMAC-SHA256 of the raw body using PAYMENTS_WEBHOOK_SECRET in the X-Mock-Signature header.
"""

import hashlib
import hmac
import json
import logging
import uuid
from datetime import timedelta

import stripe
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status

from core.exceptions import ApiError

from .defaults import FREE_PLAN_NAME
from .models import Payment, Plan, Subscription
from .quota import active_subscription

logger = logging.getLogger(__name__)

PERIOD_DAYS = {Plan.Interval.MONTH: 30, Plan.Interval.YEAR: 365}
PAID_EVENT = "checkout.session.completed"
FAILED_EVENTS = {"checkout.session.expired", "checkout.session.async_payment_failed"}


def is_stripe_mode():
    return settings.PAYMENTS_MODE == "stripe"


def create_checkout(user, plan):
    if plan.name == FREE_PLAN_NAME or plan.price <= 0:
        raise ApiError("invalid_plan", "The free plan does not need checkout.")
    current = active_subscription(user)
    if current and current.plan_id == plan.id:
        raise ApiError("already_subscribed", f"You are already on the {plan.name} plan.")

    if is_stripe_mode():
        provider_ref, checkout_url = _create_stripe_session(user, plan)
    else:
        provider_ref = f"mock_cs_{uuid.uuid4().hex}"
        checkout_url = f"https://checkout.mock.local/pay/{provider_ref}"

    with transaction.atomic():
        subscription = Subscription.objects.create(user=user, plan=plan, provider_sub_id=provider_ref)
        Payment.objects.create(
            user=user,
            subscription=subscription,
            amount=plan.price,
            currency=plan.currency,
            provider_ref=provider_ref,
        )
    return {"checkout_url": checkout_url, "provider_ref": provider_ref, "subscription_id": subscription.id}


def _create_stripe_session(user, plan):
    if not settings.STRIPE_SECRET_KEY:
        raise ApiError("payments_not_configured", "STRIPE_SECRET_KEY is not set.", status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        session = stripe.checkout.Session.create(
            api_key=settings.STRIPE_SECRET_KEY,
            mode="payment",
            customer_email=user.email,
            line_items=[
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": plan.currency.lower(),
                        "unit_amount": int(plan.price * 100),
                        "product_data": {"name": f"AI Travel Guide {plan.name} plan"},
                    },
                }
            ],
            success_url=settings.CHECKOUT_SUCCESS_URL,
            cancel_url=settings.CHECKOUT_CANCEL_URL,
            metadata={"user_id": str(user.id), "plan_id": str(plan.id)},
        )
    except stripe.StripeError as exc:
        logger.error("Stripe checkout failed: %s", exc)
        raise ApiError(
            "payment_provider_error", "Could not start checkout. Try again later.", status.HTTP_503_SERVICE_UNAVAILABLE
        )
    return session.id, session.url


def verify_event(payload: bytes, headers):
    """Return the parsed event if the signature is valid, otherwise raise 400."""
    try:
        if is_stripe_mode():
            stripe.Webhook.construct_event(payload, headers.get("Stripe-Signature", ""), settings.STRIPE_WEBHOOK_SECRET)
        else:
            expected = hmac.new(settings.PAYMENTS_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, headers.get("X-Mock-Signature", "")):
                raise ValueError("bad signature")
        return json.loads(payload)
    except (ValueError, stripe.SignatureVerificationError):
        raise ApiError("invalid_signature", "Webhook signature verification failed.")


def handle_event(event):
    """Apply a payment event. Safe to call more than once for the same provider_ref."""
    event_type = event.get("type", "")
    provider_ref = event.get("data", {}).get("object", {}).get("id", "")
    if event_type != PAID_EVENT and event_type not in FAILED_EVENTS:
        return "ignored"

    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("subscription__plan")
            .filter(provider_ref=provider_ref)
            .first()
        )
        if payment is None:
            logger.warning("Webhook for unknown provider_ref %s", provider_ref)
            return "ignored"
        if payment.status != Payment.Status.PENDING:
            return "already_processed"

        if event_type == PAID_EVENT:
            _activate(payment)
            return "activated"

        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        payment.subscription.status = Subscription.Status.CANCELED
        payment.subscription.save(update_fields=["status"])
        return "failed"


def _activate(payment):
    subscription = payment.subscription
    now = timezone.now()
    days = PERIOD_DAYS.get(subscription.plan.interval)

    Subscription.objects.filter(user=payment.user, status=Subscription.Status.ACTIVE).exclude(
        pk=subscription.pk
    ).update(status=Subscription.Status.CANCELED)

    subscription.status = Subscription.Status.ACTIVE
    subscription.current_period_end = now + timedelta(days=days) if days else None
    subscription.save(update_fields=["status", "current_period_end"])

    payment.status = Payment.Status.SUCCEEDED
    payment.save(update_fields=["status"])
