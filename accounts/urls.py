from django.urls import path

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("register", views.register, name="register"),
    path("login", views.login_view, name="login"),
    path("logout", views.logout_view, name="logout"),
    path("setup", views.setup, name="setup"),
    path("profile", views.profile, name="profile"),
    path("notifications/<int:notification_id>/read", views.notification_read,
         name="notification_read"),
]
