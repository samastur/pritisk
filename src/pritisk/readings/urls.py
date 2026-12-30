from django.urls import path

from pritisk.readings import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
]
