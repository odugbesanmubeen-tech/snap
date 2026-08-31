from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    BlockedUser,
    Comment,
    Conversation,
    Friendship,
    LoginEvent,
    Message,
    Notification,
    Post,
    Reaction,
    Report,
    Story,
    StoryReply,
    StoryView,
    User,
)


@admin.register(User)
class SnapSpaceUserAdmin(UserAdmin):
    list_display = ("username", "email", "display_name", "is_staff", "is_suspended", "is_deactivated", "date_joined")
    list_filter = ("is_staff", "is_suspended", "is_deactivated")
    fieldsets = UserAdmin.fieldsets + (
        ("SnapSpace profile", {
            "fields": (
                "display_name", "bio", "avatar", "date_of_birth",
                "who_can_contact_me", "who_can_view_stories", "who_can_find_me",
                "share_location", "show_activity_status", "appearance",
                "two_factor_enabled", "is_suspended", "is_deactivated",
            )
        }),
    )


admin.site.register(Friendship)
admin.site.register(Conversation)
admin.site.register(Message)
admin.site.register(Story)
admin.site.register(StoryView)
admin.site.register(StoryReply)
admin.site.register(Post)
admin.site.register(Reaction)
admin.site.register(Comment)
admin.site.register(Notification)
admin.site.register(Report)
admin.site.register(BlockedUser)
admin.site.register(LoginEvent)
