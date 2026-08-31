from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from .forms import (
    AccountSettingsForm,
    AppearanceSettingsForm,
    ChangePasswordForm,
    CommentForm,
    LoginForm,
    MessageForm,
    NotificationSettingsForm,
    PostCreateForm,
    PrivacySettingsForm,
    ProfileEditForm,
    ReportForm,
    RequestResetForm,
    SetNewPasswordForm,
    SignUpForm,
    StoryCreateForm,
)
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


# ---------------------------------------------------------------------------
# Landing & static pages
# ---------------------------------------------------------------------------

def landing(request):
    if request.user.is_authenticated:
        return redirect("discover")
    return render(request, "landing.html")


def safety(request):
    return render(request, "static/safety.html")


def about(request):
    return render(request, "static/about.html")


def community_guidelines(request):
    return render(request, "static/guidelines.html")


def privacy_policy(request):
    return render(request, "static/privacy_policy.html")


def terms(request):
    return render(request, "static/terms.html")


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def signup_view(request):
    if request.user.is_authenticated:
        return redirect("discover")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            messages.success(request, f"Welcome to SnapSpace, {user.name}!")
            return redirect("discover")
    else:
        form = SignUpForm()
    return render(request, "auth/signup.html", {"form": form})


def check_username(request):
    username = request.GET.get("username", "").strip().lower()
    available = bool(username) and not User.objects.filter(username__iexact=username).exists()
    return JsonResponse({"available": available})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("discover")
    if request.method == "POST":
        form = LoginForm(request, data=request.POST)
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user_obj = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
        user = None
        if user_obj:
            user = authenticate(request, username=user_obj.username, password=password)
        if user is not None:
            auth_login(request, user)
            if not request.POST.get("remember_me"):
                request.session.set_expiry(0)
            LoginEvent.objects.create(
                user=user,
                ip_address=request.META.get("REMOTE_ADDR"),
                user_agent=request.META.get("HTTP_USER_AGENT", "")[:255],
            )
            next_url = request.POST.get("next") or request.GET.get("next")
            return redirect(next_url or "discover")
        messages.error(request, "Invalid email/username or password.")
    else:
        form = LoginForm()
    return render(request, "auth/login.html", {"form": form})


@login_required
def logout_view(request):
    auth_logout(request)
    messages.success(request, "You've been logged out.")
    return redirect("landing")


def password_reset_request(request):
    if request.method == "POST":
        form = RequestResetForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            user = User.objects.filter(email__iexact=email).first()
            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)
                request.session["reset_uid"] = uid
                request.session["reset_token"] = token
                # In production this link is emailed. For this demo we show it directly.
                reset_url = request.build_absolute_uri(reverse("password_reset_confirm", args=[uid, token]))
                messages.info(request, f"A password reset link has been generated: {reset_url}")
            return redirect("password_reset_sent")
    else:
        form = RequestResetForm()
    return render(request, "auth/password_reset_request.html", {"form": form})


def password_reset_sent(request):
    return render(request, "auth/password_reset_sent.html")


