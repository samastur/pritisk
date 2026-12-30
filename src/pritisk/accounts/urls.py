from django.contrib.auth.views import LogoutView
from django.urls import path

from pritisk.accounts import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("account/", views.account, name="account"),
    path("account/time-zone/", views.set_time_zone, name="set_time_zone"),
    path("account/login-code/", views.replace_login_code, name="replace_login_code"),
    path("account/tokens/", views.create_token, name="create_token"),
    path("account/tokens/<int:pk>/revoke/", views.revoke_token, name="revoke_token"),
]
