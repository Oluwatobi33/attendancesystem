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
from django.db import transaction
logger = logging.getLogger(__name__)
from django.utils import timezone
from datetime import timedelta
import logging

from .models import People, AttendanceRecord, Session
from django.utils import timezone
from datetime import timedelta, datetime


from django.utils.timezone import make_aware
from datetime import datetime
from .models import AttendanceEvent, Session, Location
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils import timezone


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


@login_required
def index(request):
    # Get active session
    active_session = Session.objects.filter(status="active").first()

    # Get active event (either from session or query)
    event = None
    if "recently_created_event" in request.session:
        event = (
            AttendanceEvent.objects.filter(id=request.session["recently_created_event"])
            .select_related("session", "location")
            .first()
        )
        del request.session["recently_created_event"]
    elif active_session:
        event = (
            AttendanceEvent.objects.filter(session=active_session, is_active=True)
            .select_related("session", "location")
            .first()
        )

    context = {
        "session": active_session,
        "event": event,
    }
    return render(request, "index.html", context)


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
        print("\n=== REGISTRATION START ===")
        
        # ===== GET FORM DATA =====
        role = request.POST.get("role", "").strip()
        username = request.POST.get("username", "").strip()
        fname = request.POST.get("fname", "").strip()
        lname = request.POST.get("lname", "").strip()
        email = request.POST.get("email", "").strip().lower()
        pass1 = request.POST.get("pass1", "")
        pass2 = request.POST.get("pass2", "")
        profile_pic = request.FILES.get("profile_pic")
        
        # Role-specific fields
        barcode_id = request.POST.get("barcode_id", "").strip()
        phone = request.POST.get("phone", "").strip()
        gender = request.POST.get("gender", "").strip()
        faculty_id = request.POST.get("faculty", "").strip()
        department_id = request.POST.get("department", "").strip()
        position = request.POST.get("position", "").strip()
        
        print(f"Role: {role}, Barcode: {barcode_id}")
        
        errors = {}
        
        # ===== COMMON VALIDATION =====
        if not all([role, username, fname, lname, email, pass1, pass2]):
            errors["general"] = "All required fields must be filled!"
        
        if User.objects.filter(username=username).exists():
            errors["username"] = "Username already exists!"
        
        if User.objects.filter(email=email).exists():
            errors["email"] = "Email is already registered!"
        
        if pass1 != pass2:
            errors["password"] = "Passwords don't match!"
        elif len(pass1) < 8:
            errors["password"] = "Password must be at least 8 characters!"
        
        # ===== ROLE-SPECIFIC VALIDATION =====
        selected_faculty = None
        selected_department = None
        
        if role == "People":
            # Barcode validation for People
            if not barcode_id:
                errors["barcode_id"] = "Barcode ID is required for People!"
            elif People.objects.filter(barcode_id=barcode_id).exists():
                errors["barcode_id"] = "Barcode ID already in use!"
            
            if not phone:
                errors["phone"] = "Phone number is required!"
            
            if not gender:
                errors["gender"] = "Gender is required!"
            
            if not faculty_id:
                errors["faculty"] = "Faculty is required!"
            else:
                try:
                    selected_faculty = Faculty.objects.get(id=faculty_id)
                except (Faculty.DoesNotExist, ValueError):
                    errors["faculty"] = "Invalid faculty selected!"
            
            if not department_id:
                errors["department"] = "Department is required!"
            else:
                try:
                    selected_department = Department.objects.get(id=department_id)
                except (Department.DoesNotExist, ValueError):
                    errors["department"] = "Invalid department selected!"
        
        elif role in ["Staff", "ICT"]:
            if not faculty_id:
                errors["faculty"] = "Faculty is required!"
            else:
                try:
                    selected_faculty = Faculty.objects.get(id=faculty_id)
                except (Faculty.DoesNotExist, ValueError):
                    errors["faculty"] = "Invalid faculty selected!"
            
            if not department_id:
                errors["department"] = "Department is required!"
            else:
                try:
                    selected_department = Department.objects.get(id=department_id)
                except (Department.DoesNotExist, ValueError):
                    errors["department"] = "Invalid department selected!"
            
            if not position:
                errors["position"] = "Position is required!"
        
        # ===== PROCESS REGISTRATION IF NO ERRORS =====
        if not errors:
            try:
                with transaction.atomic():
                    # Create User
                    print("Creating user...")
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=pass1,
                        first_name=fname,
                        last_name=lname,
                        is_active=True  # Set to True for immediate login
                    )
                    print(f"User created: {user.id} - {user.username}")
                    
                    # ===== CREATE ROLE PROFILE =====
                    if role == "People":
                        print("Creating People profile with barcode...")
                        
                        # Generate barcode if not provided (optional)
                        if not barcode_id:
                            # Auto-generate barcode: PPL-{random_number}
                            barcode_id = f"PPL-{random.randint(10000, 99999)}"
                            while People.objects.filter(barcode_id=barcode_id).exists():
                                barcode_id = f"PPL-{random.randint(10000, 99999)}"
                        
                        # Create People object
                        people = People.objects.create(
                            user=user,
                            barcode_id=barcode_id,
                            firstname=fname,
                            lastname=lname,
                            email=email,
                            phone=phone,
                            gender=gender,
                            faculty=selected_faculty,
                            department=selected_department,
                            session=active_session,
                            profile_pic=profile_pic,
                            address=request.POST.get("address", "Not provided"),
                            country=request.POST.get("country", "Nigeria"),
                            city=request.POST.get("city", "Lagos"),
                            state=request.POST.get("state", "Lagos"),
                            dob=request.POST.get("dob") or None,
                            sponsor_name=request.POST.get("sponsor_name", ""),
                            sponsor_phone1=request.POST.get("sponsor_phone1", ""),
                            sponsor_phone2=request.POST.get("sponsor_phone2", ""),
                            sponsor_address=request.POST.get("sponsor_address", ""),
                            is_active=True
                        )
                        
                        print(f"People profile created: ID={people.id}, Barcode={people.barcode_id}")
                        
                        # Auto-login
                        from django.contrib.auth import login, authenticate
                        auth_user = authenticate(username=username, password=pass1)
                        if auth_user:
                            login(request, auth_user)
                            messages.success(request, f"Welcome {fname}! Registration successful.")
                            messages.info(request, f"Your Barcode ID: <strong>{barcode_id}</strong> - Save this for attendance.")
                            return redirect("attendance_checker")
                    
                    elif role == "Staff":
                        print("Creating Staff profile...")
                        staff = Staff.objects.create(
                            user=user,
                            firstname=fname,
                            lastname=lname,
                            email=email,
                            faculty=selected_faculty,
                            department=selected_department,
                            position=position,
                            gender=gender or "Not specified",
                            phone=phone or "",
                            session=active_session,
                            is_teaching=request.POST.get("is_teaching", "off") == "on"
                        )
                        
                        # Generate OTP for staff
                        otp = staff.generate_otp_code()
                        print(f"Staff OTP: {otp}")
                        
                        # Store OTP data in session
                        request.session['otp_email'] = email
                        request.session['otp_user_id'] = user.id
                        request.session['otp_role'] = 'staff'
                        
                        messages.success(request, "Staff account created! OTP sent to your email.")
                        return redirect("verify_otp")
                    
                    elif role == "ICT":
                        print("Creating ICT profile...")
                        ict = ICT.objects.create(
                            user=user,
                            firstname=fname,
                            lastname=lname,
                            email=email,
                            position=position,
                            gender=gender,
                            phone=phone or "",
                            session=active_session
                        )
                        
                        # Generate OTP for ICT
                        otp = ict.generate_otp_code()
                        print(f"ICT OTP: {otp}")
                        
                        # Store OTP data in session
                        request.session['otp_email'] = email
                        request.session['otp_user_id'] = user.id
                        request.session['otp_role'] = 'ict'
                        
                        messages.success(request, "ICT account created! OTP sent to your email.")
                        return redirect("verify_otp")
                    
            except Exception as e:
                print(f"Registration error: {str(e)}")
                errors["general"] = f"Registration failed: {str(e)}"
                messages.error(request, f"Registration failed: {str(e)}")
        
        else:
            # Display errors
            for field, error in errors.items():
                messages.error(request, f"{error}")
    
    # GET request - prepare context
    context = {
        "departments": Department.objects.all(),
        "faculties": Faculty.objects.all(),
        "active_session": active_session,
        "sessions": Session.objects.all(),
    }
    
    return render(request, "registration/signup.html", context)