def password_reset_confirm(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None

    valid = user is not None and default_token_generator.check_token(user, token)

    if not valid:
        return render(request, "auth/password_reset_invalid.html")

    if request.method == "POST":
        form = SetNewPasswordForm(request.POST)
        if form.is_valid():
            user.set_password(form.cleaned_data["password1"])
            user.save()
            return redirect("password_reset_complete")
    else:
        form = SetNewPasswordForm()
    return render(request, "auth/password_reset_confirm.html", {"form": form})


def password_reset_complete(request):
    return render(request, "auth/password_reset_complete.html")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _friend_ids(user):
    return user.friend_ids()


def _visible_stories_qs(request_user):
    now = timezone.now()
    friend_ids = _friend_ids(request_user)
    return (
        Story.objects.filter(expires_at__gt=now)
        .filter(Q(user=request_user) | Q(user_id__in=friend_ids))
        .select_related("user")
        .order_by("-created_at")
    )


# ---------------------------------------------------------------------------
# Camera
# ---------------------------------------------------------------------------

@login_required
def camera(request):
    if request.method == "POST":
        post_to = request.POST.get("post_to", "story")
        if post_to == "story":
            form = StoryCreateForm(request.POST, request.FILES)
            if form.is_valid():
                story = form.save(commit=False)
                story.user = request.user
                story.expires_at = timezone.now() + timedelta(hours=24)
                story.save()
                messages.success(request, "Your story is live for 24 hours!")
                return redirect("stories")
            messages.error(request, "We couldn't post that story — check the form below.")
        else:
            form = PostCreateForm(request.POST, request.FILES)
            if form.is_valid():
                post = form.save(commit=False)
                post.user = request.user
                post.visibility = Post.VISIBILITY_PUBLIC if post_to == "public" else Post.VISIBILITY_FRIENDS
                post.save()
                messages.success(request, "Posted! Your snap is now live.")
                return redirect("discover")
            messages.error(request, "We couldn't publish that post — check the form below.")
        return render(request, "camera.html", {"story_form": form if post_to == "story" else StoryCreateForm(),
                                                 "post_form": form if post_to != "story" else PostCreateForm()})

    return render(request, "camera.html", {"story_form": StoryCreateForm(), "post_form": PostCreateForm()})


# ---------------------------------------------------------------------------
# Stories
# ---------------------------------------------------------------------------

@login_required
def stories_list(request):
    stories = _visible_stories_qs(request.user)
    grouped = {}
    order = []
    for s in stories:
        if s.user_id not in grouped:
            grouped[s.user_id] = {"user": s.user, "stories": []}
            order.append(s.user_id)
        grouped[s.user_id]["stories"].append(s)

    my_stories = grouped.pop(request.user.id, None)
    friend_groups = [grouped[uid] for uid in order if uid in grouped]

    viewed_ids = set(
        StoryView.objects.filter(viewer=request.user, story__in=stories).values_list("story_id", flat=True)
    )
    for group in friend_groups:
        group["all_viewed"] = all(s.id in viewed_ids for s in group["stories"])

    return render(
        request,
        "stories/list.html",
        {"my_stories": my_stories, "friend_groups": friend_groups},
    )


@login_required
def story_viewer(request, story_id):
    story = get_object_or_404(Story.objects.select_related("user"), pk=story_id)
    friend_ids = _friend_ids(request.user)
    if story.user_id != request.user.id and story.user_id not in friend_ids:
        return HttpResponseForbidden("You can't view this story.")
    if story.is_expired():
        messages.info(request, "That story has expired.")
        return redirect("stories")

    all_user_stories = list(
        Story.objects.filter(user=story.user, expires_at__gt=timezone.now()).order_by("created_at")
    )
    if request.user != story.user:
        StoryView.objects.get_or_create(story=story, viewer=request.user)
        Story.objects.filter(pk=story.pk).update(view_count=story.views.count())

    viewers = None
    if request.user == story.user:
        viewers = story.views.select_related("viewer").order_by("-viewed_at")

    idx = all_user_stories.index(story)
    prev_id = all_user_stories[idx - 1].id if idx > 0 else None
    next_id = all_user_stories[idx + 1].id if idx < len(all_user_stories) - 1 else None

    return render(
        request,
        "stories/viewer.html",
        {
            "story": story,
            "prev_id": prev_id,
            "next_id": next_id,
            "viewers": viewers,
            "reply_form_target": reverse("story_reply", args=[story.id]),
        },
    )


@login_required
@require_POST
def story_reply(request, story_id):
    story = get_object_or_404(Story, pk=story_id)
    content = request.POST.get("content", "").strip()
    if content:
        StoryReply.objects.create(story=story, user=request.user, content=content)
        messages.success(request, "Reply sent!")
    return redirect("story_viewer", story_id=story.id)


@login_required
@require_POST
def story_delete(request, story_id):
    story = get_object_or_404(Story, pk=story_id, user=request.user)
    story.delete()
    messages.success(request, "Story deleted.")
    return redirect("stories")


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

@login_required
def chat_list(request):
    conversations = (
        Conversation.objects.filter(participants=request.user)
        .order_by("-updated_at")
        .prefetch_related("participants", "messages")
    )
    rows = []
    for c in conversations:
        other = c.other_participant(request.user)
        if not other:
            continue
        last = c.last_message()
        unread = c.messages.filter(read_at__isnull=True).exclude(sender=request.user).count()
        rows.append({"conversation": c, "other": other, "last_message": last, "unread": unread})
    return render(request, "chat/list.html", {"rows": rows})


@login_required
def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id, participants=request.user)
    other = conversation.other_participant(request.user)

    if request.method == "POST":
        form = MessageForm(request.POST, request.FILES)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.conversation = conversation
            msg.sender = request.user
            if msg.media and not msg.content:
                msg.message_type = Message.TYPE_VIDEO if msg.media.name.endswith((".mp4", ".webm")) else Message.TYPE_IMAGE
            msg.save()
            conversation.save()  # bump updated_at
            if other:
                Notification.objects.create(
                    user=other,
                    actor=request.user,
                    notification_type=Notification.TYPE_NEW_MESSAGE,
                    reference_id=conversation.id,
                    text=f"{request.user.name} sent you a message.",
                )
            return redirect("conversation_detail", conversation_id=conversation.id)
    else:
        form = MessageForm()

    msgs = conversation.messages.select_related("sender").all()
    now = timezone.now()
    conversation.messages.filter(sender=other, delivered_at__isnull=True).update(delivered_at=now) if other else None
    conversation.messages.filter(read_at__isnull=True).exclude(sender=request.user).update(read_at=now)

    return render(
        request,
        "chat/conversation.html",
        {"conversation": conversation, "other": other, "messages_list": msgs, "form": form},
    )


