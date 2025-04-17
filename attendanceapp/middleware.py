# middleware.py
from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
from .models import *

# class StudentAuthMiddleware:
#     def __init__(self, get_response):
#         self.get_response = get_response

#     def __call__(self, request):
#         response = self.get_response(request)
#         return response

#     def process_view(self, request, view_func, view_args, view_kwargs):
#         if request.user.is_authenticated:
#             # Direct check for matric number
#             has_matric = MatriculationNumber.objects.filter(
#                 candidate__user_id=request.user
#             ).exists()

#             if has_matric:
#                 # Redirect if trying to access applicant URLs
#                 applicant_paths = ['/applicant/', reverse('dashboard')]
#                 if any(request.path.startswith(p) for p in applicant_paths):
#                     return redirect('student_dashboard')


# class StaffAuthMiddleware:
#     def __init__(self, get_response):
#         self.get_response = get_response

#     def __call__(self, request):
#         response = self.get_response(request)
#         return response

#     def process_view(self, request, view_func, view_args, view_kwargs):
#         # Skip for public pages
#         if request.path in [
#             reverse("login_request"),
#             reverse("otp_verification"),
#             reverse("VerifyStaffOTP"),
#             reverse("logout"),
#         ]:
#             return None

#         # Check if trying to access Staff area
#         if request.path.startswith("/Staff/") or request.path.startswith(
#             "/extra-charges/"
#         ):
#             if not request.user.is_authenticated:
#                 request.session["next"] = request.path
#                 return redirect(f"{reverse('login_request')}?next={request.path}")

#             if not hasattr(request.user, "Staff"):
#                 return redirect("home")

#             # Check OTP verification
#             if not request.session.get("otp_verified"):
#                 return redirect("otp_verification")

#         return None
