from django.urls import path

from .views import CheckoutView, MySubscriptionView, PaymentWebhookView, PlanListView

urlpatterns = [
    path("plans", PlanListView.as_view(), name="plans"),
    path("subscriptions/checkout", CheckoutView.as_view(), name="checkout"),
    path("subscriptions/me", MySubscriptionView.as_view(), name="my-subscription"),
    path("payments/webhook", PaymentWebhookView.as_view(), name="payment-webhook"),
]