@login_required
def start_conversation(request, username):
    other = get_object_or_404(User, username__iexact=username)
    if other == request.user:
        return redirect("chat_list")
    if other.who_can_contact_me == User.PRIVACY_FRIENDS and other.id not in _friend_ids(request.user):
        messages.error(request, f"{other.name} only accepts messages from friends.")
        return redirect("profile", username=other.username)
    if other.who_can_contact_me == User.PRIVACY_NOBODY:
        messages.error(request, f"{other.name} isn't accepting messages right now.")
        return redirect("profile", username=other.username)
    convo = Conversation.get_or_create_for(request.user, other)
    return redirect("conversation_detail", conversation_id=convo.id)


# ---------------------------------------------------------------------------
# Friends
# ---------------------------------------------------------------------------

@login_required
def friends_page(request):
    incoming = Friendship.objects.filter(receiver=request.user, status=Friendship.STATUS_PENDING).select_related("requester")
    my_friend_ids = _friend_ids(request.user)
    friends = User.objects.filter(id__in=my_friend_ids).order_by("username")

    query = request.GET.get("q", "").strip()
    suggestions = []
    if query:
        suggestions = (
            User.objects.filter(Q(username__icontains=query) | Q(display_name__icontains=query))
            .exclude(id=request.user.id)
            .exclude(id__in=my_friend_ids)[:12]
        )
    else:
        pending_ids = set(
            Friendship.objects.filter(Q(requester=request.user) | Q(receiver=request.user)).values_list(
                "requester_id", "receiver_id"
            )
        )
        flat_pending = {uid for pair in pending_ids for uid in pair}
        suggestions = (
            User.objects.exclude(id=request.user.id)
            .exclude(id__in=my_friend_ids)
            .exclude(id__in=flat_pending)
            .order_by("?")[:8]
        )

    return render(
        request,
        "friends.html",
        {"incoming": incoming, "friends": friends, "suggestions": suggestions, "query": query},
    )


@login_required
@require_POST
def friend_request_send(request, username):
    target = get_object_or_404(User, username__iexact=username)
    if target == request.user:
        return redirect("friends")
    Friendship.objects.get_or_create(requester=request.user, receiver=target, defaults={"status": Friendship.STATUS_PENDING})
    messages.success(request, f"Friend request sent to {target.name}.")
    return redirect(request.META.get("HTTP_REFERER") or reverse("friends"))


@login_required
@require_POST
def friend_request_accept(request, request_id):
    fr = get_object_or_404(Friendship, pk=request_id, receiver=request.user)
    fr.status = Friendship.STATUS_ACCEPTED
    fr.save()
    messages.success(request, f"You and {fr.requester.name} are now friends!")
    return redirect("friends")


