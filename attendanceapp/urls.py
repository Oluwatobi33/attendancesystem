from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from .views import CustomPasswordResetView

urlpatterns = [
    path("", views.index, name="index"),
    # path("bursary_page/", views.bursary_page, name="bursary_page"),
    # path("verify-bursary-otp/", views.VerifyBursaryOTP, name="verify_bursary_otp"),
    # path("login_otp/", views.bursary_login_request, name="login_request"),
    # path("otp_page/", views.dispalyotp, name="otp_verification"),
    path("signup/", views.signup, name="signup"),
    path("register/", views.RegisterUser, name="register"),
    path("signin/", views.signin, name="signin"),
    path("logout/", views.custom_logout, name="logout"),
    path("login/", views.LoginUser, name="login"),
    # path("login_otp/", views.bursary_login_request, name="login_request"),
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
