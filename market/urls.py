from django.urls import path

from market import views

app_name = "market"

urlpatterns = [
    path("products", views.product_list, name="list"),
    path("products/new", views.product_create, name="create"),
    path("products/<int:product_id>", views.product_detail, name="detail"),
    path("products/<int:product_id>/edit", views.product_edit, name="edit"),
    path("products/<int:product_id>/status", views.product_status, name="status"),
    path("products/<int:product_id>/messages", views.message_create, name="message"),
    path("products/<int:product_id>/orders", views.order_create, name="order_create"),
    path("orders", views.order_list, name="orders"),
    path("orders/<int:order_id>", views.order_detail, name="order_detail"),
    path("orders/<int:order_id>/action", views.order_action, name="order_action"),
]
