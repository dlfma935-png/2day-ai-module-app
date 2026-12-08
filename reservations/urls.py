from django.urls import path

from . import views

app_name = "reservations"

urlpatterns = [
    path("new/", views.reservation_new, name="new"),
]
