import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Comment, Conversation, Friendship, Message, Post, Reaction, Story, User


class Command(BaseCommand):
    help = "Seed the database with realistic fictional demo users and content."

    def handle(self, *args, **options):
        names = [
            ("alexmorgan", "Alex", "Morgan"),
            ("jordanlee", "Jordan", "Lee"),
            ("taylorkim", "Taylor", "Kim"),
            ("samrivera", "Sam", "Rivera"),
            ("rileychen", "Riley", "Chen"),
        ]
        users = []
        for username, first, last in names:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": f"{username}@example.com",
                    "display_name": f"{first} {last}",
                    "bio": "Just here for the good vibes ✨",
                    "date_of_birth": "1998-01-01",
                },
            )
            if created:
                user.set_password("password123")
                user.save()
            users.append(user)

        if not User.objects.filter(username="admin").exists():
            admin = User.objects.create_superuser("admin", "[email protected]", "adminpass123")
            admin.display_name = "Admin"
            admin.save()
            self.stdout.write(self.style.SUCCESS("Created superuser: admin / adminpass123"))

        # Friendships
        for i, u in enumerate(users):
            for v in users[i + 1:]:
                if random.random() < 0.6:
                    Friendship.objects.get_or_create(requester=u, receiver=v, defaults={"status": Friendship.STATUS_ACCEPTED})

        categories = ["travel", "comedy", "art", "food", "music"]
        captions = [
            "Golden hour hits different 🌅",
            "Weekend adventures with the crew",
            "New recipe, 10/10 would make again",
            "Studio session vibes 🎧",
            "Found this gem downtown",
        ]
        for u in users:
            for _ in range(random.randint(1, 3)):
                Post.objects.create(
                    user=u,
                    title=random.choice(captions),
                    caption="Sharing a moment from today.",
                    category=random.choice(categories),
                    visibility=Post.VISIBILITY_PUBLIC,
                )

        for post in Post.objects.all():
            for u in random.sample(users, k=random.randint(0, 3)):
                Reaction.objects.get_or_create(user=u, post=post, defaults={"reaction_type": Reaction.TYPE_LIKE})
            if random.random() < 0.5:
                Comment.objects.create(user=random.choice(users), post=post, content="Love this! 🔥")

        for u in users:
            if random.random() < 0.7:
                Story.objects.create(
                    user=u,
                    media_type=Story.MEDIA_TEXT,
                    text_content=random.choice(["Good morning ☀️", "On my way!", "Feeling grateful today"]),
                    background_color=random.choice(["#FFD23F", "#2B2D33", "#F2B705"]),
                    expires_at=timezone.now() + timedelta(hours=24),
                )

        convo = Conversation.get_or_create_for(users[0], users[1])
        Message.objects.get_or_create(conversation=convo, sender=users[1], content="Hey! How's it going?")
        Message.objects.get_or_create(conversation=convo, sender=users[0], content="Doing great, just posted a new story 👀")

        self.stdout.write(self.style.SUCCESS(f"Seeded {len(users)} demo users (password: password123) and sample content."))
