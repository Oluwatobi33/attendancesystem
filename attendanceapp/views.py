from django.shortcuts import render
from django.contrib import messages
from django.contrib.auth.models import User
from django.conf import settings
from django.contrib.auth import logout as auth_logout

# Create your views here.
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from .models import *
from django.core.mail import EmailMessage, send_mail
from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.urls import reverse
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



logger = logging.getLogger(__name__)


def index(request):
    return render(request, "index.html")


def signup(request):
    return render(request, "registration/signup.html")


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
        # Get form data
        role = request.POST.get("role")
        username = request.POST.get("username")
        fname = request.POST.get("fname")
        lname = request.POST.get("lname")
        email = request.POST.get("email")
        pass1 = request.POST.get("pass1")
        pass2 = request.POST.get("pass2")

        # Validation checks
        errors = False

        # Check username
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists!")
            errors = True

        # Check email
        try:
            validate_email(email)
            if User.objects.filter(email=email).exists():
                messages.error(request, "Email already registered!")
                errors = True
        except ValidationError:
            messages.error(request, "Invalid email format!")
            errors = True

        # Check password
        if pass1 != pass2:
            messages.error(request, "Passwords don't match!")
            errors = True
        elif len(pass1) < 8:
            messages.error(request, "Password must be at least 8 characters!")
            errors = True

        # Check name fields
        if not fname or not lname:
            messages.error(request, "First and last name are required!")
            errors = True

        if errors:
            return render(
                request,
                "register.html",
                {
                    "username": username,
                    "fname": fname,
                    "lname": lname,
                    "email": email,
                },
            )

        # Create user
        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=pass1,
                first_name=fname,
                last_name=lname,
                is_active=False if role == "People" else True,
            )

            # Create profile based on role
            if role == "People":
                People.objects.create(
                    user=user, firstname=fname, lastname=lname, email=email
                )
                send_verification_email(request, user)
                messages.success(
                    request, "Account created! Please check your email to verify."
                )

            elif role == "Staff":
                staff = Staff.objects.create(
                    user=user, firstname=fname, lastname=lname, email=email
                )
                otp = staff.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_user_id"] = user.id
                messages.info(request, "OTP sent to your email!")
                return redirect("otp_verify")

            elif role == "ICT":
                ict = ICT.objects.create(
                    user=user, firstname=fname, lastname=lname, email=email
                )
                otp = ict.generate_otp()
                send_otp_email(email, otp)
                request.session["otp_user_id"] = user.id
                messages.info(request, "OTP sent to your email!")
                return redirect("otp_verify")

            return redirect("login")

        except Exception as e:
            messages.error(request, f"Error creating account: {str(e)}")
            return render(
                request,
                "register.html",
                {
                    "username": username,
                    "fname": fname,
                    "lname": lname,
                    "email": email,
                },
            )

    return render(request, "registration/signup.html")


def send_verification_email(request, user):
    # Implement your email verification logic
    subject = "Verify Your Email"
    message = f"Hello {user.first_name},\n\nPlease verify your email."
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )


def send_otp_email(email, otp):
    subject = "Your OTP Code"
    message = f"Your OTP code is: {otp}\nValid for 30 minutes."
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )


# def RegisterUser(request):
#     if request.method == "POST":
#         role = request.POST.get("role")
#         username = request.POST.get("username")
#         fname = request.POST.get("fname")
#         lname = request.POST.get("lname")
#         email = request.POST.get("email")
#         pass1 = request.POST.get("pass1")
#         pass2 = request.POST.get("pass2")

#         # Check for username and email uniqueness
#         if User.objects.filter(username=username).exists():
#             messages.error(
#                 request, "Username already exists! Please try another username."
#             )
#             return redirect("signup")

#         if User.objects.filter(email=email).exists():
#             messages.error(request, "Email is already registered!")
#             return redirect("signup")

#         if len(username) > 20:
#             messages.error(request, "Username must be under 20 characters!")
#             return redirect("signup")

#         if pass1 != pass2:
#             messages.error(request, "Passwords didn't match!")
#             return redirect("signup")

#         if not username.isalnum():
#             messages.error(request, "Username must be alphanumeric!")
#             return redirect("signup")

#         # Create the user
#         myuser = User.objects.create_user(
#             username=username, email=email, password=pass1
#         )
#         myuser.first_name = fname
#         myuser.last_name = lname
#         myuser.is_active = False  # User is inactive until email verification
#         myuser.save()

#         # Create the People or Company based on role
#         if role == "People":
#             People.objects.create(
#                 user_id=myuser, firstname=fname, lastname=lname, email=email
#             )
#         elif role == "ICT":
#            ICT.objects.create(
#                 user_id=myuser, firstname=fname, lastname=lname, email=email
#             )
#         elif role == "Staff":
#             Staff = Staff.objects.create(
#                 user_id=myuser.id,  # Pass the user's ID, not the User object
#                 firstname=fname,
#                 lastname=lname,
#             )

#             # ✅ Send OTP for Staff users
#             otp_code = Staff.generate_otp()  # Generate OTP code
#             send_otp_email(myuser.email, otp_code)  # Send OTP to email
#             request.session["otp_email"] = (
#                 myuser.email
#             )  # Store email in session for OTP verification
#             return redirect("otp_verification")  # Redirect to OTP verification page
#         else:
#             messages.error(request, "Invalid role selected!")
#             return redirect("signup")

#         # Success message after account creation (only for non-Staff users)
#         if role != "Staff":
#             messages.success(
#                 request,
#                 "Your account has been created successfully! Please check your email to confirm your email address to activate your account.",
#             )

#             # Send a welcome email for all users except Staff
#             subject = "Welcome to Oluwatobi Django Login!"
#             message = f"""
#             Hello {myuser.first_name}!

#             Welcome to Our Payment Portal!

#             Thank you for visiting our website. Please confirm your email address to activate your account.

#             Thank you!
#             """
#             from_email = settings.EMAIL_HOST_USER
#             to_list = [myuser.email]
#             send_mail(subject, message, from_email, to_list, fail_silently=True)

#             # Send Email Verification Link (For Non-Staff Users)
#             current_site = get_current_site(request)
#             email_subject = "Confirm your Email @ Oluwatobi - Django Login!"
#             message2 = render_to_string(
#                 "user_interface/email_verify.html",
#                 {
#                     "name": myuser.first_name,
#                     "domain": current_site.domain,
#                     "uid": urlsafe_base64_encode(force_bytes(myuser.pk)),
#                     "token": default_token_generator.make_token(myuser),
#                 },
#             )
#             email = EmailMessage(email_subject, message2, from_email, [myuser.email])
#             email.send(fail_silently=True)

#         return redirect("signin")  # Always redirect to sign-in page after registration


def signin(request):
    return render(request, "registration/signin.html")


def LoginUser(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("pass1")
        role = request.POST.get("role")

        user = authenticate(request, email=email, password=password)

        if user is not None:
            if not user.is_active:
                messages.error(
                    request, "Account is not active. Please verify your email."
                )
                return redirect("signin")

            # ✅ Staff Staff Login (OTP Verification)
            if role == "Staff":
                Staff = Staff.objects.filter(user=user).first()
                if Staff:
                    otp = Staff.generate_otp()  # Generate OTP and save
                    send_otp_email(email, otp)  # Send OTP to email
                    request.session["otp_email"] = email  # Store email for verification
                    messages.info(request, "An OTP has been sent to your email.")
                    return redirect(
                        "otp_verifcation"
                    )  # Redirect to OTP verification page
                else:
                    messages.error(request, "Staff profile not found.")
                    return redirect("signin")

            # ✅ People Login
            elif role == "People":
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

            # ✅ Admission Officer Login
            elif role == "ICT":
                officer = ICT.objects.filter(user_id=user).first()
                if officer:
                    request.session["id"] = user.id
                    request.session["role"] = role
                    request.session["firstname"] = officer.firstname
                    request.session["lastname"] = officer.lastname
                    request.session["email"] = user.email
                    request.session["is_created"] = now().isoformat()
                    request.session.set_expiry(2000)

                    login(request, user)
                    messages.success(
                        request, "Logged in successfully as Admission Officer."
                    )
                    return redirect("admission_dashboard")
                else:
                    messages.error(request, "Admission Officer profile not found.")
                    return redirect("signin")

            else:
                messages.error(request, "Invalid role selected.")
                return redirect("signin")

        else:
            messages.error(request, "Invalid login credentials.")
            return redirect("signin")

    return render(request, "registration/signin.html")


def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout
