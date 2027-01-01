from django.urls import path

from . import views
from .access import only_with_account

urlpatterns = [
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("worker.js", views.worker, name="worker"),
    path("offline/", views.offline, name="offline"),
    path("app/", views.phone_app, name="phone_app"),
    path("more/", views.more, name="more"),
    path("manage/", views.manage, name="manage"),
    path("language/", views.choose_language, name="choose_language"),
    path("health/", views.health, name="health"),
    path("setup/", views.setup, name="setup_in_browser"),
    path("setup/<str:code>/", views.setup, name="setup"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("login/code/", views.login_code, name="login_code"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("password/", views.forgotten_password, name="forgotten_password"),
    path("join/<str:token>/", views.join, name="join"),
    path(
        "reset/<uidb64>/<token>/",
        views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path("account/", views.account, name="account"),
    path(
        "account/password/",
        only_with_account(views.PasswordChangeView.as_view()),
        name="password_change",
    ),
    path("account/reminder/", views.reminder, name="reminder"),
    path("reminder/off/<uidb64>/<code>/", views.reminder_off, name="reminder_off"),
    path("account/delete/", views.account_delete, name="account_delete"),
    path("household/", views.household_edit, name="household_edit"),
    path("household/login/", views.open_access, name="open_access"),
    path("home-assistant/", views.access_keys, name="access_keys"),
    path("home-assistant/<int:pk>/delete/", views.access_key_delete, name="access_key_delete"),
    path("invitations/new/", views.invite, name="invite"),
    path("invitations/<int:pk>/revoke/", views.invitation_revoke, name="invitation_revoke"),
    path("members/<int:pk>/", views.member, name="member"),
    path("members/<int:pk>/reset-link/", views.member_reset_link, name="member_reset_link"),
    path("members/<int:pk>/remove/", views.member_remove, name="member_remove"),
]
