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
import re  # Add this import at the top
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


# def otp_page(request):
#     return render(request, "registration/otp_verification.html")


def display_otp_page(request):
    """Simple view just to show the OTP form"""
    if "otp_user_id" not in request.session:
        return redirect("login_request")
    return render(request, "registration/verify_otp.html")


def login_request(request):
    if request.user.is_authenticated:
        if hasattr(request.user, "ict_profile"):
            return redirect("dashboard")  # Changed to redirect to ICT dashboard
        elif hasattr(request.user, "staff_profile"):
            return redirect("dashboard")

    if request.method == "POST":
        email = request.POST.get("email").lower()
        print(f"\nLOGIN REQUEST FOR: {email}")

        try:
            user = User.objects.get(email=email)

            # Determine user type
            if hasattr(user, "ict_profile"):
                profile = user.ict_profile
                role = "ICT"
            elif hasattr(user, "staff_profile"):
                profile = user.staff_profile
                role = "Staff"
            else:
                messages.error(request, "Invalid account type.")
                return redirect("login_request")

            # Generate OTP
            otp_code = profile.generate_otp()
            print(f"Generated OTP: {otp_code}")

            # Store in session
            request.session.update(
                {
                    "otp_user_id": user.id,
                    "otp_role": role,
                    "otp_email": email,
                    "otp_created": str(timezone.now()),
                }
            )

            print(f"DEBUG: OTP for {email} would be: {otp_code}")
            messages.success(request, "OTP sent to your email!")
            return redirect("verify_otp")

        except User.DoesNotExist:
            messages.error(request, "No account found with this email.")

    return render(request, "registration/otp_page.html")


# def verify_otp(request):
#     """Handle OTP verification"""
#     # Get session data
#     session_data = {
#         "user_id": request.session.get("otp_user_id"),
#         "role": request.session.get("otp_role"),
#     }

#     if not all(session_data.values()):
#         messages.error(request, "Session expired. Please login again.")
#         return redirect("login_request")

#     try:
#         user = User.objects.get(id=session_data["user_id"])
#         profile = user.ict if session_data["role"] == "ICT" else user.staff_profile

#         if request.method == "POST":
#             otp_entered = request.POST.get("otp", "").strip()

#             if profile.verify_otp(otp_entered):
#                 login(request, user)
#                 # Clear OTP session data
#                 for key in ["otp_user_id", "otp_role", "otp_email", "otp_created"]:
#                     request.session.pop(key, None)
#                 return redirect("dashboard")
#             else:
#                 messages.error(request, "Invalid or expired OTP.")

#     except Exception as e:
#         messages.error(request, "An error occurred. Please try again.")

#     return render(request, "registration/verify_otp.html")

from django.http import JsonResponse


@login_required
def dashboard(request):
    """Dashboard view for both Staff and ICT"""
    user = request.user
    context = {}

    # Get counts for dashboard stats
    total_staff = Staff.objects.count()
    total_ict = ICT.objects.count()

    # Check if user is Staff
    if hasattr(user, "staff_profile"):
        staff = user.staff_profile
        context.update(
            {
                "profile": staff,
                "role": "Staff",
                "full_name": f"{staff.firstname} {staff.lastname}",
                "position": staff.position,
                "department": staff.department,
                "gender": staff.get_gender_display(),
                "stats": {
                    "total_colleagues": total_staff - 1,  # exclude current user
                    "total_ict": total_ict,
                },
            }
        )
    # Check if user is ICT
    elif hasattr(user, "ict_profile"):
        ict = user.ict_profile
        context.update(
            {
                "profile": ict,
                "role": "ICT",
                "full_name": f"{ict.firstname} {ict.lastname}",
                "position": ict.position,
                "gender": ict.get_gender_display(),
                "stats": {
                    "total_staff": total_staff,
                    "total_ict": total_ict - 1,  # exclude current user
                },
            }
        )
    else:
        messages.error(request, "Access restricted to authorized users")
        return redirect("login_request")

    return render(request, "registration/dashboard.html", context)


