from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import User
from django.contrib.auth import get_user_model
from .models import *
from attendanceapp.models import *


class EmailBackend(BaseBackend):
    def authenticate(self, request, email=None, password=None, **kwargs):
        print(f"Attempting authentication for email: {email}")  # Debug
        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(email=email)
            print(f"User found: {user}")  # Debug
            if user.check_password(password):
                print("Password matches!")  # Debug
                return user
            print("Password doesn't match")  # Debug
        except UserModel.DoesNotExist:
            print("User not found")  # Debug
        return None



# class StaffBackend(BaseBackend):
#     def authenticate(self, request, email=None, otp=None, **kwargs):
#         try:
#             user = User.objects.get(email=email)
#             Staff = Staff.objects.get(user=user)
#             if Staff.verify_otp(otp):
#                 return user
#         except (User.DoesNotExist, Staff.DoesNotExist):
#             return None

#     def get_user(self, user_id):
#         try:
#             return User.objects.get(pk=user_id)
#         except User.DoesNotExist:
#             return None


# attendanceapp/backends.py
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

User = get_user_model()


class StaffICTBackend(ModelBackend):
    def authenticate(self, request, **kwargs):
        user = super().authenticate(request, **kwargs)
        if user and (hasattr(user, "staff_profile") or hasattr(user, "ict")):
            return user
        return None

    def get_user(self, user_id):
        try:
            user = User.objects.get(pk=user_id)
            if hasattr(user, "staff_profile") or hasattr(user, "ict"):
                return user
            return None
        except User.DoesNotExist:
            return None


class ICTBackend(BaseBackend):
    def authenticate(self, request, otp=None, **kwargs):
        UserModel = get_user_model()
        try:
            # Try to find matching profile
            try:
                profile = ICT.objects.get(otp=otp)
            except ICT.DoesNotExist:
                try:
                    profile = Staff.objects.get(otp=otp)
                except Staff.DoesNotExist:
                    return None

            # Verify OTP is valid and not expired
            if not profile.verify_otp(otp):
                return None

            # Get user and set backend path
            user = profile.user
            user.backend = f"{self.__module__}.{self.__class__.__name__}"
            return user

        except Exception as e:
            print(f"Authentication error: {str(e)}")
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None