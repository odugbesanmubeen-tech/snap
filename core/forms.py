from datetime import date

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import Comment, Message, Post, Report, Story, User

TEXT_INPUT = "w-full rounded-xl border border-gray-200 bg-gray-50 px-4 py-3 text-sm focus:border-yellow-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-yellow-300 transition"


def styled(widget_cls, **attrs):
    attrs.setdefault("class", TEXT_INPUT)
    return widget_cls(attrs=attrs)


class SignUpForm(forms.ModelForm):
    first_name = forms.CharField(max_length=30, widget=styled(forms.TextInput, placeholder="First name"))
    last_name = forms.CharField(max_length=30, widget=styled(forms.TextInput, placeholder="Last name"))
    username = forms.CharField(max_length=30, widget=styled(forms.TextInput, placeholder="Username"))
    email = forms.EmailField(widget=styled(forms.EmailInput, placeholder="Email"))
    password1 = forms.CharField(label="Password", widget=styled(forms.PasswordInput, placeholder="Password"))
    password2 = forms.CharField(label="Confirm password", widget=styled(forms.PasswordInput, placeholder="Confirm password"))
    date_of_birth = forms.DateField(
        widget=styled(forms.DateInput, type="date"),
        help_text="You must be at least 13 years old to join SnapSpace.",
    )
    agree_to_terms = forms.BooleanField(
        required=True,
        label="I agree to the Terms and Community Guidelines",
        error_messages={"required": "You must accept the Terms to create an account."},
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email"]

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        if not username.isidentifier() and not username.replace("_", "").isalnum():
            raise ValidationError("Usernames can only contain letters, numbers, and underscores.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("That username is already taken. Try another one.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        age = (date.today() - dob).days // 365
        if age < 13:
            raise ValidationError("You must be at least 13 years old to use SnapSpace.")
        return dob

    def clean_password2(self):
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        if p1 and len(p1) < 8:
            raise ValidationError("Password must be at least 8 characters long.")
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["username"]
        user.email = self.cleaned_data["email"]
        user.date_of_birth = self.cleaned_data["date_of_birth"]
        user.display_name = f"{user.first_name} {user.last_name}".strip()
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(widget=styled(forms.TextInput, placeholder="Email or username", autofocus=True))
    password = forms.CharField(widget=styled(forms.PasswordInput, placeholder="Password"))
    remember_me = forms.BooleanField(required=False, initial=True)


class RequestResetForm(forms.Form):
    email = forms.EmailField(widget=styled(forms.EmailInput, placeholder="you@example.com"))


class SetNewPasswordForm(forms.Form):
    password1 = forms.CharField(label="New password", widget=styled(forms.PasswordInput, placeholder="New password"))
    password2 = forms.CharField(label="Confirm password", widget=styled(forms.PasswordInput, placeholder="Confirm new password"))

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        if p1 and len(p1) < 8:
            raise ValidationError("Password must be at least 8 characters long.")
        return cleaned


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["avatar", "display_name", "username", "bio"]
        widgets = {
            "display_name": styled(forms.TextInput, placeholder="Display name"),
            "username": styled(forms.TextInput, placeholder="Username"),
            "bio": styled(forms.Textarea, placeholder="Tell people about yourself", rows=3, maxlength=150),
        }

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        qs = User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("That username is already taken.")
        return username


class StoryCreateForm(forms.ModelForm):
    class Meta:
        model = Story
        fields = ["media", "media_type", "text_content", "background_color", "caption"]
        widgets = {
            "caption": styled(forms.TextInput, placeholder="Add a caption\u2026", maxlength=200),
            "text_content": styled(forms.Textarea, rows=3, maxlength=200),
        }

    def clean(self):
        cleaned = super().clean()
        media_type = cleaned.get("media_type")
        media = cleaned.get("media")
        text_content = cleaned.get("text_content")
        if media_type == Story.MEDIA_TEXT and not text_content:
            raise ValidationError("Text stories need some text.")
        if media_type in (Story.MEDIA_IMAGE, Story.MEDIA_VIDEO) and not media:
            raise ValidationError("Please attach a photo or video for this story.")
        return cleaned


class PostCreateForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["media", "title", "caption", "category", "visibility"]
        widgets = {
            "title": styled(forms.TextInput, placeholder="Give it a title"),
            "caption": styled(forms.Textarea, rows=3, placeholder="Write a caption\u2026"),
            "category": styled(forms.TextInput, placeholder="e.g. travel, comedy, art"),
        }

    def clean_media(self):
        media = self.cleaned_data.get("media")
        if not media:
            raise ValidationError("Please attach a photo or video.")
        if media.size > 10 * 1024 * 1024:
            raise ValidationError("File is too large. Max size is 10MB.")
        return media


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["content", "media", "message_type"]
        widgets = {
            "content": forms.TextInput(attrs={
                "class": "flex-1 rounded-full border border-gray-200 bg-gray-50 px-4 py-2.5 text-sm focus:border-yellow-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-yellow-300",
                "placeholder": "Send a chat\u2026",
                "autocomplete": "off",
            }),
        }

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("content") and not cleaned.get("media"):
            raise ValidationError("Message can't be empty.")
        return cleaned


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["content"]
        widgets = {
            "content": forms.TextInput(attrs={
                "class": "flex-1 rounded-full border border-gray-200 bg-gray-50 px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-yellow-300",
                "placeholder": "Add a comment\u2026",
            })
        }


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ["reason", "details"]
        widgets = {
            "reason": forms.Select(attrs={"class": TEXT_INPUT}),
            "details": styled(forms.Textarea, rows=3, placeholder="Add any extra details (optional)"),
        }


class PrivacySettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "who_can_contact_me",
            "who_can_view_stories",
            "who_can_find_me",
            "share_location",
            "show_activity_status",
        ]
        widgets = {
            "who_can_contact_me": forms.Select(attrs={"class": TEXT_INPUT}),
            "who_can_view_stories": forms.Select(attrs={"class": TEXT_INPUT}),
            "who_can_find_me": forms.Select(attrs={"class": TEXT_INPUT}),
        }


class NotificationSettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["notify_messages", "notify_friend_requests", "notify_stories", "notify_reactions", "notify_discover"]


class AppearanceSettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["appearance"]
        widgets = {"appearance": forms.RadioSelect}


class AccountSettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "username"]
        widgets = {
            "first_name": styled(forms.TextInput),
            "last_name": styled(forms.TextInput),
            "email": styled(forms.EmailInput),
            "username": styled(forms.TextInput),
        }

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        qs = User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("That username is already taken.")
        return username


class ChangePasswordForm(forms.Form):
    current_password = forms.CharField(widget=styled(forms.PasswordInput, placeholder="Current password"))
    new_password1 = forms.CharField(widget=styled(forms.PasswordInput, placeholder="New password"))
    new_password2 = forms.CharField(widget=styled(forms.PasswordInput, placeholder="Confirm new password"))

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_current_password(self):
        pwd = self.cleaned_data["current_password"]
        if self.user and not self.user.check_password(pwd):
            raise ValidationError("Your current password is incorrect.")
        return pwd

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("new_password1"), cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            raise ValidationError("New passwords do not match.")
        if p1 and len(p1) < 8:
            raise ValidationError("Password must be at least 8 characters long.")
        return cleaned