@login_required
@require_POST
def friend_request_decline(request, request_id):
    fr = get_object_or_404(Friendship, pk=request_id, receiver=request.user)
    fr.status = Friendship.STATUS_DECLINED
    fr.save()
    return redirect("friends")


@login_required
@require_POST
def friend_remove(request, username):
    other = get_object_or_404(User, username__iexact=username)
    Friendship.objects.filter(
        Q(requester=request.user, receiver=other) | Q(requester=other, receiver=request.user)
    ).delete()
    messages.info(request, f"Removed {other.name} from your friends.")
    return redirect(request.META.get("HTTP_REFERER") or reverse("friends"))


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@login_required
def profile_view(request, username):
    profile_user = get_object_or_404(User, username__iexact=username)
    is_own = profile_user == request.user
    friend_ids = _friend_ids(request.user)
    is_friend = profile_user.id in friend_ids
    pending_out = Friendship.objects.filter(requester=request.user, receiver=profile_user, status=Friendship.STATUS_PENDING).exists()
    pending_in = Friendship.objects.filter(requester=profile_user, receiver=request.user, status=Friendship.STATUS_PENDING).exists()

    posts_qs = Post.objects.filter(user=profile_user)
    if not is_own:
        if profile_user.who_can_find_me == User.PRIVACY_NOBODY and not is_friend:
            posts_qs = Post.objects.none()
        elif not is_friend:
            posts_qs = posts_qs.filter(visibility=Post.VISIBILITY_PUBLIC)

    highlights = Story.objects.filter(user=profile_user, expires_at__gt=timezone.now())

    return render(
        request,
        "profile.html",
        {
            "profile_user": profile_user,
            "is_own": is_own,
            "is_friend": is_friend,
            "pending_out": pending_out,
            "pending_in": pending_in,
            "friends_count": len(profile_user.friend_ids()),
            "posts": posts_qs[:24],
            "highlights": highlights,
        },
    )


@login_required
def profile_edit(request):
    if request.method == "POST":
        form = ProfileEditForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated.")
            return redirect("profile", username=request.user.username)
    else:
        form = ProfileEditForm(instance=request.user)
    return render(request, "profile_edit.html", {"form": form})


# ---------------------------------------------------------------------------
# Discover
# ---------------------------------------------------------------------------

@login_required
def discover(request):
    category = request.GET.get("category", "")
    posts_qs = Post.objects.filter(visibility=Post.VISIBILITY_PUBLIC).select_related("user").annotate(
        reactions_count=Count("reactions", distinct=True), comments_count=Count("comments", distinct=True)
    ).order_by("-created_at")
    if category:
        posts_qs = posts_qs.filter(category__iexact=category)

    categories = (
        Post.objects.filter(visibility=Post.VISIBILITY_PUBLIC)
        .exclude(category="")
        .values_list("category", flat=True)
        .distinct()
    )

    paginator = Paginator(posts_qs, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    featured_creators = (
        User.objects.annotate(public_posts=Count("posts", filter=Q(posts__visibility=Post.VISIBILITY_PUBLIC)))
        .filter(public_posts__gt=0)
        .exclude(id=request.user.id)
        .order_by("-public_posts")[:6]
    )

    return render(
        request,
        "discover.html",
        {
            "page_obj": page_obj,
            "categories": categories,
            "active_category": category,
            "featured_creators": featured_creators,
        },
    )


@login_required
@require_POST
def post_react(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    reaction_type = request.POST.get("reaction_type", Reaction.TYPE_LIKE)
    reaction, created = Reaction.objects.get_or_create(user=request.user, post=post, defaults={"reaction_type": reaction_type})
    if not created:
        if reaction.reaction_type == reaction_type:
            reaction.delete()
            liked = False
        else:
            reaction.reaction_type = reaction_type
            reaction.save()
            liked = True
    else:
        liked = True
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"liked": liked, "count": post.like_count()})
    return redirect(request.META.get("HTTP_REFERER") or reverse("discover"))


