from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from .views import CustomPasswordResetView

urlpatterns = [
    path("", views.index, name="index"),
    path("/dashbaord", views.dashbaord, name="dashbaord"),
    path("register/", views.RegisterUser, name="register"),
    path("activate/<uidb64>/<token>/", views.activate, name="activate"),
    path("signup/", views.signup, name="signup"),
    path("otp_page/", views.otp_page, name="otp_verification"),
    path("login_otp/", views.login_request, name="login_request"),
    path("signin/", views.signin, name="signin"),
    path("staff-ict/login/", views.login_request, name="login_request"),
    path(
        "verify-otp/", views.verify_otp, name="otp_verification"
    ),  # Changed to verify_otp
    path("ict-dashboard/", views.ict_dashboard, name="ict_dashboard"),
    path("logout/", views.custom_logout, name="logout"),
    # path("login/", views.LoginUser, name="login"),
    path("otp_page/", views.dispalyotp, name="otp_verification"),
    path(
        "password_reset/",
        CustomPasswordResetView.as_view(),  # Using your custom view
        name="password_reset_form",
    ),
    path(
        "password_reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="user_interface/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="user_interface/password_reset_confirm.html"
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="user_interface/password_reset_complete.html"
        ),
        name="password_reset_complete",  # Fixed typo in name
    ),
]
