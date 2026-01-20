from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import User
from django.contrib.auth import get_user_model
from .models import *
from attendanceapp.models import *


class EmailBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None, email=None, **kwargs):
        print(f"=== EmailBackend.authenticate ===")
        print(f"Username parameter: {username}")
        print(f"Email parameter: {email}")
        print(f"Password provided: {'Yes' if password else 'No'}")
        
        UserModel = get_user_model()
        
        # Determine which email to use
        email_to_check = email or username
        
        if not email_to_check or not password:
            print("Missing email/username or password")
            return None
        
        try:
            # Find user by email (case-insensitive)
            user = UserModel.objects.get(email__iexact=email_to_check)
            print(f"User found: {user.username} ({user.email})")
            print(f"User is active: {user.is_active}")
            
            if user.check_password(password):
                print("Password matches!")
                return user
            else:
                print("Password does NOT match")
                return None
                
        except UserModel.DoesNotExist:
            print(f"No user found with email: {email_to_check}")
            # Try to find by username as fallback
            try:
                user = UserModel.objects.get(username=email_to_check)
                print(f"User found by username: {user.username} ({user.email})")
                if user.check_password(password):
                    print("Password matches!")
                    return user
            except UserModel.DoesNotExist:
                print(f"No user found with username: {email_to_check}")
            return None
        except Exception as e:
            print(f"Authentication error: {e}")
            return None

    def get_user(self, user_id):
        UserModel = get_user_model()
        try:
            return UserModel.objects.get(pk=user_id)
        except UserModel.DoesNotExist:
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