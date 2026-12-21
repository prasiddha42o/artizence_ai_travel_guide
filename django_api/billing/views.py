from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import payments
from .models import Plan
from .quota import active_subscription, chats_today, current_plan, scans_today
from .serializers import CheckoutSerializer, PlanSerializer, SubscriptionSerializer


class PlanListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = None
    queryset = Plan.objects.all()
    serializer_class = PlanSerializer


class CheckoutView(APIView):
    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = payments.create_checkout(request.user, serializer.validated_data["plan_id"])
        return Response(result, status=status.HTTP_201_CREATED)


class MySubscriptionView(APIView):
    def get(self, request):
        user = request.user
        plan = current_plan(user)
        subscription = active_subscription(user)
        return Response(
            {
                "plan": PlanSerializer(plan).data,
                "subscription": SubscriptionSerializer(subscription).data if subscription else None,
                "usage": {
                    "scans_today": scans_today(user),
                    "daily_scan_limit": plan.daily_scan_limit,
                    "chats_today": chats_today(user),
                    "chat_limit": plan.chat_limit,
                },
            }
        )


class PaymentWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        event = payments.verify_event(request.body, request.headers)
        result = payments.handle_event(event)
        return Response({"status": result})
