from django.shortcuts import render
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import logout as auth_logout

# Create your views here.
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from .models import *
from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.urls import reverse
import logging
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from .models import People, Staff, ICT
from django.core.mail import send_mail
from django.conf import settings
from django.core.mail import EmailMessage
from django.db import IntegrityError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.template.loader import render_to_string
from django.core.mail import EmailMultiAlternatives

import logging

logger = logging.getLogger(__name__)
from django.utils import timezone
from datetime import timedelta
import logging


from django.contrib.auth.views import (
    PasswordResetView,
    PasswordResetDoneView,
    PasswordResetConfirmView,
    PasswordResetCompleteView,
)


class CustomPasswordResetView(PasswordResetView):
    template_name = "registration/password_reset_form.html"
    email_template_name = "registration/password_reset_email.html"
    subject_template_name = "registration/password_reset_subject.txt"

    def form_valid(self, form):
        email = form.cleaned_data["email"]
        user = User.objects.filter(email=email).first()

        if not user:
            messages.error(self.request, "No user found with this email address.")
            return self.render_to_response(self.get_context_data(form=form))

        # Add any role-specific checks here if needed
        return super().form_valid(form)



def index(request):
    return render(request, "index.html")


def signup(request):
    return render(request, "registration/signup.html")


def otp_page(request):
    return render(request, "registration/otp_verification.html")


def display_otp_page(request):
    """Simple view just to show the OTP form"""
    if 'otp_user_id' not in request.session:
        return redirect('login_request')
    return render(request, "registration/verify_otp.html")


def login_request(request):
    """Handle login requests and OTP generation"""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == "POST":
        email = request.POST.get("email").lower()
        try:
            user = User.objects.get(email=email)
            
            # Determine user type
            if hasattr(user, 'ict'):
                profile = user.ict
                role = "ICT"
            elif hasattr(user, 'staff_profile'):
                profile = user.staff_profile
                role = "Staff"
            else:
                messages.error(request, "Invalid account type.")
                return redirect('login_request')

            # Generate and send OTP
            otp_code = profile.generate_otp()
            if send_otp_email(email, otp_code):
                # Store session data
                request.session.update({
                    'otp_user_id': user.id,
                    'otp_role': role,
                    'otp_email': email,
                    'otp_created': str(timezone.now())
                })
                request.session.save()
                return redirect('verify_otp')
            else:
                messages.error(request, "Failed to send OTP.")
                
        except User.DoesNotExist:
            messages.error(request, "No account found with this email.")

    return render(request, "registration/otp_page.html")



def verify_otp(request):
    """Handle OTP verification"""
    # Get session data
    session_data = {
        'user_id': request.session.get('otp_user_id'),
        'role': request.session.get('otp_role')
    }
    
    if not all(session_data.values()):
        messages.error(request, "Session expired. Please login again.")
        return redirect('login_request')

    try:
        user = User.objects.get(id=session_data['user_id'])
        profile = user.ict if session_data['role'] == "ICT" else user.staff_profile

        if request.method == "POST":
            otp_entered = request.POST.get('otp', '').strip()
            
            if profile.verify_otp(otp_entered):
                login(request, user)
                # Clear OTP session data
                for key in ['otp_user_id', 'otp_role', 'otp_email', 'otp_created']:
                    request.session.pop(key, None)
                return redirect('dashboard')
            else:
                messages.error(request, "Invalid or expired OTP.")
                
    except Exception as e:
        messages.error(request, "An error occurred. Please try again.")

    return render(request, "registration/verify_otp.html")


def dashboard(request):
    """Dashboard view"""
    if not request.user.is_authenticated:
        return redirect('login_request')
    return render(request, "dashboard/dashboard.html")


def RegisterUser(request):
    if request.method == "POST":
        try:
            # Collect form data
            role = request.POST.get("role")
            username = request.POST.get("username").strip()
            fname = request.POST.get("fname").strip()
            lname = request.POST.get("lname").strip()
            email = request.POST.get("email").strip().lower()
            pass1 = request.POST.get("pass1")
            pass2 = request.POST.get("pass2")
            gender = request.POST.get("gender", None)
            position = request.POST.get("position", "")

            # Validate inputs
            if not all([role, username, fname, lname, email, pass1, pass2]):
                raise ValidationError("All required fields must be filled!")

            if User.objects.filter(username=username).exists():
                raise ValidationError("Username already exists!")

            if User.objects.filter(email=email).exists():
                raise ValidationError("Email is already registered!")

            if len(username) > 20:
                raise ValidationError("Username must be under 20 characters")

            if pass1 != pass2:
                raise ValidationError("Passwords don't match!")

            if not re.match(r"^[a-zA-Z0-9_]+$", username):
                raise ValidationError("Username must be alphanumeric")

            if len(pass1) < 8:
                raise ValidationError("Password must be at least 8 characters")

            try:
                validate_email(email)
            except ValidationError:
                raise ValidationError("Invalid email format")

            # Create user
            myuser = User.objects.create_user(
                username=username,
                email=email,
                password=pass1,
                first_name=fname,
                last_name=lname,
                is_active=False,
            )

            # Role-specific processing
            if role == "People":
                People.objects.create(
                    user_id=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    gender=gender,
                )
                if not verify_email(request, myuser):
                    raise ValidationError("Failed to send verification email")
                messages.success(
                    request, "Account created! Please check your email to verify."
                )
                return redirect("signin")

            elif role == "ICT":
                ict = ICT.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    gender=gender,
                    position=position,
                )
                otp = ict.generate_otp()
                request.session["otp_data"] = {
                    "user_id": myuser.id,
                    "otp": otp,
                    "role": role,
                    "attempts": 0,
                    "created_at": str(timezone.now()),
                }
                if not send_otp_email(email, otp):
                    raise ValidationError("Failed to send OTP email")
                messages.info(request, f"OTP sent to {email}")
                return redirect("otp_verification")

            elif role == "Staff":
                department = request.POST.get("department", "")
                staff = Staff.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    gender=gender,
                    position=position,
                    department=department,
                )
                otp = staff.generate_otp()
                request.session["otp_data"] = {
                    "user_id": myuser.id,
                    "otp": otp,
                    "role": role,
                    "attempts": 0,
                    "created_at": str(timezone.now()),
                }
                if not send_otp_email(email, otp):
                    raise ValidationError("Failed to send OTP email")
                messages.info(request, f"OTP sent to {email}")
                return redirect("otp_verification")

            else:
                raise ValidationError("Invalid role selected")

        except ValidationError as e:
            messages.error(request, str(e))
            return redirect("signup")
        except Exception as e:
            messages.error(request, f"An error occurred: {str(e)}")
            return redirect("signup")

    # Add context for form rendering
    context = {
        "gender_choices": Staff.GENDER_CHOICES,
        "position_choices": POSITION_CHOICES,  # Define this if you have specific positions
        "department_choices": DEPARTMENT_CHOICES,  # Define this if you have specific departments
    }
    return render(request, "registration/signup.html", context)


