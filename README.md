# SnapSpace

A Snapchat-inspired, visual-first social platform built with Django and server-rendered HTML/Tailwind. Original branding, colors, and UI — not a copy of any existing product.

## Features

- Accounts, profiles, and JWT-free session auth (signup, login, password reset)
- Friends: requests, suggestions, search, mutual friends
- Camera page with live `getUserMedia` preview, capture, and upload
- Disappearing Stories (24h expiration, viewed/unviewed rings, replies, view counts)
- Real-time-feeling Chat (polling-based; see "Next steps" for WebSockets)
- Discover feed of public posts with categories, likes, and comments
- Global search (users, posts, stories) with recent search history
- Notifications center
- Full Settings: account, privacy, notifications, appearance, security (password + 2FA toggle + login history), safety (block/report), account deactivation/deletion
- Content reporting pipeline + custom staff Moderation/Admin dashboard (separate from Django's built-in `/django-admin/`)
- Responsive: sidebar nav on desktop, bottom nav + full-screen story/camera views on mobile
- Accessible: semantic HTML, focus states, `prefers-reduced-motion` support, alt text
- Empty states, skeleton-ready loading patterns, upload validation, friendly error messages

## Quick start

```bash
python -m venv venv
# macOS/Linux:
source venv/bin/activate
# Windows PowerShell:
venv\Scripts\Activate.ps1

pip install -r requirements.txt

python manage.py makemigrations
python manage.py migrate

# Optional: seed 5 fictional demo users + posts/stories/messages
python manage.py seed_demo_data
# creates: alexmorgan / jordanlee / taylorkim / samrivera / rileychen, all with password "password123"
# also creates a staff superuser: admin / adminpass123

python manage.py runserver
```

Visit **http://127.0.0.1:8000/**.

- Staff dashboard: `/admin-dashboard/` (log in as `admin` / `adminpass123`)
- Django's built-in admin: `/django-admin/`

## Project layout

```
snapspace/
├── core/                  # single app: models, views, forms, urls, admin, signals
│   └── management/commands/seed_demo_data.py
├── snapspace/             # project settings, root urls
├── templates/             # all HTML, organized by feature
└── static/                # css/js (Tailwind is loaded via CDN in base.html)
```

## Notes for going to production

- Swap `DEBUG=True` / the hardcoded `SECRET_KEY` for environment variables.
- Move file storage (avatars, story/post media) to S3 or similar — local `MEDIA_ROOT` won't scale or persist on most hosts.
- Chat currently reloads per request; for true real-time delivery, add Django Channels + WebSockets (the `Message`/`Conversation` models are already shaped for it).
- Story expiration is enforced by filtering on `expires_at` at query time; add a periodic cleanup task (e.g. `django-crontab` or Celery beat) to physically delete expired media from storage.
- Tailwind is loaded via CDN for simplicity — compile it via the CLI/PostCSS for production.
- Replace the placeholder Privacy Policy / Terms content with real, legally-reviewed copy.
