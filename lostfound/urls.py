from django.urls import path

from lostfound import views

app_name = "lostfound"

urlpatterns = [
    path("items", views.item_list, name="list"),
    path("items/new", views.item_create, name="create"),
    path("items/<int:item_id>", views.item_detail, name="detail"),
    path("items/<int:item_id>/edit", views.item_edit, name="edit"),
    path("items/<int:item_id>/status", views.item_status, name="status"),
    path("items/<int:item_id>/claims", views.claim_create, name="claim"),
    path("items/claims/<int:claim_id>/review", views.claim_review, name="claim_review"),
]
