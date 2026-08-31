import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse
from django.utils import timezone


def avatar_upload_path(instance, filename):
    ext = filename.split(".")[-1]
    return f"avatars/{instance.id}/{uuid.uuid4().hex}.{ext}"


def media_upload_path(instance, filename):
    ext = filename.split(".")[-1]
    return f"uploads/{instance.__class__.__name__.lower()}/{uuid.uuid4().hex}.{ext}"


class User(AbstractUser):
    """Custom user with the extra profile fields SnapSpace needs."""

    display_name = models.CharField(max_length=60, blank=True)
    bio = models.CharField(max_length=150, blank=True)
    avatar = models.ImageField(upload_to=avatar_upload_path, blank=True, null=True)
    date_of_birth = models.DateField(null=True, blank=True)

    PRIVACY_EVERYONE = "everyone"
    PRIVACY_FRIENDS = "friends"
    PRIVACY_NOBODY = "nobody"
    PRIVACY_CHOICES = [
        (PRIVACY_EVERYONE, "Everyone"),
        (PRIVACY_FRIENDS, "Friends only"),
        (PRIVACY_NOBODY, "Nobody"),
    ]
    who_can_contact_me = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default=PRIVACY_FRIENDS)
    who_can_view_stories = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default=PRIVACY_FRIENDS)
    who_can_find_me = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default=PRIVACY_EVERYONE)
    share_location = models.BooleanField(default=False)
    show_activity_status = models.BooleanField(default=True)

    notify_messages = models.BooleanField(default=True)
    notify_friend_requests = models.BooleanField(default=True)
    notify_stories = models.BooleanField(default=True)
    notify_reactions = models.BooleanField(default=True)
    notify_discover = models.BooleanField(default=False)

    APPEARANCE_LIGHT = "light"
    APPEARANCE_DARK = "dark"
    APPEARANCE_SYSTEM = "system"
    appearance = models.CharField(
        max_length=10,
        choices=[(APPEARANCE_LIGHT, "Light"), (APPEARANCE_DARK, "Dark"), (APPEARANCE_SYSTEM, "System")],
        default=APPEARANCE_SYSTEM,
    )

    two_factor_enabled = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)
    is_deactivated = models.BooleanField(default=False)
    last_active = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.username

    def get_absolute_url(self):
        return reverse("profile", kwargs={"username": self.username})

    @property
    def name(self):
        return self.display_name or self.get_full_name() or self.username

    def is_online(self):
        if not self.show_activity_status:
            return False
        return timezone.now() - self.last_active < timedelta(minutes=5)

    def friends_queryset(self):
        accepted = Friendship.objects.filter(
            models.Q(requester=self) | models.Q(receiver=self),
            status=Friendship.STATUS_ACCEPTED,
        )
        ids = set()
        for f in accepted:
            ids.add(f.receiver_id if f.requester_id == self.id else f.requester_id)
        return User.objects.filter(id__in=ids)

    def friend_ids(self):
        return set(self.friends_queryset().values_list("id", flat=True))


