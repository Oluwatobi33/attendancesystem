from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from .views import CustomPasswordResetView

urlpatterns = [
    path("create/", views.create, name="create"),
    path("create-event/", views.create_event, name="create_event"),  # POST - process form
    path("", views.index, name="index"),
    path("dashboard", views.dashboard, name="dashboard"),
    path("register/", views.RegisterUser, name="register"),
    path("activate/<uidb64>/<token>/", views.activate, name="activate"),
    path("signup/", views.signup, name="signup"),
    # path("get-faculties/", views.get_faculties_view, name="get_faculties"),
    # path("get-departments/", views.get_departments_view, name="get_departments"),
    path("signin/", views.signin, name="signin"),
   
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("otp-page/", views.display_otp_page, name="otp_page"),  # Simple display view
    # path("ict-dashboard/", views.login_request, name="login_request"),
     # Unified login for Staff and ICT
    # path("staff-ict/login/", views.login_request, name="login_request"),
    path("login/", views.login_request, name="login_request"),  # OTP login for staff/ICT
    # path("logout/", views.custom_logout, name="logout"),
     # Logout
    path('logout/', views.logout_view, name='logout'),
    path("location/", views.location, name="location"),
    path("scan-barcode/", views.scan_barcode, name="scan_barcode"),
    # path("people/", views.people, name="people"),
    # path("people/", views.people_list, name="people_list"),
    # path("people/add/", views.add_person, name="person_form"),
    # path("people/<int:pk>/edit/", views.edit_person, name="edit_person"),
    # path("people/<int:pk>/delete/", views.delete_person, name="delete_person"),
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
    # path('admin/create-account/', views.create_staff_ict_account, name='create_staff_ict_account'),
    # path('admin/manage-accounts/', views.manage_accounts, name='manage_accounts'),
]
