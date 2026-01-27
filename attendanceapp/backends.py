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


User = get_user_model()


class OTPBackend(BaseBackend):
    """
    Backend for authenticating users after OTP verification
    """
    def authenticate(self, request, user_id=None, role=None, **kwargs):
        """
        Authenticate a user who has already verified OTP
        This is called after OTP verification succeeds
        """
        print(f"\n=== OTPBackend.authenticate ===")
        print(f"User ID: {user_id}, Role: {role}")
        
        if not user_id or not role:
            return None
        
        try:
            user = User.objects.get(id=user_id)
            
            # Verify user has the appropriate profile
            if role == 'staff' and hasattr(user, 'staff_profile'):
                print(f"Staff user authenticated via OTP: {user.email}")
                return user
            elif role == 'ict' and hasattr(user, 'ict_profile'):
                print(f"ICT user authenticated via OTP: {user.email}")
                return user
            else:
                print(f"User {user.email} doesn't have required profile for role {role}")
                return None
                
        except User.DoesNotExist:
            print(f"User with ID {user_id} not found")
            return None
    
    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
    """
    Backend for authenticating users with OTP after email verification
    """
    def authenticate(self, request, user_id=None, role=None, **kwargs):
        """
        Authenticate a user who has already verified OTP
        """
        print(f"\n=== OTPBackend.authenticate ===")
        print(f"User ID: {user_id}, Role: {role}")
        
        if not user_id:
            return None
        
        try:
            user = User.objects.get(id=user_id)
            
            # Verify user has the appropriate profile
            if role == 'staff' and hasattr(user, 'staff_profile'):
                print(f"Staff user authenticated: {user.email}")
                return user
            elif role == 'ict' and hasattr(user, 'ict_profile'):
                print(f"ICT user authenticated: {user.email}")
                return user
            else:
                print(f"User {user.email} doesn't have required profile for role {role}")
                return None
                
        except User.DoesNotExist:
            print(f"User with ID {user_id} not found")
            return None
    
    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None