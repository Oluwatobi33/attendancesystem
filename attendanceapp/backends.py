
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


class StaffBackend(BaseBackend):
    def authenticate(self, request, email=None, otp=None, **kwargs):
        try:
            user = User.objects.get(email=email)
            Staff = Staff.objects.get(user=user)
            if Staff.verify_otp(otp):
                return user
        except (User.DoesNotExist, Staff.DoesNotExist):
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None


# attendanceapp/backends.py
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

User = get_user_model()

class StaffICTBackend(ModelBackend):
    def authenticate(self, request, **kwargs):
        user = super().authenticate(request, **kwargs)
        if user and (hasattr(user, 'staff_profile') or hasattr(user, 'ict')):
            return user
        return None
    
    

class OtpBackend(BaseBackend):
    def authenticate(self, request, otp=None):
        UserModel = get_user_model()
        try:
            # Fetch the Staff record using the entered OTP
            Staff = Staff.objects.get(otp=otp)
            print(f"Staff found: {Staff}")  # Debugging statement

            # Check if the OTP is expired
            if Staff.otp_expiry < now():
                print("OTP has expired.")  # Debugging statement
                return None

            # Retrieve the user associated with the Staff
            user = Staff.user_id
            print(f"User found: {user}")  # Debugging statement

            # Set the backend attribute on the user
            user.backend = f"{self.__module__}.{self.__class__.__name__}"
            return user  # Return the user if the OTP matches

        except Staff.DoesNotExist:
            print("Staff not found for the given OTP.")  # Debugging statement
            return None  # Return None if OTP is invalid or no matching Staff record is found
