from django.urls import path

from . import views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("about/", views.about, name="about"),
    path("safety/", views.safety, name="safety"),
    path("guidelines/", views.community_guidelines, name="guidelines"),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("terms/", views.terms, name="terms"),

    # Auth
    path("signup/", views.signup_view, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("check-username/", views.check_username, name="check_username"),
    path("forgot-password/", views.password_reset_request, name="password_reset_request"),
    path("forgot-password/sent/", views.password_reset_sent, name="password_reset_sent"),
    path("reset/<uidb64>/<token>/", views.password_reset_confirm, name="password_reset_confirm"),
    path("reset/complete/", views.password_reset_complete, name="password_reset_complete"),

    # Camera
    path("camera/", views.camera, name="camera"),

    # Stories
    path("stories/", views.stories_list, name="stories"),
    path("stories/<int:story_id>/", views.story_viewer, name="story_viewer"),
    path("stories/<int:story_id>/reply/", views.story_reply, name="story_reply"),
    path("stories/<int:story_id>/delete/", views.story_delete, name="story_delete"),

    # Chat
    path("chat/", views.chat_list, name="chat_list"),
    path("chat/start/<str:username>/", views.start_conversation, name="start_conversation"),
    path("chat/<int:conversation_id>/", views.conversation_detail, name="conversation_detail"),

    # Friends
    path("friends/", views.friends_page, name="friends"),
    path("friends/request/<str:username>/", views.friend_request_send, name="friend_request_send"),
    path("friends/accept/<int:request_id>/", views.friend_request_accept, name="friend_request_accept"),
    path("friends/decline/<int:request_id>/", views.friend_request_decline, name="friend_request_decline"),
    path("friends/remove/<str:username>/", views.friend_remove, name="friend_remove"),

    # Profile
    path("profile/<str:username>/", views.profile_view, name="profile"),
    path("profile/edit/me/", views.profile_edit, name="profile_edit"),

    # Discover
    path("discover/", views.discover, name="discover"),
    path("posts/<int:post_id>/react/", views.post_react, name="post_react"),
    path("posts/<int:post_id>/comment/", views.post_comment, name="post_comment"),

    # Search
    path("search/", views.search, name="search"),
    path("search/clear/", views.clear_search_history, name="clear_search_history"),

    # Notifications
    path("notifications/", views.notifications_view, name="notifications"),
    path("notifications/read-all/", views.notifications_mark_all_read, name="notifications_mark_all_read"),
    path("notifications/<int:notification_id>/read/", views.notification_mark_read, name="notification_mark_read"),

    # Settings
    path("settings/", views.settings_home, name="settings_home"),
    path("settings/account/", views.settings_account, name="settings_account"),
    path("settings/privacy/", views.settings_privacy, name="settings_privacy"),
    path("settings/notifications/", views.settings_notifications, name="settings_notifications"),
    path("settings/appearance/", views.settings_appearance, name="settings_appearance"),
    path("settings/security/", views.settings_security, name="settings_security"),
    path("settings/security/2fa/", views.settings_toggle_2fa, name="settings_toggle_2fa"),
    path("settings/safety/", views.settings_safety, name="settings_safety"),
    path("settings/safety/block/<str:username>/", views.block_user, name="block_user"),
    path("settings/safety/unblock/<str:username>/", views.unblock_user, name="unblock_user"),
    path("settings/account-management/", views.settings_account_management, name="settings_account_management"),
    path("settings/deactivate/", views.deactivate_account, name="deactivate_account"),
    path("settings/delete/", views.delete_account, name="delete_account"),

    # Reporting
    path("report/<str:target_type>/<int:target_id>/", views.report_content, name="report_content"),

    # Custom staff dashboard (separate from django admin at /django-admin/)
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-dashboard/users/", views.admin_users, name="admin_users"),
    path("admin-dashboard/users/<int:user_id>/suspend/", views.admin_suspend_user, name="admin_suspend_user"),
    path("admin-dashboard/users/<int:user_id>/restore/", views.admin_restore_user, name="admin_restore_user"),
    path("admin-dashboard/reports/", views.admin_reports, name="admin_reports"),
    path("admin-dashboard/reports/<int:report_id>/update/", views.admin_report_update, name="admin_report_update"),
]