def RegisterUser(request):
    active_session = Session.objects.filter(status="active").first()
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

            # Validate inputs
            if not all([role, username, fname, lname, email, pass1, pass2]):
                raise ValidationError("All required fields must be filled!")

            # Role-specific validation
            if role == "Staff":
                department_id = request.POST.get("department", "").strip()
                faculty_id = request.POST.get("faculty", "").strip()

                if not department_id or not faculty_id:
                    raise ValidationError(
                        "Department and Faculty are required for Staff"
                    )

                try:
                    department = Department.objects.get(id=department_id)
                    faculty = Faculty.objects.get(id=faculty_id)
                except (Department.DoesNotExist, Faculty.DoesNotExist, ValueError):
                    raise ValidationError("Invalid Department or Faculty selected")
            else:
                department = None
                faculty = None

            # Common validations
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
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    session=active_session,  # Assign active session
                )
                if not verify_email(request, myuser):
                    raise ValidationError("Failed to send verification email")
                messages.success(
                    request, "Account created! Please check your email to verify."
                )
                return redirect("signin")

            elif role == "ICT":
                # Create ICT user
                ict_instance = ICT.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    session=active_session,
                    position=request.POST.get("position", "ICT Staff"),
                )

                # Generate OTP using the created instance
                otp = ict_instance.generate_otp()

                # Store OTP data in session
                request.session["otp_data"] = {
                    "user_id": myuser.id,
                    "otp": otp,
                    "role": role,
                    "attempts": 0,
                    "created_at": str(timezone.now()),
                }

                # Send OTP email
                if not send_otp_email(email, otp):
                    raise ValidationError("Failed to send OTP email")

                messages.info(request, f"OTP sent to {email}")
                return redirect("verify-otp")

            elif role == "Staff":
                staff = Staff.objects.create(
                    user=myuser,
                    firstname=fname,
                    lastname=lname,
                    email=email,
                    department=department,
                    faculty=faculty,
                    position=request.POST.get("position", "Staff Member"),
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
                return redirect("verify-otp")

            else:
                raise ValidationError("Invalid role selected")

        except ValidationError as e:
            messages.error(request, str(e))
            return redirect("signup")
        except Exception as e:
            messages.error(request, f"An error occurred: {str(e)}")
            return redirect("signup")

    # GET request - show form
    departments = Department.objects.all()
    faculties = Faculty.objects.all()

    context = {
        "departments": departments,
        "faculties": faculties,
        "active_session": active_session,
    }
    return render(request, "registration/signup.html", context)


def get_departments(request):
    departments = Department.objects.all().values("id", "name")
    return JsonResponse({"departments": list(departments)})


def get_faculties(request):
    faculties = Faculty.objects.all().values("id", "name")
    return JsonResponse({"faculties": list(faculties)})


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

#             # Handle optional fields
#             department_id = request.POST.get("department", "").strip()
#             department = None
#             if department_id:  # Only try to get department if ID was provided
#                 try:
#                     department = Department.objects.get(id=department_id)
#                 except (Department.DoesNotExist, ValueError):
#                     messages.error(request, "Invalid department selected")
#                     return redirect("signup")

#             # Validate inputs
#             if not all([role, username, fname, lname, email, pass1, pass2]):
#                 raise ValidationError("All required fields must be filled!")

#             if User.objects.filter(username=username).exists():
#                 raise ValidationError("Username already exists!")

#             if User.objects.filter(email=email).exists():
#                 raise ValidationError("Email is already registered!")

#             if len(username) > 20:
#                 raise ValidationError("Username must be under 20 characters")

#             if pass1 != pass2:
#                 raise ValidationError("Passwords don't match!")

#             if not re.match(r"^[a-zA-Z0-9_]+$", username):
#                 raise ValidationError("Username must be alphanumeric")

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
#                 is_active=False,
#             )

#             # Role-specific processing
#             if role == "People":
#                 People.objects.create(
#                     user_id=myuser,
#                     firstname=fname,
#                     lastname=lname,
#                     email=email,
#                 )
#                 if not verify_email(request, myuser):
#                     raise ValidationError("Failed to send verification email")
#                 messages.success(
#                     request, "Account created! Please check your email to verify."
#                 )
#                 return redirect("signin")

#             elif role == "ICT":
#                 ict = ICT.objects.create(
#                     user=myuser,
#                     firstname=fname,
#                     lastname=lname,
#                     email=email,
#                     position="ICT Staff",  # Default position
#                 )
#                 otp = ict.generate_otp()
#                 request.session["otp_data"] = {
#                     "user_id": myuser.id,
#                     "otp": otp,
#                     "role": role,
#                     "attempts": 0,
#                     "created_at": str(timezone.now()),
#                 }
#                 if not send_otp_email(email, otp):
#                     raise ValidationError("Failed to send OTP email")
#                 messages.info(request, f"OTP sent to {email}")
#                 return redirect("otp_verification")

#             elif role == "Staff":
#                 staff = Staff.objects.create(
#                     user=myuser,
#                     firstname=fname,
#                     lastname=lname,
#                     email=email,
#                     department=department,  # This can be None
#                     position="Staff Member",  # Default position
#                 )
#                 otp = staff.generate_otp()
#                 request.session["otp_data"] = {
#                     "user_id": myuser.id,
#                     "otp": otp,
#                     "role": role,
#                     "attempts": 0,
#                     "created_at": str(timezone.now()),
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

#     # Add context for form rendering
#     context = {
#         "departments": Department.objects.all(),
#     }
#     return render(request, "registration/signup.html", context)


def verify_email(request, token):
    """Handle email verification for People accounts"""
    try:
        user = User.objects.get(verification_token=token)
        user.is_active = True
        user.save()

        # Create People profile if not exists
        if not hasattr(user, "people"):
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


def location(request):
    return render(request, "attendance/location.html")


def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout


def verify_otp(request):
    print("\n=== OTP VERIFICATION DEBUG START ===")

    # Get the currently active session
    active_session = Session.objects.filter(status="active").first()
    if not active_session:
        messages.error(
            request, "No active session available. Please contact administrator."
        )
        return redirect("login_request")

    # Get OTP verification session data
    session_data = {
        "user_id": request.session.get("otp_user_id"),
        "role": request.session.get("otp_role"),
        "email": request.session.get("otp_email"),
    }

    # Validate session data exists
    if not all(session_data.values()):
        messages.error(request, "OTP session expired. Please request a new OTP.")
        return redirect("login_request")

    try:
        # Get the user attempting to verify
        user = User.objects.get(id=session_data["user_id"], email=session_data["email"])

        # Determine user type and set appropriate profile and redirect
        if session_data["role"] == "ICT":
            profile = user.ict_profile
            redirect_path = "ict_dashboard"
            backend = "attendanceapp.backends.ICTBackend"
        else:  # Staff
            profile = user.staff_profile
            redirect_path = "dashboard"
            backend = "attendanceapp.backends.StaffICTBackend"

        # Handle POST request (OTP submission)
        if request.method == "POST":
            otp_entered = request.POST.get("otp", "").strip()
            if not otp_entered:
                messages.error(request, "Please enter the OTP code.")
                return render(request, "registration/verify_otp.html")

            # Verify OTP first
            if not profile.verify_otp(otp_entered):
                messages.error(request, "Invalid or expired OTP.")
                return render(request, "registration/verify_otp.html")

            # Then verify session
            if profile.session != active_session:
                messages.error(
                    request,
                    "Your account is not associated with the current active session. "
                    "Please contact administrator.",
                )
                return redirect("login_request")

            # If all checks pass, log the user in
            login(request, user, backend=backend)

            # Set user session data
            request.session.update(
                {
                    "user_id": user.id,
                    "user_role": session_data["role"],
                    "current_session": {
                        "id": active_session.id,
                        "name": active_session.name,
                    },
                    "session_expiry": timezone.now() + timedelta(days=1),
                }
            )

            # Clear OTP session data
            for key in ["otp_user_id", "otp_role", "otp_email", "otp_created"]:
                request.session.pop(key, None)

            print(f"OTP VERIFICATION SUCCESS - REDIRECTING TO {redirect_path.upper()}")
            return redirect(redirect_path)

    except User.DoesNotExist:
        messages.error(request, "User account not found. Please register first.")
        return redirect("signup")
    except Exception as e:
        messages.error(request, f"An error occurred during verification: {str(e)}")
        print(f"OTP VERIFICATION ERROR: {str(e)}")
        return redirect("login_request")

    # GET request - show OTP verification form
    return render(request, "registration/verify_otp.html")


from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils.timezone import make_aware
from datetime import datetime
from .models import AttendanceEvent, Session, Location


@login_required
def create_event(request):
    if request.method == "POST":
        try:
            # Get form data
            name = request.POST.get("event_name")
            description = request.POST.get("description", "").strip()
            location_id = request.POST.get("location")
            start_time_str = request.POST.get("start_time")
            end_time_str = request.POST.get("end_time")

            # Validate required fields
            if not all([name, location_id, start_time_str, end_time_str]):
                missing = []
                if not name:
                    missing.append("Event Name")
                if not location_id:
                    missing.append("Location")
                if not start_time_str:
                    missing.append("Start Time")
                if not end_time_str:
                    missing.append("End Time")
                messages.error(
                    request, f"Missing required fields: {', '.join(missing)}"
                )
                return redirect("create")

            # Convert string times to datetime objects
            try:
                start_time = make_aware(
                    datetime.strptime(start_time_str, "%Y-%m-%dT%H:%M")
                )
                end_time = make_aware(datetime.strptime(end_time_str, "%Y-%m-%dT%H:%M"))

                if end_time <= start_time:
                    messages.error(request, "End time must be after start time")
                    return redirect("create")

            except ValueError as e:
                messages.error(request, f"Invalid date/time format: {str(e)}")
                return redirect("create")

            # Get active session
            active_session = Session.objects.filter(status="active").first()
            if not active_session:
                messages.error(request, "No active session available")
                return redirect("create")

            # Create the event
            event = AttendanceEvent.objects.create(
                name=name,
                description=description,
                location_id=location_id,
                session=active_session,
                creator_user=request.user,
                start_time=start_time,
                end_time=end_time,
                is_active=True,
            )

            # Deactivate other events for this session
            AttendanceEvent.objects.filter(
                session=active_session, is_active=True
            ).exclude(pk=event.pk).update(is_active=False)

            # Show success message and event details
            messages.success(request, f"Event '{event.name}' created successfully!")
            return render(
                request,
                "attendance/create_success.html",
                {"event": event, "locations": Location.objects.all()},
            )

        except Exception as e:
            messages.error(request, f"Error creating event: {str(e)}")
            return redirect("create")

    # GET request - show form
    locations = Location.objects.all()
    return render(request, "attendance/create.html", {"locations": locations})


@login_required
def scan_attendance(request, event_id):
    event = get_object_or_404(AttendanceEvent, pk=event_id)

    if request.method == "POST":
        try:
            barcode = request.POST.get("barcode")
            student = People.objects.get(barcode_id=barcode)

            record, created = AttendanceRecord.objects.get_or_create(
                event=event, user=student.user_id, defaults={"barcode_id": barcode}
            )

            return JsonResponse(
                {
                    "success": True,
                    "name": student.get_full_name(),
                    "department": student.department.name,
                    "faculty": student.faculty.name,
                    "photo_url": student.profile_pic.url if student.profile_pic else "",
                }
            )

        except People.DoesNotExist:
            return JsonResponse(
                {"success": False, "error": "Student not found"}, status=404
            )
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)

    return JsonResponse(
        {"success": False, "error": "Invalid request method"}, status=400
    )


# @login_required
# def ict_dashboard(request):
#     """ICT dashboard view"""
#     # Check if user has ICT profile
#     if not hasattr(request.user, "ict_profile"):
#         messages.error(request, "Access restricted to ICT members")
#         return redirect("login_request")

#     # Get ICT profile
#     ict = request.user.ict_profile

#     # Get counts for dashboard stats
#     total_staff = Staff.objects.count()
#     total_ict = ICT.objects.count()

#     context = {
#         "profile": ict,
#         "role": "ICT",
#         "full_name": f"{ict.firstname} {ict.lastname}",
#         "position": ict.position,
#         "gender": ict.get_gender_display(),
#         "stats": {
#             "total_staff": total_staff,
#             "total_ict": total_ict - 1,  # exclude current user
#         },
#     }
#     return render(request, "dashboard/ict_dashboard.html", context)
