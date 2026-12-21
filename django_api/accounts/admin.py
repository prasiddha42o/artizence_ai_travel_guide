from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import EmailOTP, User, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["-created_at"]
    list_display = ["email", "is_verified", "is_active", "is_staff", "created_at"]
    list_filter = ["is_verified", "is_active", "is_staff"]
    search_fields = ["email"]
    readonly_fields = ["created_at", "last_login"]
    inlines = [UserProfileInline]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Status", {"fields": ["is_verified", "is_active", "is_staff", "is_superuser"]}),
        ("Dates", {"fields": ["created_at", "last_login"]}),
    ]
    add_fieldsets = [(None, {"classes": ["wide"], "fields": ["email", "password1", "password2"]})]
    filter_horizontal = []


@admin.register(EmailOTP)
class EmailOTPAdmin(admin.ModelAdmin):
    list_display = ["email", "purpose", "attempts", "expires_at", "used_at", "created_at"]
    list_filter = ["purpose"]
    search_fields = ["email"]
    exclude = ["code_hash"]
