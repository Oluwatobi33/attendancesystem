from django.urls import path

from attendanceapp import views_import              # ✅
from . import views
from django.contrib.auth import views as auth_views
from .views import CustomPasswordResetView
from rest_framework.routers import DefaultRouter
from django.urls import path, include
from attendanceapp import api                # ViewSets
from attendanceapp import views_import       # import_people endpoint
router = DefaultRouter()
router.register('people',  api.PeopleViewSet)
router.register('records', api.AttendanceRecordViewSet)
router.register('events',  api.AttendanceEventViewSet)



urlpatterns = [
    # ---------- Public ----------
    path("", views.index, name="index"),
    path('export/people/csv/', views.export_people_csv, name='export_people_csv'),
    path('api/people/import/', views_import.import_people, name='people_import'),

     # ✅ DRF router (must come AFTER the specific path above)
    path('api/', include(router.urls)),
    # ---------- Auth: Staff & ICT (OTP) ----------
    path("login/", views.login_request, name="login_request"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("otp-page/", views.display_otp_page, name="otp_page"),
    path("logout/", views.logout_view, name="logout"),


    # ---------- Auth: Students ----------
    path("student/login/", views.people_login, name="people_login"),
    path("student/logout/", views.people_logout, name="people_logout"),

    # ---------- Auth: Registration / Password reset ----------
    path("signup/", views.signup, name="signup"),
    path("register/", views.RegisterUser, name="register"),
    path("signin/", views.signin, name="signin"),
    path("activate/<uidb64>/<token>/", views.activate, name="activate"),
    path("password_reset/", CustomPasswordResetView.as_view(), name="password_reset_form"),
    path("password_reset/done/", auth_views.PasswordResetDoneView.as_view(
            template_name="user_interface/password_reset_done.html"),
         name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
            template_name="user_interface/password_reset_confirm.html"),
         name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(
            template_name="user_interface/password_reset_complete.html"),
         name="password_reset_complete"),

    # ---------- Student portal ----------
    path("people/", views.people, name="people"),                       # student dashboard
    path("attendance/check/", views.attendance_checker, name="attendance_checker"),

    # ---------- Staff & ICT dashboard ----------
    path("dashboard/", views.dashboard, name="dashboard"),

    # ---------- Staff CRUD on People ----------
    path("people/list/", views.people_list, name="people_list"),
    path("people/add/", views.add_person, name="add_person"),
    path("people/<int:pk>/edit/", views.edit_person, name="edit_person"),
    path("people/<int:pk>/delete/", views.delete_person, name="delete_person"),

    # ---------- Events & attendance ----------
    path("create/", views.create, name="create"),
    path("create-event/", views.create_event, name="create_event"),
    path("location/", views.location, name="location"),
    path("scan-barcode/", views.scan_barcode, name="scan_barcode"),
    path("record-attendance/", views.record_attendance, name="record_attendance"),

    # ---------- API ----------
    # attendanceapp/urls.py
    path("api/current-event/", views.get_current_event, name="api_current_event"),
    path("api/token/", views.api_login, name="api_token"),
    path("api/search-people/", views.api_search_people, name="api_search_people"),
]



router = DefaultRouter()
router.register(r"api/events",  api.AttendanceEventViewSet,  basename="api-events")
router.register(r"api/records", api.AttendanceRecordViewSet, basename="api-records")
router.register(r"api/people",  api.PeopleViewSet,           basename="api-people")
urlpatterns += router.urls