@login_required
def attendance_checker(request):
    """Display attendance records for logged in student"""
    print(f"\n=== ATTENDANCE CHECKER ACCESSED ===")
    print(f"User: {request.user.username}")
    
    # Check if user has People profile
    try:
        person = People.objects.select_related('faculty', 'department', 'session').get(user=request.user)
        print(f"Student found: {person.get_full_name()}")
    except People.DoesNotExist:
        messages.error(request, "Access denied. Student accounts only.")
        return redirect('people_logout')
    
    # Get filter parameters
    filter_type = request.GET.get('filter', 'all')  # all, today, week, month, session
    session_id = request.GET.get('session', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset
    attendance_records = AttendanceRecord.objects.filter(
        user=request.user
    ).select_related('event', 'event__location').order_by('-time_in')
    
    # Apply filters
    if filter_type == 'today':
        today = timezone.now().date()
        attendance_records = attendance_records.filter(time_in__date=today)
    elif filter_type == 'week':
        week_ago = timezone.now() - timedelta(days=7)
        attendance_records = attendance_records.filter(time_in__gte=week_ago)
    elif filter_type == 'month':
        month_ago = timezone.now() - timedelta(days=30)
        attendance_records = attendance_records.filter(time_in__gte=month_ago)
    elif filter_type == 'session' and session_id:
        try:
            session = Session.objects.get(id=session_id)
            attendance_records = attendance_records.filter(time_in__date__range=[session.start_date, session.end_date])
        except Session.DoesNotExist:
            pass
    
    # Date range filter
    if date_from and date_to:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            attendance_records = attendance_records.filter(
                time_in__date__range=[from_date, to_date]
            )
        except ValueError:
            pass
    
    # Calculate statistics
    total_records = attendance_records.count()
    completed_sessions = attendance_records.filter(time_out__isnull=False).count()
    pending_sessions = attendance_records.filter(time_out__isnull=True).count()
    
    # Calculate attendance rate
    attendance_rate = 0
    if total_records > 0:
        attendance_rate = (completed_sessions / total_records) * 100
    
    # Get recent attendance (last 10)
    recent_attendance = attendance_records[:10]
    
    # Get all sessions for filter dropdown
    all_sessions = Session.objects.all().order_by('-session')
    
    # Get current session attendance
    current_session = person.session
    session_attendance = None
    if current_session:
        session_attendance = attendance_records.filter(
            time_in__date__range=[current_session.start_date, current_session.end_date]
        ) if hasattr(current_session, 'start_date') else attendance_records
    
    context = {
        'person': person,
        'attendance_records': attendance_records,
        'recent_attendance': recent_attendance,
        'session_attendance': session_attendance,
        'current_session': current_session,
        'all_sessions': all_sessions,
        'stats': {
            'total': total_records,
            'completed': completed_sessions,
            'pending': pending_sessions,
            'attendance_rate': round(attendance_rate, 1),
        },
        'filters': {
            'type': filter_type,
            'session_id': session_id,
            'date_from': date_from,
            'date_to': date_to,
        },
        'now': timezone.now(),
    }
    
    return render(request, 'attendance/attendance_checker.html', context)

def people_login(request):
    """Login view specifically for Students (People)"""
    if request.user.is_authenticated:
        # Check if user is a student
        if hasattr(request.user, 'people_profile'):
            return redirect('attendance_checker')
        else:
            messages.warning(request, "This login is for students only.")
            return redirect('logout')
    
    if request.method == 'POST':
        email = request.POST.get('email', '').lower().strip()
        password = request.POST.get('password', '')
        
        print(f"\n=== STUDENT LOGIN ATTEMPT ===")
        print(f"Email: {email}")
        
        if not email or not password:
            messages.error(request, "Email and password are required.")
            return render(request, 'attendance/people_login.html')
        
        # Authenticate user
        user = authenticate(request, username=email, password=password)
        
        if user is not None:
            # Check if user has a People profile
            try:
                person = People.objects.get(user=user)
                if not person.is_active:
                    messages.error(request, "Your account is not active. Please contact administrator.")
                    return render(request, 'attendance/people_login.html')
                
                # Login successful
                login(request, user)
                messages.success(request, f"Welcome back, {person.firstname}!")
                
                # Log the login
                print(f"Student login successful: {person.get_full_name()}")
                
                return redirect('attendance_checker')
                
            except People.DoesNotExist:
                messages.error(request, "This account is not registered as a student.")
                
        else:
            messages.error(request, "Invalid email or password.")
    
    return render(request, 'attendance/people_login.html')

def get_departments(request):
    departments = Department.objects.all().values("id", "name")
    return JsonResponse({"departments": list(departments)})


from django.contrib.auth import logout as auth_logout

def people_logout(request):
    """Logout view for students"""
    auth_logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('people_login')


def get_faculties(request):
    faculties = Faculty.objects.all().values("id", "name")
    return JsonResponse({"faculties": list(faculties)})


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

    # Get OTP verification session data - convert datetime to string
    session_data = {
        "user_id": request.session.get("otp_user_id"),
        "role": request.session.get("otp_role"),
        "email": request.session.get("otp_email"),
        "otp_created": request.session.get(
            "otp_created"
        ),  # This should already be stored as string
    }

    # Validate session data exists
    if not all([session_data["user_id"], session_data["role"], session_data["email"]]):
        messages.error(request, "OTP session expired. Please request a new OTP.")
        return redirect("login_request")

    try:
        # Get the user attempting to verify
        user = User.objects.get(id=session_data["user_id"], email=session_data["email"])

        # Determine user type
        if session_data["role"] == "ICT":
            profile = user.ict_profile
            redirect_path = "dashboard"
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

            # Verify OTP
            if not profile.verify_otp(otp_entered):
                messages.error(request, "Invalid or expired OTP.")
                return render(request, "registration/verify_otp.html")

            # Verify session
            if profile.session != active_session:
                messages.error(
                    request,
                    "Your account is not associated with the current active session.",
                )
                return redirect("login_request")

            # Log the user in
            login(request, user, backend=backend)

            # Set user session data - ensure all datetimes are strings
            request.session.update(
                {
                    "user_id": user.id,
                    "user_role": session_data["role"],
                    "current_session": {
                        "id": active_session.id,
                        "name": active_session.session,
                    },
                    "session_expiry": (
                        timezone.now() + timedelta(days=1)
                    ).isoformat(),  # Convert to string
                }
            )

            # Clear OTP session data
            for key in ["otp_user_id", "otp_role", "otp_email", "otp_created"]:
                if key in request.session:
                    del request.session[key]

            print(f"OTP VERIFICATION SUCCESS - REDIRECTING TO {redirect_path.upper()}")
            return redirect(redirect_path)

    except User.DoesNotExist:
        messages.error(request, "User account not found. Please register first.")
        return redirect("signup")
    except Exception as e:
        messages.error(request, "An error occurred during verification.")
        logging.error(f"OTP VERIFICATION ERROR: {str(e)}")
        return redirect("login_request")

    # GET request - show OTP verification form
    return render(request, "registration/verify_otp.html")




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

            # Store the created event in session for the index page
            request.session["recently_created_event"] = event.id
            messages.success(request, f"Event '{event.name}' created successfully!")
            return redirect("index")

        except Exception as e:
            messages.error(request, f"Error creating event: {str(e)}")
            return redirect("create")

    # GET request - show form
    locations = Location.objects.all()
    return render(request, "attendance/create.html", {"locations": locations})



@require_POST
@login_required
def scan_barcode(request):
    """Scan barcode for attendance"""
    barcode_id = request.POST.get('barcode_id', '').strip()
    event_id = request.POST.get('event_id')
    
    print(f"\n=== BARCODE SCAN ===")
    print(f"Barcode: {barcode_id}")
    print(f"Event ID: {event_id}")
    
    if not barcode_id:
        return JsonResponse({
            'success': False,
            'message': 'Please scan a barcode'
        })
    
    if not event_id:
        return JsonResponse({
            'success': False,
            'message': 'Event ID is required'
        })
    
    try:
        # Find person by barcode_id
        person = People.objects.select_related('user', 'faculty', 'department').filter(
            barcode_id=barcode_id,
            is_active=True
        ).first()
        
        if not person:
            return JsonResponse({
                'success': False,
                'message': 'No active student found with this barcode'
            })
        
        # Get the event
        event = AttendanceEvent.objects.get(id=event_id, is_active=True)
        
        # Check event time
        now = timezone.now()
        if now < event.start_time:
            return JsonResponse({
                'success': False,
                'message': f'Event starts at {event.start_time.strftime("%H:%M")}'
            })
        
        if now > event.end_time:
            return JsonResponse({
                'success': False,
                'message': 'Event has ended'
            })
        
        # Check existing attendance
        existing_record = AttendanceRecord.objects.filter(
            event=event,
            user=person.user
        ).first()
        
        if existing_record:
            if not existing_record.time_out:
                # Clock out
                existing_record.time_out = now
                existing_record.save()
                
                return JsonResponse({
                    'success': True,
                    'action': 'clock_out',
                    'message': f'{person.firstname} clocked out',
                    'name': f'{person.firstname} {person.lastname}',
                    'barcode': person.barcode_id,
                    'department': person.department.name if person.department else '',
                    'time_in': existing_record.time_in.strftime('%H:%M:%S'),
                    'time_out': existing_record.time_out.strftime('%H:%M:%S')
                })
            else:
                return JsonResponse({
                    'success': False,
                    'message': 'Already attended this event',
                    'already_attended': True,
                    'name': f'{person.firstname} {person.lastname}',
                    'time_in': existing_record.time_in.strftime('%H:%M:%S'),
                    'time_out': existing_record.time_out.strftime('%H:%M:%S')
                })
        else:
            # Clock in
            record = AttendanceRecord.objects.create(
                event=event,
                user=person.user,
                barcode_id=barcode_id,
                time_in=now
            )
            
            return JsonResponse({
                'success': True,
                'action': 'clock_in',
                'message': f'{person.firstname} clocked in',
                'name': f'{person.firstname} {person.lastname}',
                'barcode': person.barcode_id,
                'department': person.department.name if person.department else '',
                'time_in': record.time_in.strftime('%H:%M:%S')
            })
            
    except AttendanceEvent.DoesNotExist:
        return JsonResponse({
            'success': False,
            'message': 'Event not found or inactive'
        })
    except Exception as e:
        print(f"Scan error: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f'Error: {str(e)}'
        })
        
        

