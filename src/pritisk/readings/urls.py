from django.urls import path

from pritisk.readings import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("data/", views.data, name="data"),
    path("data/export/", views.export_file, name="export"),
    path("data/import/", views.preview_import, name="preview_import"),
    path("data/import/confirm/", views.confirm_import, name="confirm_import"),
]
