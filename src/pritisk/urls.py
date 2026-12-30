from django.contrib import admin
from django.urls import include, path

from pritisk.api import api
from pritisk.core import views as core_views

urlpatterns = [
    path("", include("pritisk.readings.urls")),
    path("", include("pritisk.accounts.urls")),
    path("api/", api.urls),
    path("admin/", admin.site.urls),
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
]