class Friendship(models.Model):
    STATUS_PENDING = "pending"
    STATUS_ACCEPTED = "accepted"
    STATUS_DECLINED = "declined"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_DECLINED, "Declined"),
    ]

    requester = models.ForeignKey(User, related_name="sent_requests", on_delete=models.CASCADE)
    receiver = models.ForeignKey(User, related_name="received_requests", on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("requester", "receiver")

    def __str__(self):
        return f"{self.requester} -> {self.receiver} ({self.status})"

    def mutual_friends_count(self):
        return len(self.requester.friend_ids() & self.receiver.friend_ids())


class Conversation(models.Model):
    participants = models.ManyToManyField(User, related_name="conversations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversation {self.id}"

    def other_participant(self, user):
        return self.participants.exclude(id=user.id).first()

    def last_message(self):
        return self.messages.order_by("-created_at").first()

    @classmethod
    def get_or_create_for(cls, user_a, user_b):
        convo = (
            cls.objects.filter(participants=user_a)
            .filter(participants=user_b)
            .annotate(pcount=models.Count("participants"))
            .filter(pcount=2)
            .first()
        )
        if convo:
            return convo
        convo = cls.objects.create()
        convo.participants.add(user_a, user_b)
        return convo


class Message(models.Model):
    TYPE_TEXT = "text"
    TYPE_IMAGE = "image"
    TYPE_VIDEO = "video"
    TYPE_EMOJI = "emoji"
    TYPE_CHOICES = [
        (TYPE_TEXT, "Text"),
        (TYPE_IMAGE, "Image"),
        (TYPE_VIDEO, "Video"),
        (TYPE_EMOJI, "Emoji"),
    ]

    conversation = models.ForeignKey(Conversation, related_name="messages", on_delete=models.CASCADE)
    sender = models.ForeignKey(User, related_name="sent_messages", on_delete=models.CASCADE)
    content = models.TextField(blank=True)
    media = models.FileField(upload_to=media_upload_path, blank=True, null=True)
    message_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_TEXT)
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message {self.id} from {self.sender}"

    @property
    def status(self):
        if self.read_at:
            return "read"
        if self.delivered_at:
            return "delivered"
        return "sent"


class Story(models.Model):
    MEDIA_IMAGE = "image"
    MEDIA_VIDEO = "video"
    MEDIA_TEXT = "text"
    MEDIA_CHOICES = [
        (MEDIA_IMAGE, "Image"),
        (MEDIA_VIDEO, "Video"),
        (MEDIA_TEXT, "Text"),
    ]

    user = models.ForeignKey(User, related_name="stories", on_delete=models.CASCADE)
    media = models.FileField(upload_to=media_upload_path, blank=True, null=True)
    media_type = models.CharField(max_length=10, choices=MEDIA_CHOICES, default=MEDIA_IMAGE)
    text_content = models.CharField(max_length=200, blank=True)
    background_color = models.CharField(max_length=20, default="#FFFC00")
    caption = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    view_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=24)
        super().save(*args, **kwargs)

    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"Story {self.id} by {self.user}"


class StoryView(models.Model):
    story = models.ForeignKey(Story, related_name="views", on_delete=models.CASCADE)
    viewer = models.ForeignKey(User, related_name="story_views", on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("story", "viewer")


class StoryReply(models.Model):
    story = models.ForeignKey(Story, related_name="replies", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="story_replies", on_delete=models.CASCADE)
    content = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)


class Post(models.Model):
    VISIBILITY_PUBLIC = "public"
    VISIBILITY_FRIENDS = "friends"
    VISIBILITY_CHOICES = [
        (VISIBILITY_PUBLIC, "Public"),
        (VISIBILITY_FRIENDS, "Friends"),
    ]

    user = models.ForeignKey(User, related_name="posts", on_delete=models.CASCADE)
    media = models.FileField(upload_to=media_upload_path, blank=True, null=True)
    title = models.CharField(max_length=120, blank=True)
    caption = models.TextField(blank=True)
    category = models.CharField(max_length=40, blank=True, default="general")
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=VISIBILITY_PUBLIC)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title or f"Post {self.id}"

    def like_count(self):
        return self.reactions.filter(reaction_type=Reaction.TYPE_LIKE).count()

    def comment_count(self):
        return self.comments.count()


class Reaction(models.Model):
    TYPE_LIKE = "like"
    TYPE_LOVE = "love"
    TYPE_LAUGH = "laugh"
    TYPE_WOW = "wow"
    TYPE_CHOICES = [
        (TYPE_LIKE, "Like"),
        (TYPE_LOVE, "Love"),
        (TYPE_LAUGH, "Laugh"),
        (TYPE_WOW, "Wow"),
    ]

    user = models.ForeignKey(User, related_name="reactions", on_delete=models.CASCADE)
    post = models.ForeignKey(Post, related_name="reactions", on_delete=models.CASCADE)
    reaction_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default=TYPE_LIKE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "post")


