from django.contrib.auth import logout
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone


class SuspendedAccountMiddleware:
    """Logs out suspended/deactivated users and keeps last_active fresh."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            if user.is_suspended:
                logout(request)
                messages.error(request, "This account has been suspended for violating community guidelines.")
                return redirect(reverse("login"))
            if user.is_deactivated:
                logout(request)
                messages.info(request, "This account is deactivated. Log in again to reactivate it.")
                return redirect(reverse("login"))
            # Throttle last_active writes to avoid a DB hit every request
            now = timezone.now()
            if (now - user.last_active).total_seconds() > 60:
                user.__class__.objects.filter(pk=user.pk).update(last_active=now)

        return self.get_response(request)
