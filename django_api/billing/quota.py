from django.utils import timezone
from rest_framework import status

from core.exceptions import ApiError

from .defaults import FREE_PLAN_NAME
from .models import Plan, Subscription


def start_of_today():
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def active_subscription(user):
    now = timezone.now()
    subscriptions = user.subscriptions.filter(status=Subscription.Status.ACTIVE).select_related("plan")
    for subscription in subscriptions:
        if subscription.current_period_end is None or subscription.current_period_end > now:
            return subscription
    return None


def current_plan(user):
    subscription = active_subscription(user)
    if subscription:
        return subscription.plan
    return Plan.objects.get(name=FREE_PLAN_NAME)


def scans_today(user):
    return user.identifications.filter(created_at__gte=start_of_today()).count()


def check_scan_quota(user):
    plan = current_plan(user)
    if scans_today(user) >= plan.daily_scan_limit:
        raise ApiError(
            "quota_exceeded",
            f"Daily scan limit of {plan.daily_scan_limit} reached on the {plan.name} plan.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )


def chats_today(user):
    from chat.models import ChatMessage

    return ChatMessage.objects.filter(
        session__user=user,
        role=ChatMessage.Role.USER,
        created_at__gte=start_of_today(),
    ).count()


def check_chat_quota(user):
    plan = current_plan(user)
    if chats_today(user) >= plan.chat_limit:
        raise ApiError(
            "quota_exceeded",
            f"Daily chat limit of {plan.chat_limit} messages reached on the {plan.name} plan.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )
