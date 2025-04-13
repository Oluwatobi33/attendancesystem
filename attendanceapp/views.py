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


def RegisterUser(request):
    if request.method == "POST":
        role = request.POST.get("role")
        username = request.POST.get("username")
        fname = request.POST.get("fname")
        lname = request.POST.get("lname")
        email = request.POST.get("email")
        pass1 = request.POST.get("pass1")
        pass2 = request.POST.get("pass2")

        # Validation checks
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists! Please try another username.")
            return redirect("signup")

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email is already registered!")
            return redirect("signup")

        if len(username) > 20:
            messages.error(request, "Username must be under 20 characters!")
            return redirect("signup")

        if pass1 != pass2:
            messages.error(request, "Passwords didn't match!")
            return redirect("signup")

        if not username.isalnum():
            messages.error(request, "Username must be alphanumeric!")
            return redirect("signup")

        # Create the user
        try:
            myuser = User.objects.create_user(
                username=username,
                email=email,
                password=pass1,
                first_name=fname,
                last_name=lname,
                is_active=False  # All accounts start inactive
            )

            # Create profile based on role
            if role == "People":
                People.objects.create(
                    user_id=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email
                )
                send_verification_email(request, myuser)
                messages.success(request, "Account created! Please check your email to verify.")
                return redirect("signin")

            elif role == "ICT":
                ict = ICT.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email
                )
                otp = ict.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_user_id"] = myuser.id
                messages.info(request, "OTP sent to your email!")
                return redirect("otp_verification")

            elif role == "Staff":
                staff = Staff.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email
                )
                otp = staff.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_user_id"] = myuser.id
                messages.info(request, "OTP sent to your email!")
                return redirect("otp_verification")

            else:
                messages.error(request, "Invalid role selected!")
                return redirect("signup")

        except Exception as e:
            messages.error(request, f"Error creating account: {str(e)}")
            return redirect("signup")

    return render(request, "registration/signup.html")
            
def send_verification_email(request, user):
    try:
        print(f"DEBUG: Attempting to send verification email to {user.email}")  # Debug 1
        
        current_site = get_current_site(request)
        print(f"DEBUG: Current site: {current_site.domain}")  # Debug 2
        
        # Generate token and uid
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        print(f"DEBUG: Generated UID: {uid}, Token: {token}")  # Debug 3
        
        # Render email template
        message = render_to_string('registration/email_verification.html', {
            'user': user,
            'domain': current_site.domain,
            'uid': uid,
            'token': token,
        })
        print(f"DEBUG: Rendered message:\n{message}")  # Debug 4
        
        # Send email
        email = EmailMessage(
            'Activate Your Account',
            message,
            settings.EMAIL_HOST_USER,
            [user.email],
        )
        result = email.send(fail_silently=False)  # Don't fail silently during debug
        print(f"DEBUG: Email send result: {result}")  # Debug 5
        return True
        
    except Exception as e:
        print(f"ERROR in send_verification_email: {str(e)}", exc_info=True)  # Debug 6
        return False
    
from django.utils.http import urlsafe_base64_decode
from django.contrib.auth import get_user_model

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

def send_otp_email(email, otp):
    try:
        subject = "Your OTP Code"
        message = f"Your OTP code is: {otp}\nValid for 30 minutes."
        send_mail(
            subject,
            message,
            settings.EMAIL_HOST_USER,
            [email],
            fail_silently=False,
        )
    except Exception as e:
        print(f"Failed to send OTP email: {e}")
        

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
    """Step 2: User verifies OTP"""
    if not request.session.get('otp_email'):
        return redirect('login_request')
    
    if request.method == "POST":
        user_otp = request.POST.get("otp")
        stored_otp = request.session.get('otp')
        email = request.session.get('otp_email')
        role = request.session.get('otp_role')
        
        # Increment attempts
        attempts = request.session.get('otp_attempts', 0) + 1
        request.session['otp_attempts'] = attempts
        
        if attempts > 3:
            messages.error(request, "Too many attempts. Please request a new OTP.")
            del request.session['otp']
            del request.session['otp_attempts']
            return redirect('login_request')
        
        if user_otp == stored_otp:
            # OTP is correct
            user = User.objects.get(email=email)
            
            # Log the user in
            from django.contrib.auth import login
            login(request, user)
            
            # Clear OTP session data
            del request.session['otp']
            del request.session['otp_email']
            del request.session['otp_role']
            del request.session['otp_attempts']
            
            # Redirect based on role
            if role == 'ict':
                return redirect('ict_dashboard')
            else:
                return redirect('staff_dashboard')
        else:
            messages.error(request, "Invalid OTP. Please try again.")
    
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