from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Comment, Friendship, Notification, Reaction, StoryReply


@receiver(post_save, sender=Friendship)
def notify_friend_request(sender, instance, created, **kwargs):
    if created and instance.status == Friendship.STATUS_PENDING:
        Notification.objects.create(
            user=instance.receiver,
            actor=instance.requester,
            notification_type=Notification.TYPE_FRIEND_REQUEST,
            reference_id=instance.id,
            text=f"{instance.requester.name} sent you a friend request.",
        )
    elif not created and instance.status == Friendship.STATUS_ACCEPTED:
        Notification.objects.create(
            user=instance.requester,
            actor=instance.receiver,
            notification_type=Notification.TYPE_FRIEND_ACCEPTED,
            reference_id=instance.id,
            text=f"{instance.receiver.name} accepted your friend request.",
        )


@receiver(post_save, sender=Reaction)
def notify_reaction(sender, instance, created, **kwargs):
    if created and instance.post.user_id != instance.user_id:
        Notification.objects.create(
            user=instance.post.user,
            actor=instance.user,
            notification_type=Notification.TYPE_REACTION,
            reference_id=instance.post_id,
            text=f"{instance.user.name} reacted to your post.",
        )


@receiver(post_save, sender=Comment)
def notify_comment(sender, instance, created, **kwargs):
    if created and instance.post.user_id != instance.user_id:
        Notification.objects.create(
            user=instance.post.user,
            actor=instance.user,
            notification_type=Notification.TYPE_COMMENT,
            reference_id=instance.post_id,
            text=f"{instance.user.name} commented on your post.",
        )


@receiver(post_save, sender=StoryReply)
def notify_story_reply(sender, instance, created, **kwargs):
    if created and instance.story.user_id != instance.user_id:
        Notification.objects.create(
            user=instance.story.user,
            actor=instance.user,
            notification_type=Notification.TYPE_STORY_REPLY,
            reference_id=instance.story_id,
            text=f"{instance.user.name} replied to your story.",
        )
