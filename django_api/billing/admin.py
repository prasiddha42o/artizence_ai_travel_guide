from django.contrib import admin

from .models import Payment, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "currency", "interval", "daily_scan_limit", "chat_limit"]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "plan", "status", "current_period_end", "created_at"]
    list_filter = ["status", "plan"]
    search_fields = ["user__email", "provider_sub_id"]
    raw_id_fields = ["user"]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["provider_ref", "user", "amount", "currency", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["provider_ref", "user__email"]
    raw_id_fields = ["user", "subscription"]