@login_required
@require_POST
def record_attendance(request):
    try:
        event_id = request.POST.get("event_id")
        user_id = request.POST.get("user_id")
        id_no = request.POST.get("id_no")
        barcode_id = request.POST.get("barcode_id", "")

        # Validate required fields
        if not all([event_id, user_id, id_no]):
            return JsonResponse(
                {"success": False, "message": "Missing required fields"}
            )

        # Get related objects
        event = AttendanceEvent.objects.get(id=event_id)
        user = User.objects.get(id=user_id)
        person = People.objects.get(id_no=id_no)

        # Create or update attendance record
        record, created = AttendanceRecord.objects.get_or_create(
            event=event,
            user=user,
            defaults={
                "time_in": timezone.now(),
                "id_no": id_no,
                "barcode_id": barcode_id,
            },
        )

        if not created:
            record.time_out = timezone.now()
            record.save()

        return JsonResponse({"success": True})

    except AttendanceEvent.DoesNotExist:
        return JsonResponse({"success": False, "message": "Event not found"})
    except User.DoesNotExist:
        return JsonResponse({"success": False, "message": "User not found"})
    except People.DoesNotExist:
        return JsonResponse({"success": False, "message": "Student record not found"})
    except Exception as e:
        return JsonResponse({"success": False, "message": str(e)})