class Comment(models.Model):
    user = models.ForeignKey(User, related_name="comments", on_delete=models.CASCADE)
    post = models.ForeignKey(Post, related_name="comments", on_delete=models.CASCADE)
    content = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Notification(models.Model):
    TYPE_FRIEND_REQUEST = "friend_request"
    TYPE_FRIEND_ACCEPTED = "friend_accepted"
    TYPE_NEW_MESSAGE = "new_message"
    TYPE_STORY_REPLY = "story_reply"
    TYPE_REACTION = "reaction"
    TYPE_COMMENT = "comment"
    TYPE_MENTION = "mention"
    TYPE_CHOICES = [
        (TYPE_FRIEND_REQUEST, "Friend request"),
        (TYPE_FRIEND_ACCEPTED, "Friend accepted"),
        (TYPE_NEW_MESSAGE, "New message"),
        (TYPE_STORY_REPLY, "Story reply"),
        (TYPE_REACTION, "Reaction"),
        (TYPE_COMMENT, "Comment"),
        (TYPE_MENTION, "Mention"),
    ]

    user = models.ForeignKey(User, related_name="notifications", on_delete=models.CASCADE)
    actor = models.ForeignKey(User, related_name="actions", on_delete=models.CASCADE, null=True, blank=True)
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    reference_id = models.PositiveIntegerField(null=True, blank=True)
    text = models.CharField(max_length=255, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def icon(self):
        return {
            self.TYPE_FRIEND_REQUEST: "user-plus",
            self.TYPE_FRIEND_ACCEPTED: "users",
            self.TYPE_NEW_MESSAGE: "message-circle",
            self.TYPE_STORY_REPLY: "corner-up-left",
            self.TYPE_REACTION: "heart",
            self.TYPE_COMMENT: "message-square",
            self.TYPE_MENTION: "at-sign",
        }.get(self.notification_type, "bell")


class Report(models.Model):
    TARGET_POST = "post"
    TARGET_STORY = "story"
    TARGET_MESSAGE = "message"
    TARGET_PROFILE = "profile"
    TARGET_COMMENT = "comment"
    TARGET_CHOICES = [
        (TARGET_POST, "Post"),
        (TARGET_STORY, "Story"),
        (TARGET_MESSAGE, "Message"),
        (TARGET_PROFILE, "Profile"),
        (TARGET_COMMENT, "Comment"),
    ]

    REASON_SPAM = "spam"
    REASON_HARASSMENT = "harassment"
    REASON_IMPERSONATION = "impersonation"
    REASON_INAPPROPRIATE = "inappropriate"
    REASON_HATE = "hate"
    REASON_OTHER = "other"
    REASON_CHOICES = [
        (REASON_SPAM, "Spam"),
        (REASON_HARASSMENT, "Harassment"),
        (REASON_IMPERSONATION, "Impersonation"),
        (REASON_INAPPROPRIATE, "Inappropriate content"),
        (REASON_HATE, "Hate or abuse"),
        (REASON_OTHER, "Other"),
    ]

    STATUS_PENDING = "pending"
    STATUS_REVIEWED = "reviewed"
    STATUS_REMOVED = "removed"
    STATUS_ESCALATED = "escalated"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_REVIEWED, "Reviewed"),
        (STATUS_REMOVED, "Content removed"),
        (STATUS_ESCALATED, "Escalated"),
    ]

    reporter = models.ForeignKey(User, related_name="reports_filed", on_delete=models.CASCADE)
    target_type = models.CharField(max_length=10, choices=TARGET_CHOICES)
    target_id = models.PositiveIntegerField()
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class BlockedUser(models.Model):
    user = models.ForeignKey(User, related_name="blocking", on_delete=models.CASCADE)
    blocked = models.ForeignKey(User, related_name="blocked_by", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "blocked")


class LoginEvent(models.Model):
    user = models.ForeignKey(User, related_name="login_events", on_delete=models.CASCADE)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
