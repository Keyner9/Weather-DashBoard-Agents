from django.urls import include, path

urlpatterns = [
    path("api/", include("apps.weather.api.urls")),
    path("api/", include("apps.agent.urls")),
]
