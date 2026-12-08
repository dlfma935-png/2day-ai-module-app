from django.urls import include, path

urlpatterns = [
    path("", include("catalog.urls")),
    path("reservations/", include("reservations.urls")),
]
