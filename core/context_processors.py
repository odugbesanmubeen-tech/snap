from .models import Friendship, Message, Notification


def nav_counts(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}

    unread_notifications = Notification.objects.filter(user=user, read=False).count()
    pending_requests = Friendship.objects.filter(receiver=user, status=Friendship.STATUS_PENDING).count()
    unread_messages = (
        Message.objects.filter(conversation__participants=user, read_at__isnull=True)
        .exclude(sender=user)
        .count()
    )

    return {
        "nav_unread_notifications": unread_notifications,
        "nav_pending_requests": pending_requests,
        "nav_unread_messages": unread_messages,
    }
