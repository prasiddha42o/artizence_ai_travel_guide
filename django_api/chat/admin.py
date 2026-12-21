from django.contrib import admin

from .models import ChatMessage, ChatSession


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    readonly_fields = ["role", "content", "created_at"]


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "place", "created_at"]
    search_fields = ["title", "user__email", "place__name"]
    raw_id_fields = ["user", "place"]
    inlines = [ChatMessageInline]