@login_required
@require_POST
def post_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.user = request.user
        comment.save()
    return redirect(request.META.get("HTTP_REFERER") or reverse("discover"))


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

@login_required
def search(request):
    query = request.GET.get("q", "").strip()
    results = {"users": [], "posts": [], "stories": []}
    if query:
        recent = request.session.get("recent_searches", [])
        recent = [q for q in recent if q.lower() != query.lower()]
        recent.insert(0, query)
        request.session["recent_searches"] = recent[:8]

        results["users"] = User.objects.filter(
            Q(username__icontains=query) | Q(display_name__icontains=query)
        ).exclude(id=request.user.id)[:10]
        results["posts"] = Post.objects.filter(
            Q(title__icontains=query) | Q(caption__icontains=query), visibility=Post.VISIBILITY_PUBLIC
        )[:10]
        friend_ids = _friend_ids(request.user)
        results["stories"] = Story.objects.filter(
            Q(caption__icontains=query), expires_at__gt=timezone.now(), user_id__in=friend_ids
        )[:10]

    return render(
        request,
        "search.html",
        {"query": query, "results": results, "recent_searches": request.session.get("recent_searches", [])},
    )


@login_required
@require_POST
def clear_search_history(request):
    request.session["recent_searches"] = []
    return redirect("search")


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

@login_required
def notifications_view(request):
    notes = Notification.objects.filter(user=request.user).select_related("actor")[:50]
    return render(request, "notifications.html", {"notifications": notes})


@login_required
@require_POST
def notifications_mark_all_read(request):
    Notification.objects.filter(user=request.user, read=False).update(read=True)
    return redirect("notifications")


@login_required
@require_POST
def notification_mark_read(request, notification_id):
    note = get_object_or_404(Notification, pk=notification_id, user=request.user)
    note.read = True
    note.save()
    return redirect("notifications")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

@login_required
def settings_home(request):
    return render(request, "settings/index.html")


@login_required
def settings_account(request):
    if request.method == "POST":
        form = AccountSettingsForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Account information updated.")
            return redirect("settings_account")
    else:
        form = AccountSettingsForm(instance=request.user)
    return render(request, "settings/account.html", {"form": form})


@login_required
def settings_privacy(request):
    if request.method == "POST":
        form = PrivacySettingsForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Privacy settings updated.")
            return redirect("settings_privacy")
    else:
        form = PrivacySettingsForm(instance=request.user)
    return render(request, "settings/privacy.html", {"form": form})


@login_required
def settings_notifications(request):
    if request.method == "POST":
        form = NotificationSettingsForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Notification preferences updated.")
            return redirect("settings_notifications")
    else:
        form = NotificationSettingsForm(instance=request.user)
    return render(request, "settings/notifications.html", {"form": form})


@login_required
def settings_appearance(request):
    if request.method == "POST":
        form = AppearanceSettingsForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Appearance updated.")
            return redirect("settings_appearance")
    else:
        form = AppearanceSettingsForm(instance=request.user)
    return render(request, "settings/appearance.html", {"form": form})


@login_required
def settings_security(request):
    password_form = ChangePasswordForm(user=request.user)
    if request.method == "POST":
        password_form = ChangePasswordForm(request.POST, user=request.user)
        if password_form.is_valid():
            request.user.set_password(password_form.cleaned_data["new_password1"])
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, "Password changed successfully.")
            return redirect("settings_security")
    login_events = request.user.login_events.all()[:10]
    return render(request, "settings/security.html", {"form": password_form, "login_events": login_events})


@login_required
@require_POST
def settings_toggle_2fa(request):
    request.user.two_factor_enabled = not request.user.two_factor_enabled
    request.user.save()
    state = "enabled" if request.user.two_factor_enabled else "disabled"
    messages.success(request, f"Two-factor authentication {state}.")
    return redirect("settings_security")


@login_required
def settings_safety(request):
    blocked = BlockedUser.objects.filter(user=request.user).select_related("blocked")
    my_reports = Report.objects.filter(reporter=request.user)[:20]
    return render(request, "settings/safety.html", {"blocked": blocked, "my_reports": my_reports})


