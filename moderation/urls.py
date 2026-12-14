from django.urls import path

from moderation import views

app_name = "moderation"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("review", views.review_list, name="review"),
    path("review/<str:target_type>/<int:target_id>", views.review_action, name="review_action"),
    path("reports", views.report_list, name="reports"),
    path("reports/<int:report_id>", views.report_detail, name="report_detail"),
    path("reports/<int:report_id>/action", views.report_action, name="report_action"),
    path("users", views.user_list, name="users"),
    path("users/<int:user_id>/status", views.user_status, name="user_status"),
    path("orders", views.order_list, name="orders"),
    path("reports/new/<str:target_type>/<int:target_id>", views.report_create, name="report_new"),
    path("reports/created/<int:report_id>", views.report_created, name="report_created"),
]
