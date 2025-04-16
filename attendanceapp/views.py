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


from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)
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


logger = logging.getLogger(__name__)


def index(request):
    return render(request, "index.html")


def signup(request):
    return render(request, "registration/signup.html")


def otp_page(request):
    return render(request, "registration/otp_verification.html")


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
    except Exception as e:
        print(f"❌ Failed to send OTP email: {e}")


def staff_page(request):
    # Fetch all school fees
    school_fees = SchoolFee.objects.all()

    # Apply filters if they exist
    session_filter = request.GET.get("session")
    department_filter = request.GET.get("department")
    status_filter = request.GET.get("status")

    if session_filter:
        school_fees = school_fees.filter(session_type=session_filter)
    if department_filter:
        school_fees = school_fees.filter(department=department_filter)
    if status_filter:
        school_fees = school_fees.filter(payment_status=status_filter)

    # Calculate totals for the cards
    total_candidates = school_fees.count()
    total_paid = school_fees.aggregate(total_paid=Sum("total_paid"))["total_paid"] or 0
    total_balance = (
        school_fees.aggregate(total_balance=Sum("balance"))["total_balance"] or 0
    )

    # Calculate session totals for the chart
    session_totals = school_fees.values("session_type__session").annotate(
        total_paid=Sum("total_paid")
    )

    context = {
        "school_fees": school_fees,
        "sessions": Session.objects.all(),
        "departments": Department.objects.all(),
        "session_totals": session_totals,
        "total_candidates": total_candidates,
        "total_paid": total_paid,
        "total_balance": total_balance,
    }
    return render(request, "Staff/Staff_page.html", context)


def VerifyStaffOTP(request):
    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        email = request.session.get("Staff_email")

        if not email:
            messages.error(request, "Session expired. Please submit your email again.")
            return redirect("login_request")

        try:
            user = User.objects.get(email=email)
            Staff = Staff.objects.get(user=user)

            if Staff.verify_otp(otp_entered):
                # Specify the backend explicitly
                from .backends import StaffBackend

                login(request, user, backend="jupebapp.backends.StaffBackend")

                request.session["Staff_id"] = Staff.id
                request.session["otp_verified"] = True
                request.session.set_expiry(10000)

                next_url = request.session.pop("next", None) or "Staff_page"
                messages.success(request, "Logged in successfully as Staff.")
                return redirect(next_url)
            else:
                messages.error(request, "Invalid or expired OTP.")
        except (User.DoesNotExist, Staff.DoesNotExist):
            messages.error(request, "Something went wrong. Please try again.")

    return render(request, "Staff/otp_verification.html")


def dispalyotp(request):
    return render(request, "Staff/otp_verification.html")


def Staff_login_request(request):
    """Step 1: Staff submits email to receive OTP."""
    if request.user.is_authenticated and hasattr(request.user, "Staff"):
        return redirect("Staff_page")

    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)
            Staff = Staff.objects.get(user=user)
            otp_code = Staff.generate_otp()
            send_otp_email(email, otp_code)
            request.session["Staff_email"] = email

            # Store the next URL from GET parameter
            next_url = request.GET.get("next", "Staff_page")
            request.session["next"] = next_url

            messages.success(request, "OTP sent to your email.")
            return redirect("otp_verification")
        except (User.DoesNotExist, Staff.DoesNotExist):
            messages.error(request, "No account found with this email.")
    return render(request, "Staff/login_request.html")


from django.core.exceptions import ValidationError
from django.core.validators import validate_email
import re

import logging

logger = logging.getLogger(__name__)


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
                if not send_verification_email(request, myuser):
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


from django.template.loader import render_to_string
from django.core.mail import EmailMultiAlternatives

import logging

logger = logging.getLogger(__name__)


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