def verify_email(request, token):
    """Handle email verification for People accounts"""
    try:
        user = User.objects.get(verification_token=token)
        user.is_active = True
        user.save()
        
        # Create People profile if not exists
        if not hasattr(user, 'people'):
            People.objects.create(user=user, email=user.email)
        
        login(request, user)
        request.session["user_role"] = "People"
        messages.success(request, "Email verified successfully!")
        return redirect("dashboard")
    
    except User.DoesNotExist:
        messages.error(request, "Invalid verification link")
        return redirect("login_request")



def send_otp_email(email, otp_code):
    subject = "Your OTP Code for Verification"
    message = f"""
    Hello,

    Your One-Time Password (OTP) for verifying your account is:

    🔐 {otp_code}

    This OTP will expire in 30 minutes.

    If you did not request this, please ignore this email. 

    Best regards,  
    Your Website Team
    """
    from_email = settings.EMAIL_HOST_USER
    recipient_list = [email]

    try:
        send_mail(subject, message, from_email, recipient_list, fail_silently=False)
        print(f"✅ OTP email sent successfully to {email}")
        return True
    except Exception as e:
        print(f"❌ Failed to send OTP email: {e}")
        return False


def activate(request, uidb64, token):
    User = get_user_model()
    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, "Your account has been activated!")
        return redirect("signin")
    else:
        messages.error(request, "Activation link is invalid!")
        return redirect("signin")



def signin(request):
    return render(request, "registration/signin.html")



def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout


def verify_otp(request):
    print("\n=== OTP VERIFICATION DEBUG START ===")
    print(f"Current session: {dict(request.session)}")
    
    # Get all session data at once
    session_data = {
        'user_id': request.session.get('otp_user_id'),
        'role': request.session.get('otp_role'),
        'email': request.session.get('otp_email'),
        'created': request.session.get('otp_created')
    }
    print(f"Session data extracted: {session_data}")
    
    if not all(session_data.values()):
        print("ERROR: Missing session data")
        messages.error(request, "Session expired. Please login again.")
        return redirect('login_request')

    try:
        user = User.objects.get(id=session_data['user_id'])
        print(f"User found: {user.email}")
        
        # Get profile
        profile = user.ict if session_data['role'] == "ICT" else user.staff_profile
        print(f"Profile type: {type(profile)}")
        
        if request.method == "POST":
            otp_entered = request.POST.get('otp', '').strip()
            print(f"OTP entered: {otp_entered}")
            print(f"Stored OTP: {profile.otp}")
            print(f"OTP expiry: {profile.otp_expiry}")
            
            # Enhanced verification
            if not all([profile.otp, profile.otp_expiry]):
                print("ERROR: No OTP set in profile")
                messages.error(request, "OTP not generated properly.")
            elif timezone.now() > profile.otp_expiry:
                print("ERROR: OTP expired")
                messages.error(request, "OTP has expired.")
            elif profile.otp != otp_entered:
                print("ERROR: OTP mismatch")
                messages.error(request, "Invalid OTP.")
            else:
                print("OTP VERIFIED SUCCESSFULLY")
                
                # Clear OTP data
                profile.otp = None
                profile.otp_expiry = None
                profile.save()
                
                # Login user
                login(request, user)
                
                # Update session
                request.session['user_id'] = user.id
                request.session['user_role'] = session_data['role']
                request.session.save()
                
                # Clear OTP session data
                for key in ['otp_user_id', 'otp_role', 'otp_email', 'otp_created']:
                    if key in request.session:
                        del request.session[key]
                
                messages.success(request, "Login successful!")
                return redirect('dashboard')
    
    except User.DoesNotExist:
        print("ERROR: User not found")
        messages.error(request, "User not found.")
    except Exception as e:
        print(f"ERROR: {str(e)}")
        messages.error(request, "An error occurred. Please try again.")

    return render(request, "registration/otp_verification.html")

@login_required
def ict_dashboard(request):
    """ICT dashboard"""
    if not hasattr(request.user, "ict_profile"):
        return redirect("login_request")
    return render(request, "dashboard/ict_dashboard.html")