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

            if not re.match(r'^[a-zA-Z0-9_]+$', username):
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
                is_active=False
            )

            # Role-specific processing
            if role == "People":
                People.objects.create(
                    user_id=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    gender=gender
                )
                if not send_verification_email(request, myuser):
                    raise ValidationError("Failed to send verification email")
                messages.success(request, "Account created! Please check your email to verify.")
                return redirect("signin")

            elif role == "ICT":
                ict = ICT.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    gender=gender,
                    position=position
                )
                otp = ict.generate_otp()
                request.session['otp_data'] = {
                    'user_id': myuser.id,
                    'otp': otp,
                    'role': role,
                    'attempts': 0,
                    'created_at': str(timezone.now())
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
                    department=department
                )
                otp = staff.generate_otp()
                request.session['otp_data'] = {
                    'user_id': myuser.id,
                    'otp': otp,
                    'role': role,
                    'attempts': 0,
                    'created_at': str(timezone.now())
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
        'gender_choices': Staff.GENDER_CHOICES,
        'position_choices': POSITION_CHOICES,  # Define this if you have specific positions
        'department_choices': DEPARTMENT_CHOICES,  # Define this if you have specific departments
    }
    return render(request, "registration/signup.html", context)

# def RegisterUser(request):
#     if request.method == "POST":
#         try:
#             # Collect form data
#             role = request.POST.get("role")
#             username = request.POST.get("username").strip()
#             fname = request.POST.get("fname").strip()
#             lname = request.POST.get("lname").strip()
#             email = request.POST.get("email").strip().lower()
#             pass1 = request.POST.get("pass1")
#             pass2 = request.POST.get("pass2")

#             # Validate inputs
#             if not all([role, username, fname, lname, email, pass1, pass2]):
#                 raise ValidationError("All fields are required!")

#             if User.objects.filter(username=username).exists():
#                 raise ValidationError("Username already exists!")

#             if User.objects.filter(email=email).exists():
#                 raise ValidationError("Email is already registered!")

#             if len(username) > 20:
#                 raise ValidationError("Username must be under 20 characters")

#             if pass1 != pass2:
#                 raise ValidationError("Passwords don't match!")

#             if not re.match(r'^[a-zA-Z0-9_]+$', username):
#                 raise ValidationError("Username must be alphanumeric (letters, numbers, underscores)")

#             if len(pass1) < 8:
#                 raise ValidationError("Password must be at least 8 characters")

#             try:
#                 validate_email(email)
#             except ValidationError:
#                 raise ValidationError("Invalid email format")

#             # Create user
#             myuser = User.objects.create_user(
#                 username=username,
#                 email=email,
#                 password=pass1,
#                 first_name=fname,
#                 last_name=lname,
#                 is_active=False
#             )

#             # Role-specific processing
#             if role == "People":
#                 People.objects.create(
#                     user_id=myuser,
#                     firstname=fname,
#                     lastname=lname,
#                     email=email
#                 )
#                 if not send_verification_email(request, myuser):
#                     raise ValidationError("Failed to send verification email")
#                 messages.success(request, "Account created! Please check your email to verify.")
#                 return redirect("signin")

#             elif role in ["ICT", "Staff"]:
#                 profile_model = ICT if role == "ICT" else Staff
#                 profile = profile_model.objects.create(
#                     user=myuser,
#                     firstname=fname,
#                     lastname=lname,
#                     email=email
#                 )
                
#                 # Generate and store OTP
#                 otp = profile.generate_otp()
#                 request.session['otp_data'] = {
#                     'user_id': myuser.id,
#                     'otp': otp,
#                     'role': role,
#                     'attempts': 0,
#                     'created_at': str(timezone.now())
#                 }
                
#                 if not send_otp_email(email, otp):
#                     raise ValidationError("Failed to send OTP email")
                
#                 messages.info(request, f"OTP sent to {email}")
#                 return redirect("otp_verification")