@login_required
@require_POST
def block_user(request, username):
    target = get_object_or_404(User, username__iexact=username)
    if target != request.user:
        BlockedUser.objects.get_or_create(user=request.user, blocked=target)
        Friendship.objects.filter(
            Q(requester=request.user, receiver=target) | Q(requester=target, receiver=request.user)
        ).delete()
        messages.success(request, f"Blocked {target.name}.")
    return redirect(request.META.get("HTTP_REFERER") or reverse("settings_safety"))


@login_required
@require_POST
def unblock_user(request, username):
    target = get_object_or_404(User, username__iexact=username)
    BlockedUser.objects.filter(user=request.user, blocked=target).delete()
    messages.info(request, f"Unblocked {target.name}.")
    return redirect("settings_safety")


@login_required
def settings_account_management(request):
    return render(request, "settings/account_management.html")


@login_required
@require_POST
def deactivate_account(request):
    request.user.is_deactivated = True
    request.user.save()
    auth_logout(request)
    messages.info(request, "Your account has been deactivated. Log back in anytime to reactivate it.")
    return redirect("landing")


@login_required
@require_POST
def delete_account(request):
    user = request.user
    auth_logout(request)
    user.delete()
    messages.success(request, "Your account has been permanently deleted.")
    return redirect("landing")


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

@login_required
def report_content(request, target_type, target_id):
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            report.target_type = target_type
            report.target_id = target_id
            report.save()
            return render(request, "report_confirmation.html")
    else:
        form = ReportForm()
    return render(request, "report_form.html", {"form": form, "target_type": target_type, "target_id": target_id})


# ---------------------------------------------------------------------------
# Admin dashboard (custom, for staff users)
# ---------------------------------------------------------------------------

def _staff_required(user):
    return user.is_authenticated and user.is_staff


@login_required
def admin_dashboard(request):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")

    now = timezone.now()
    week_ago = now - timedelta(days=7)

    stats = {
        "total_users": User.objects.count(),
        "active_users": User.objects.filter(last_active__gte=now - timedelta(minutes=5)).count(),
        "new_users": User.objects.filter(date_joined__gte=week_ago).count(),
        "stories_posted": Story.objects.filter(created_at__gte=week_ago).count(),
        "messages_sent": Message.objects.filter(created_at__gte=week_ago).count(),
        "reports_pending": Report.objects.filter(status=Report.STATUS_PENDING).count(),
        "suspended_accounts": User.objects.filter(is_suspended=True).count(),
    }
    recent_reports = Report.objects.select_related("reporter")[:10]
    return render(request, "admin_dashboard/index.html", {"stats": stats, "recent_reports": recent_reports})


@login_required
def admin_users(request):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")
    query = request.GET.get("q", "")
    users = User.objects.all().order_by("-date_joined")
    if query:
        users = users.filter(Q(username__icontains=query) | Q(email__icontains=query))
    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "admin_dashboard/users.html", {"page_obj": page_obj, "query": query})


@login_required
@require_POST
def admin_suspend_user(request, user_id):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")
    target = get_object_or_404(User, pk=user_id)
    target.is_suspended = True
    target.save()
    messages.success(request, f"Suspended {target.username}.")
    return redirect("admin_users")


@login_required
@require_POST
def admin_restore_user(request, user_id):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")
    target = get_object_or_404(User, pk=user_id)
    target.is_suspended = False
    target.is_deactivated = False
    target.save()
    messages.success(request, f"Restored {target.username}.")
    return redirect("admin_users")


@login_required
def admin_reports(request):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")
    status = request.GET.get("status", "")
    reports = Report.objects.select_related("reporter").all()
    if status:
        reports = reports.filter(status=status)
    return render(request, "admin_dashboard/reports.html", {"reports": reports, "status": status})


@login_required
@require_POST
def admin_report_update(request, report_id):
    if not _staff_required(request.user):
        return HttpResponseForbidden("Staff access only.")
    report = get_object_or_404(Report, pk=report_id)
    new_status = request.POST.get("status")
    if new_status in dict(Report.STATUS_CHOICES):
        report.status = new_status
        report.save()
        messages.success(request, "Report updated.")
    return redirect("admin_reports")
