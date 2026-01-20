from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from .views import CustomPasswordResetView

urlpatterns = [
    path("location/", views.create_event, name="create"),
    path("", views.index, name="index"),
    path("dashboard", views.dashboard, name="dashboard"),
    path("register/", views.RegisterUser, name="register"),
    path("activate/<uidb64>/<token>/", views.activate, name="activate"),
    path("signup/", views.signup, name="signup"),
    path("get-faculties/", views.get_faculties, name="get_faculties"),
    path("get-departments/", views.get_departments, name="get_departments"),
    path("signin/", views.signin, name="signin"),
    # path("staff-ict/login/", views.login_request, name="login_request"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("otp-page/", views.display_otp_page, name="otp_page"),  # Simple display view
    # path("ict-dashboard/", views.login_request, name="login_request"),
     # Unified login for Staff and ICT
    path("staff-ict/login/", views.login_request, name="login_request"),
    path("logout/", views.custom_logout, name="logout"),
    path("location/", views.location, name="location"),
    path("scan-barcode/", views.scan_barcode, name="scan_barcode"),
    path("record-attendance/", views.record_attendance, name="record_attendance"),
     path('attendance/check/', views.attendance_checker, name='attendance_checker'),
     path('student/login/', views.people_login, name='people_login'),
    path('student/logout/', views.people_logout, name='people_logout'),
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