#             else:
#                 raise ValidationError("Invalid role selected")

#         except ValidationError as e:
#             messages.error(request, str(e))
#             return redirect("signup")
#         except Exception as e:
#             messages.error(request, f"An error occurred: {str(e)}")
#             return redirect("signup")

#     return render(request, "registration/signup.html")
 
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

def verify_otp(request):
    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        user_id = request.session.get("otp_user_id")
        
        if not user_id:
            messages.error(request, "Session expired. Please submit your email again.")
            return redirect("login_request")

        try:
            user = User.objects.get(id=user_id)
            
            # Check if user is ICT or Staff
            if hasattr(user, 'ict'):
                profile = user.ict
                role = 'ict'
                dashboard = 'ict_dashboard'
            elif hasattr(user, 'staff'):
                profile = user.staff
                role = 'staff'
                dashboard = 'staff_dashboard'
            else:
                messages.error(request, "Invalid account type.")
                return redirect("signup")

            if profile.verify_otp(otp_entered):
                # Log the user in
                login(request, user)
                
                # Set session variables
                request.session[f"{role}_id"] = profile.id
                request.session["otp_verified"] = True
                request.session.set_expiry(10000)  # Session expires in 10000 seconds

                messages.success(request, f"Logged in successfully as {role.capitalize()}.")
                return redirect(dashboard)
            else:
                messages.error(request, "Invalid or expired OTP.")
        except Exception as e:
            messages.error(request, "Something went wrong. Please try again.")
            print(f"Error during OTP verification: {e}")

    return render(request, "registration/otp_verification.html")


def login_request(request):
    """Step 1: User submits email to receive OTP"""
    if request.user.is_authenticated:
        if hasattr(request.user, 'ict'):
            return redirect('ict_dashboard')
        elif hasattr(request.user, 'staff'):
            return redirect('staff_dashboard')

    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)
            
            # Check if user is ICT or Staff
            if hasattr(user, 'ict'):
                profile = user.ict
                role = 'ict'
            elif hasattr(user, 'staff'):
                profile = user.staff
                role = 'staff'
            else:
                messages.error(request, "This email is not registered as Staff or ICT")
                return redirect("login_request")

            # Generate and send OTP
            otp_code = profile.generate_otp()
            if send_otp_email(email, otp_code):
                request.session["otp_user_id"] = user.id
                messages.success(request, "OTP sent to your email.")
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
        return redirect('signin')
    else:
        messages.error(request, "Activation link is invalid!")
        return redirect('signin')


        

def signin(request):
    return render(request, "registration/signin.html")


# def LoginUser(request):
#     if request.method == "POST":
#         email = request.POST.get("email")
#         password = request.POST.get("pass1")
#         role = request.POST.get("role")

#         user = authenticate(request, email=email, password=password)

#         if user is not None:
#             if not user.is_active:
#                 messages.error(
#                     request, "Account is not active. Please verify your email."
#                 )
#                 return redirect("signin")

#             # ✅ Staff Staff Login (OTP Verification)
#             if role == "Staff":
#                 Staff = Staff.objects.filter(user=user).first()
#                 if Staff:
#                     otp = Staff.generate_otp()  # Generate OTP and save
#                     send_otp_email(email, otp)  # Send OTP to email
#                     request.session["otp_email"] = email  # Store email for verification
#                     messages.info(request, "An OTP has been sent to your email.")
#                     return redirect(
#                         "otp_verifcation"
#                     )  # Redirect to OTP verification page
#                 else:
#                     messages.error(request, "Staff profile not found.")
#                     return redirect("signin")

#             # ✅ People Login
#             elif role == "People":
#                 People = People.objects.filter(user_id=user).first()
#                 if People:
#                     request.session["id"] = user.id
#                     request.session["role"] = role
#                     request.session["firstname"] = People.firstname
#                     request.session["lastname"] = People.lastname
#                     request.session["email"] = People.email
#                     request.session["is_created"] = now().isoformat()
#                     request.session.set_expiry(20000)