def login_request(request):
    """Handle initial login request and OTP generation"""
    if request.user.is_authenticated:
        if hasattr(request.user, "ict"):
            return redirect("ict_dashboard")
        elif hasattr(request.user, "staff_profile"):
            return redirect("dashboard")

    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)

            # Check user type and get profile
            if hasattr(user, "ict"):
                profile = user.ict
            elif hasattr(user, "staff_profile"):
                profile = user.staff_profile
            else:
                messages.error(request, "This email is not registered as Staff or ICT")
                return redirect("login_request")

            # Generate and send OTP
            otp_code = profile.generate_otp()
            if send_otp_email(email, otp_code):
                request.session["otp_user_id"] = user.id
                request.session.set_expiry(1800)  # 30 minutes expiration
                messages.success(request, "OTP sent to your email!")
                return redirect("otp_verification")
            else:
                messages.error(request, "Failed to send OTP. Please try again.")

        except User.DoesNotExist:
            messages.error(request, "No account found with this email.")

    return render(request, "registration/login_request.html")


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


def dashbaord(request):
    return render(request, "registration/dashbaord.html")


def login_request(request):
    if request.user.is_authenticated:
        if hasattr(request.user, "ict"):
            return redirect("ict_dashboard")
        elif hasattr(request.user, "staff_profile"):
            return redirect("dashboard")

    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)

            if hasattr(user, "ict"):
                profile = user.ict
            elif hasattr(user, "staff_profile"):
                profile = user.staff_profile
            else:
                messages.error(request, "Invalid account type.")
                return redirect("login_request")

            otp_code = profile.generate_otp()
            print(f"Generated OTP: {otp_code}")  # Debug

            if send_otp_email(email, otp_code):
                request.session["otp_user_id"] = user.id
                request.session.set_expiry(1800)  # 30 minutes
                print(f"Session set with user_id: {user.id}")  # Debug
                return redirect("otp_verification")
            else:
                messages.error(request, "Failed to send OTP.")

        except User.DoesNotExist:
            messages.error(request, "Email not found.")

    return render(request, "registration/login_request.html")


def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout


def verify_otp(request):
    print("Verify OTP view called")  # Debug
    user_id = request.session.get("otp_user_id")
    print(f"Session user_id: {user_id}")  # Debug

    if not user_id:
        messages.error(request, "Session expired. Please login again.")
        return redirect("login_request")

    try:
        user = User.objects.get(id=user_id)
        print(f"Found user: {user.email}")  # Debug

        # Determine profile type
        if hasattr(user, "ict"):
            profile = user.ict
            redirect_url = "ict_dashboard"
            print("User is ICT")  # Debug
        elif hasattr(user, "staff_profile"):
            profile = user.staff_profile
            redirect_url = "dashboard"
            print("User is Staff")  # Debug
        else:
            messages.error(request, "Invalid account type.")
            return redirect("login_request")

        if request.method == "POST":
            otp_entered = request.POST.get("otp", "").strip()
            print(f"OTP entered: {otp_entered}")  # Debug
            print(f"Stored OTP: {profile.otp}")  # Debug
            print(f"OTP expiry: {profile.otp_expiry}")  # Debug

            if profile.verify_otp(otp_entered):
                print("OTP verification successful")  # Debug
                login(request, user)
                print(f"User logged in: {request.user.is_authenticated}")  # Debug
                messages.success(request, "Login successful!")
                return redirect(redirect_url)
            else:
                print("OTP verification failed")  # Debug
                messages.error(request, "Invalid or expired OTP.")

    except User.DoesNotExist as e:
        print(f"User not found error: {e}")  # Debug
        messages.error(request, "User not found.")
    except Exception as e:
        print(f"Other error: {e}")  # Debug
        messages.error(request, "An error occurred. Please try again.")

    return render(request, "registration/otp_verification.html")


# views.py
@login_required
def dashboard(request):
    """Staff dashboard"""
    if not hasattr(request.user, "staff_profile"):
        return redirect("login_request")
    return render(request, "dashboard/staff_dashboard.html")


@login_required
def ict_dashboard(request):
    """ICT dashboard"""
    if not hasattr(request.user, "ict_profile"):
        return redirect("login_request")
    return render(request, "dashboard/ict_dashboard.html")
