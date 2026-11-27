from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("cities/", views.cities, name="cities"),
    path("weather/", views.weather_list, name="weather-list"),
    path("weather/export.csv", views.weather_export, name="weather-export"),
    path("weather/refresh/", views.weather_refresh, name="weather-refresh"),
    path("dashboard-data/", views.dashboard_data, name="dashboard-data"),
]