#                     login(request, user)
#                     messages.success(request, "Logged in successfully as People.")
#                     return redirect("Home")
#                 else:
#                     messages.error(request, "People profile not found.")
#                     return redirect("signin")

#             # ✅ Admission Officer Login
#             elif role == "ICT":
#                 officer = ICT.objects.filter(user_id=user).first()
#                 if officer:
#                     request.session["id"] = user.id
#                     request.session["role"] = role
#                     request.session["firstname"] = officer.firstname
#                     request.session["lastname"] = officer.lastname
#                     request.session["email"] = user.email
#                     request.session["is_created"] = now().isoformat()
#                     request.session.set_expiry(2000)

#                     login(request, user)
#                     messages.success(
#                         request, "Logged in successfully as Admission Officer."
#                     )
#                     return redirect("admission_dashboard")
#                 else:
#                     messages.error(request, "Admission Officer profile not found.")
#                     return redirect("signin")

#             else:
#                 messages.error(request, "Invalid role selected.")
#                 return redirect("signin")

#         else:
#             messages.error(request, "Invalid login credentials.")
#             return redirect("signin")

#     return render(request, "registration/signin.html")

def LoginUser(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("pass1")
        role = request.POST.get("role")

        # First authenticate with EmailBackend
        user = authenticate(request, email=email, password=password, 
                         backend='attendanceapp.backends.EmailBackend')

        if user is None:
            messages.error(request, "Invalid login credentials.")
            return redirect("signin")

        if not user.is_active:
            messages.error(request, "Account not active. Verify your email.")
            return redirect("signin")

        if role == "People":
            # Existing People login flow
            People = People.objects.filter(user_id=user).first()
            if People:
                request.session["id"] = user.id
                request.session["role"] = role
                request.session["firstname"] = People.firstname
                request.session["lastname"] = People.lastname
                request.session["email"] = People.email
                request.session["is_created"] = now().isoformat()
                request.session.set_expiry(20000)

                login(request, user)
                messages.success(request, "Logged in successfully as People.")
                return redirect("Home")
            else:
                messages.error(request, "People profile not found.")
                return redirect("signin")

        elif role == "Staff":
            staff = Staff.objects.filter(user=user).first()
            if staff:
                otp = staff.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_email"] = email
                request.session["role"] = role
                messages.info(request, "An OTP has been sent to your email.")
                return redirect("otp_verification")
            else:
                messages.error(request, "Staff profile not found.")
                return redirect("signin")

        elif role == "ICT":
            ict = ICT.objects.filter(user=user).first()
            if ict:
                otp = ict.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_email"] = email
                request.session["role"] = role
                messages.info(request, "An OTP has been sent to your email.")
                return redirect("otp_verification")
            else:
                messages.error(request, "ICT profile not found.")
                return redirect("signin")

    return render(request, "registration/signin.html")


            
def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout


# # views.py
# def otp_verification(request):
#     """Shared OTP verification page that redirects based on role"""
#     role = request.session.get('role')
#     if role == 'Staff':
#         return verify_staff_otp(request)
#     elif role == 'ICT':
#         return verify_ict_otp(request)
#     else:
#         messages.error(request, "Invalid verification request")
#         return redirect('signin')

def otp_verification(request):
    otp_data = request.session.get('otp_data')
    
    # Check if OTP data exists
    if not otp_data:
        messages.error(request, "OTP session expired or invalid")
        return redirect("signup")
    
    # Check OTP expiration (30 minutes)
    created_at = datetime.fromisoformat(otp_data['created_at'])
    if timezone.now() - created_at > timedelta(minutes=30):
        del request.session['otp_data']
        messages.error(request, "OTP expired. Please register again")
        return redirect("signup")
    
    if request.method == "POST":
        user_otp = request.POST.get("otp", "").strip()
        
        # Increment attempts
        otp_data['attempts'] += 1
        request.session['otp_data'] = otp_data
        
        if otp_data['attempts'] > 3:
            del request.session['otp_data']
            messages.error(request, "Too many attempts. Please register again")
            return redirect("signup")
        
        if user_otp == otp_data['otp']:
            # OTP verified - activate user
            user = User.objects.get(id=otp_data['user_id'])
            user.is_active = True
            user.save()
            
            # Clean up session
            del request.session['otp_data']
            
            # Auto-login
            from django.contrib.auth import login
            login(request, user)
            
            messages.success(request, "Account verified successfully!")
            return redirect(f"{otp_data['role'].lower()}_dashboard")
        else:
            messages.error(request, "Invalid OTP. Please try again")
    
    return render(request, "registration/otp_verification.html")

 
def login_request(request):
    """Step 1: User submits email to receive OTP"""
    if request.user.is_authenticated:
        if hasattr(request.user, 'ict'):
            return redirect('ict_dashboard')
        elif hasattr(request.user, 'staff'):
            return redirect('staff_dashboard')
    
    if request.method == "POST":
        email = request.POST.get("email")
        try:
            user = User.objects.get(email=email)
            
            # Check if user is ICT or Staff
            try:
                ict = ICT.objects.get(user=user)
                role = 'ict'
            except ICT.DoesNotExist:
                try:
                    staff = Staff.objects.get(user=user)
                    role = 'staff'
                except Staff.DoesNotExist:
                    messages.error(request, "This email is not registered as ICT or Staff")
                    return redirect('login_request')
            
            # Generate OTP (6-digit code)
            otp = str(random.randint(100000, 999999))
            request.session['otp'] = otp
            request.session['otp_email'] = email
            request.session['otp_role'] = role
            request.session['otp_attempts'] = 0  # Track OTP attempts
            
            # Send OTP via email
            send_mail(
                'Your OTP Verification Code',
                f'Your OTP code is: {otp}',
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False,
            )
            
            messages.success(request, "OTP sent to your email!")
            return redirect('otp_verification')
            
        except User.DoesNotExist:
            messages.error(request, "No account found with this email.")
    
    return render(request, "registration/login_request.html")


def verify_staff_otp(request):
    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        email = request.session.get("otp_email")

        if not email:
            messages.error(request, "Session expired. Please login again.")
            return redirect("signin")

        try:
            user = User.objects.get(email=email)
            staff = Staff.objects.get(user=user)

            if staff.verify_otp(otp_entered):
                login(request, user, backend="attendanceapp.backends.StaffBackend")
                
                request.session["staff_id"] = staff.id
                request.session["otp_verified"] = True
                request.session.set_expiry(10000)

                messages.success(request, "Logged in successfully as Staff.")
                return redirect("staff_dashboard")  # Change to your staff dashboard URL
            else:
                messages.error(request, "Invalid or expired OTP.")
        except (User.DoesNotExist, Staff.DoesNotExist):
            messages.error(request, "Invalid credentials. Please try again.")

    return render(request, "registration/otp_verification.html", {'role': 'Staff'})

def verify_ict_otp(request):
    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        email = request.session.get("otp_email")

        if not email:
            messages.error(request, "Session expired. Please login again.")
            return redirect("signin")

        try:
            user = User.objects.get(email=email)
            ict = ICT.objects.get(user=user)

            if ict.verify_otp(otp_entered):
                login(request, user, backend="attendanceapp.backends.OtpBackend")
                
                request.session["ict_id"] = ict.id
                request.session["otp_verified"] = True
                request.session.set_expiry(10000)

                messages.success(request, "Logged in successfully as ICT Officer.")
                return redirect("admission_dashboard")
            else:
                messages.error(request, "Invalid or expired OTP.")
        except (User.DoesNotExist, ICT.DoesNotExist):
            messages.error(request, "Invalid credentials. Please try again.")

    return render(request, "registration/otp_verification.html", {'role': 'ICT'})