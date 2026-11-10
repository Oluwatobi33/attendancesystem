from functools import wraps
from multiprocessing import context
from urllib import request
from django.shortcuts import get_object_or_404, render
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import logout as auth_logout
from django.core.paginator import Paginator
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
from django.utils.timezone import make_aware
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
from .models import *

from .models import People, AttendanceRecord, Session
from django.utils import timezone

from datetime import timedelta, datetime
import random

from django.utils.timezone import make_aware
from datetime import datetime
from .models import AttendanceEvent, Session, Location
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils import timezone
from datetime import datetime, timedelta
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from django.db import transaction
from django.urls import reverse
from attendanceapp import views   

from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from .models import People, AttendanceRecord, AttendanceEvent
from django.utils import timezone
from django.contrib.auth.decorators import login_required, user_passes_test
from functools import wraps

from django.contrib.auth.views import (
    PasswordResetView,
    PasswordResetDoneView,
    PasswordResetConfirmView,
    PasswordResetCompleteView,
)


@login_required
def export_people_csv(request):
    """Export all active People as a CSV."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="people.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Barcode ID', 'First Name', 'Last Name', 'Email',
        'Phone', 'Gender', 'Department', 'Faculty', 'Session', 'Active',
    ])

    people = (
        People.objects
        .select_related('department', 'faculty', 'session')
        .order_by('firstname', 'lastname')
    )

    for p in people:
        writer.writerow([
            p.barcode_id or '',
            p.firstname,
            p.lastname,
            p.email,
            p.phone,
            p.gender or '',
            p.department.name if p.department else '',
            p.faculty.name    if p.faculty    else '',
            p.session.session if p.session    else '',
            'Yes' if p.is_active else 'No',
        ])

    return response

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


# attendance/views.py
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.contrib.auth import authenticate


def is_staff_or_ict(user):
    """True if the user is a Staff member, ICT member, or Django staff."""
    if not user or not user.is_authenticated:
        return False
    return (
        user.is_staff
        or hasattr(user, 'staff_profile')
        or hasattr(user, 'ict_profile')
    )



@api_view(['POST'])
@permission_classes([AllowAny])
def api_login(request):
    """
    POST /api/token/
    body: { "username": "...", "password": "..." }
    returns: { "token": "..." }
    """
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(username=username, password=password)
    if not user:
        return Response({'detail': 'Invalid credentials'}, status=401)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({'token': token.key})


@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def add_person(request):
    """Create a People record (also creates a linked User account)."""
    if request.method == 'POST':
        # CSV upload branch
        if 'csv_file' in request.FILES:
            return _handle_people_csv(request)

        # Manual form branch
        email = request.POST.get('email', '').strip().lower()
        firstname = request.POST.get('firstname', '').strip()
        lastname = request.POST.get('lastname', '').strip()
        barcode_id = request.POST.get('barcode_id', '').strip()
        phone = request.POST.get('phone', '').strip()
        gender = request.POST.get('gender', '').strip() or None
        dob = request.POST.get('dob') or None
        department_id = request.POST.get('department')
        faculty_id = request.POST.get('faculty')
        session_id = request.POST.get('session') or None
        address = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        country = request.POST.get('country', '').strip()
        is_active = request.POST.get('is_active') == 'on'
        profile_pic = request.FILES.get('profile_pic')

        # Required validation
        errors = []
        if not firstname: errors.append("First name is required.")
        if not lastname:  errors.append("Last name is required.")
        if not email:     errors.append("Email is required.")
        if not phone:     errors.append("Phone is required.")
        if not department_id: errors.append("Department is required.")
        if not faculty_id:    errors.append("Faculty is required.")
        if not barcode_id:    errors.append("Barcode ID is required.")

        if not errors and People.objects.filter(email=email).exists():
            errors.append("A person with this email already exists.")
        if not errors and barcode_id and People.objects.filter(barcode_id=barcode_id).exists():
            errors.append("This barcode is already in use.")

        if not errors:
            try:
                with transaction.atomic():
                    user, created = User.objects.get_or_create(
                        username=email,
                        defaults={
                            'email': email,
                            'first_name': firstname,
                            'last_name': lastname,
                            'is_active': True,
                        }
                    )
                    if not created:
                        user.email = email
                        user.first_name = firstname
                        user.last_name = lastname
                        user.save()

                    People.objects.create(
                        user=user,
                        firstname=firstname,
                        lastname=lastname,
                        email=email,
                        barcode_id=barcode_id,
                        phone=phone,
                        gender=gender,
                        dob=dob,
                        department_id=department_id,
                        faculty_id=faculty_id,
                        session_id=session_id,
                        address=address,
                        city=city,
                        state=state,
                        country=country,
                        profile_pic=profile_pic,
                        is_active=is_active,
                    )
                messages.success(request, f"{firstname} {lastname} added successfully.")
                return redirect('people_list')
            except Exception as e:
                messages.error(request, f"Error adding person: {e}")
        else:
            for err in errors:
                messages.error(request, err)

    return render(request, 'attendance/person_form.html', {
        'form': type('Dummy', (), {'instance': None})(),  # keeps template happy
        'action': 'Add',
        'person': None,
        'departments': Department.objects.all(),
        'faculties': Faculty.objects.all(),
        'sessions': Session.objects.all(),
    })


@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def edit_person(request, pk):
    """Edit an existing People record."""
    person = get_object_or_404(People, pk=pk)

    if request.method == 'POST':
        person.firstname = request.POST.get('firstname', person.firstname).strip()
        person.lastname = request.POST.get('lastname', person.lastname).strip()
        person.email = request.POST.get('email', person.email).strip().lower()
        person.phone = request.POST.get('phone', person.phone).strip()
        person.barcode_id = request.POST.get('barcode_id', person.barcode_id) or person.barcode_id
        person.gender = request.POST.get('gender') or person.gender
        person.dob = request.POST.get('dob') or person.dob
        person.address = request.POST.get('address', person.address or '').strip()
        person.city = request.POST.get('city', person.city or '').strip()
        person.state = request.POST.get('state', person.state or '').strip()
        person.country = request.POST.get('country', person.country or '').strip()
        person.is_active = request.POST.get('is_active') == 'on'

        if request.POST.get('department'):
            person.department_id = request.POST['department']
        if request.POST.get('faculty'):
            person.faculty_id = request.POST['faculty']
        if request.POST.get('session'):
            person.session_id = request.POST['session']
        else:
            person.session = None

        if request.FILES.get('profile_pic'):
            person.profile_pic = request.FILES['profile_pic']

        try:
            person.save()
            # keep linked user email/name in sync
            if person.user:
                person.user.email = person.email
                person.user.first_name = person.firstname
                person.user.last_name = person.lastname
                person.user.save()
            messages.success(request, f"{person.firstname} updated.")
            return redirect('people_list')
        except Exception as e:
            messages.error(request, f"Error updating person: {e}")

    return render(request, 'attendance/person_form.html', {
        'person': person,
        'action': 'Edit',
        'departments': Department.objects.all(),
        'faculties': Faculty.objects.all(),
        'sessions': Session.objects.all(),
    })


@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def delete_person(request, pk):
    """Delete a People record (POST only)."""
    person = get_object_or_404(People, pk=pk)
    if request.method == 'POST':
        name = f"{person.firstname} {person.lastname}"
        person.delete()
        messages.success(request, f"{name} deleted.")
        return redirect('people_list')
    return redirect('people_list')


def _handle_people_csv(request):
    """Helper: bulk-create People from a CSV upload."""
    csv_file = request.FILES['csv_file']
    if not csv_file.name.lower().endswith('.csv'):
        messages.error(request, "Please upload a .csv file.")
        return redirect('add_person')

    try:
        decoded = csv_file.read().decode('utf-8', errors='replace')
        reader = csv.DictReader(io.StringIO(decoded))
        created, skipped, errors = 0, 0, []

        for row_no, row in enumerate(reader, start=2):
            email = (row.get('Email') or row.get('email') or '').strip().lower()
            firstname = (row.get('First Name') or row.get('firstname') or '').strip()
            lastname = (row.get('Last Name') or row.get('lastname') or '').strip()
            barcode = (row.get('Barcode ID') or row.get('barcode_id') or '').strip()
            phone = (row.get('Phone') or row.get('phone') or '').strip()
            dept_name = (row.get('Department') or row.get('department') or '').strip()
            fac_name = (row.get('Faculty') or row.get('faculty') or '').strip()

            if not all([email, firstname, lastname, barcode, dept_name, fac_name]):
                errors.append(f"Row {row_no}: missing required fields")
                skipped += 1
                continue

            if People.objects.filter(email=email).exists() or \
               People.objects.filter(barcode_id=barcode).exists():
                skipped += 1
                continue

            try:
                dept, _ = Department.objects.get_or_create(name=dept_name)
                fac, _ = Faculty.objects.get_or_create(name=fac_name)

                with transaction.atomic():
                    user, _ = User.objects.get_or_create(
                        username=email,
                        defaults={
                            'email': email,
                            'first_name': firstname,
                            'last_name': lastname,
                            'is_active': True,
                        },
                    )
                    People.objects.create(
                        user=user,
                        firstname=firstname,
                        lastname=lastname,
                        email=email,
                        barcode_id=barcode,
                        phone=phone or '0000000000',
                        department=dept,
                        faculty=fac,
                        is_active=True,
                    )
                created += 1
            except Exception as e:
                errors.append(f"Row {row_no}: {e}")
                skipped += 1

        msg = f"Imported {created} record(s). {skipped} skipped."
        if errors:
            msg += " " + "; ".join(errors[:5])
        messages.success(request, msg)
    except Exception as e:
        messages.error(request, f"CSV processing failed: {e}")

    return redirect('people_list')



def index(request):
    """Home page - shows current session and active event"""
    
    # Get active academic session
    active_session = Session.objects.filter(status="active").first()
    
    context = {
        'session': active_session,
        'now': timezone.now(),
    }
    
    if active_session:
        # Get current active event for this session
        now = timezone.now()
        current_event = AttendanceEvent.objects.filter(
            session=active_session,
            is_active=True,
            start_time__lte=now,
            end_time__gte=now
        ).select_related('session', 'location').first()
        
        if current_event:
            context['event'] = current_event
            context['active_event'] = current_event  # For scanner compatibility
            
            # Get today's attendance for this event
            today = now.date()
            todays_attendance = AttendanceRecord.objects.filter(
                event=current_event,
                time_in__date=today
            ).select_related('user__people_profile').order_by('-time_in')[:10]
            
            context['todays_attendance'] = todays_attendance
            
            # Get stats
            total_students = People.objects.filter(
                session=active_session,
                is_active=True
            ).count()
            
            total_attended = AttendanceRecord.objects.filter(
                event=current_event,
                time_in__date=today
            ).count()
            
            attendance_rate = round((total_attended / total_students * 100) if total_students > 0 else 0, 1)
            
            context['stats'] = {
                'total_students': total_students,
                'total_attended': total_attended,
                'attendance_rate': attendance_rate
            }
    
    return render(request, 'attendance/index.html', context)



def signup(request):
    return render(request, "registration/signup.html")


def RegisterUser(request):
    active_session = Session.objects.filter(status="active").first()
    errors = {}
    
    if request.method == "POST":
        print("\n=== REGISTRATION START ===")
        
        # Get form data - USE THE CORRECT FIELD NAMES FROM HTML
        role = request.POST.get("role", "").strip()
        username = request.POST.get("username", "").strip()
        fname = request.POST.get("fname", "").strip()
        lname = request.POST.get("lname", "").strip()
        email = request.POST.get("email", "").strip().lower()
        pass1 = request.POST.get("pass1", "")
        pass2 = request.POST.get("pass2", "")
        profile_pic = request.FILES.get("profile_pic")
        
        # Role-specific fields - USE THE CORRECT NAMES FROM YOUR HTML
        barcode_id = request.POST.get("people_barcode_id", "").strip()  # Changed
        phone = request.POST.get("people_phone", "").strip()  # Changed
        gender = request.POST.get("people_gender", "").strip()  # Changed
        faculty_id = request.POST.get("people_faculty", "").strip()  # Changed
        department_id = request.POST.get("people_department", "").strip()  # Changed
        position = request.POST.get("staff_position", "").strip()  # Changed
        
        # For Staff/ICT
        staff_faculty_id = request.POST.get("staff_faculty", "").strip()  # New
        staff_department_id = request.POST.get("staff_department", "").strip()  # New
        staff_gender = request.POST.get("staff_gender", "").strip()  # New
        
        print(f"Role: {role}")
        print(f"Barcode ID: {barcode_id}")
        print(f"Phone: {phone}")
        print(f"Gender: {gender}")
        print(f"Faculty ID: {faculty_id}")
        print(f"Department ID: {department_id}")
        
        # ===== VALIDATION =====
        # Basic validation (same as before)
        if not username:
            errors["username"] = "Username is required."
        elif User.objects.filter(username=username).exists():
            errors["username"] = "Username already exists."
            
        if not email:
            errors["email"] = "Email is required."
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors["email"] = "Enter a valid email address."
            if User.objects.filter(email=email).exists():
                errors["email"] = "Email already exists."
        
        if not fname:
            errors["fname"] = "First name is required."
        if not lname:
            errors["lname"] = "Last name is required."
            
        if not pass1 or not pass2:
            errors["password"] = "Both password fields are required."
        elif pass1 != pass2:
            errors["password"] = "Passwords don't match."
        elif len(pass1) < 8:
            errors["password"] = "Password must be at least 8 characters."
        
        if not role:
            errors["role"] = "Please select a role."
        
        # Role-specific validation
        selected_faculty = None
        selected_department = None
        
        if role == "People":
            if not barcode_id:
                errors["barcode_id"] = "Barcode ID is required for People."
            elif People.objects.filter(barcode_id=barcode_id).exists():
                errors["barcode_id"] = "Barcode ID already in use."
            
            if not phone:
                errors["phone"] = "Phone number is required for People."
            
            if not gender:
                errors["gender"] = "Gender is required for People."
            
            if not faculty_id:
                errors["faculty"] = "Faculty is required for People."
            else:
                try:
                    selected_faculty = Faculty.objects.get(id=faculty_id)
                except (Faculty.DoesNotExist, ValueError):
                    errors["faculty"] = "Invalid faculty selected."
            
            if not department_id:
                errors["department"] = "Department is required for People."
            else:
                try:
                    selected_department = Department.objects.get(id=department_id)
                except (Department.DoesNotExist, ValueError):
                    errors["department"] = "Invalid department selected."
        
        elif role == "Staff":
            # Use staff-specific fields
            if not position:
                errors["position"] = "Position is required for Staff."
            
            # Faculty and Department are optional for Staff in your form
            if staff_faculty_id:
                try:
                    selected_faculty = Faculty.objects.get(id=staff_faculty_id)
                except (Faculty.DoesNotExist, ValueError):
                    errors["staff_faculty"] = "Invalid faculty selected."
            
            if staff_department_id:
                try:
                    selected_department = Department.objects.get(id=staff_department_id)
                except (Department.DoesNotExist, ValueError):
                    errors["staff_department"] = "Invalid department selected."
        
        elif role == "ICT":
            if not position:
                errors["position"] = "Position is required for ICT."
            
            # Gender is optional for ICT
            gender = staff_gender if staff_gender else None
        
        print(f"Errors found: {len(errors)}")
        print(f"Errors: {errors}")
        
        # ===== PROCESS REGISTRATION IF NO ERRORS =====
        if not errors:
            try:
                with transaction.atomic():
                    # Create User
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=pass1,
                        first_name=fname,
                        last_name=lname,
                        is_active=True
                    )
                    print(f"✓ User created: {user.username} ({user.email})")
                    
                    # ===== CREATE ROLE PROFILE =====
                    if role == "People":
                        # Auto-generate barcode if empty
                        if not barcode_id:
                            import random
                            barcode_id = f"STU-{random.randint(10000, 99999)}"
                            while People.objects.filter(barcode_id=barcode_id).exists():
                                barcode_id = f"STU-{random.randint(10000, 99999)}"
                        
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
                            is_active=True
                        )
                        print(f"✓ People profile created with barcode: {barcode_id}")
                        
                        messages.success(request, 
                            f"Registration successful! Your Barcode ID is: <strong>{barcode_id}</strong><br>"
                            f"Please login with your email and password."
                        )
                        return redirect("people_login")
                    
                    elif role == "Staff":
                        staff = Staff.objects.create(
                            user=user,
                            firstname=fname,
                            lastname=lname,
                            email=email,
                            faculty=selected_faculty,
                            department=selected_department,
                            position=position,
                            gender=staff_gender if staff_gender else None,
                            session=active_session,
                            is_teaching=False
                        )
                        print(f"✓ Staff profile created")
                        
                        # Generate OTP for Staff login
                        otp_code = staff.generate_otp()
                        print(f"Staff OTP: {otp_code}")
                        
                        # Store OTP session
                        request.session['otp_email'] = email
                        request.session['otp_user_id'] = user.id
                        request.session['otp_role'] = 'staff'
                        
                        messages.success(request, "Staff account created! OTP sent to your email.")
                        return redirect("verify_otp")
                    
                    elif role == "ICT":
                        ict = ICT.objects.create(
                            user=user,
                            firstname=fname,
                            lastname=lname,
                            email=email,
                            position=position,
                            gender=staff_gender if staff_gender else None,
                            session=active_session
                        )
                        print(f"✓ ICT profile created")
                        
                        # Generate OTP for ICT login
                        otp_code = ict.generate_otp()
                        print(f"ICT OTP: {otp_code}")
                        
                        # Store OTP session
                        request.session['otp_email'] = email
                        request.session['otp_user_id'] = user.id
                        request.session['otp_role'] = 'ict'
                        
                        messages.success(request, "ICT account created! OTP sent to your email.")
                        return redirect("verify_otp")
                        
            except Exception as e:
                print(f"✗ Registration error: {str(e)}")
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

def display_otp_page(request):
    """Simple view just to show the OTP form"""
    if "otp_user_id" not in request.session:
        return redirect("login_request")
    return render(request, "registration/verify_otp.html")


def login_request(request):
    """OTP login for Staff and ICT"""
    
    # If user is already authenticated AND is staff/ICT, redirect to dashboard
    if request.user.is_authenticated:
        if is_staff_or_ict(request.user):
            return redirect('dashboard')
        else:
            # If not staff/ICT, logout and show OTP form
            logout(request)
    
    if request.method == "POST":
        email = request.POST.get("email", "").lower().strip()
        
        # Clear any old session data first
        for key in ['otp_user_id', 'otp_role', 'otp_email', 'otp_created']:
            if key in request.session:
                del request.session[key]
        
        try:
            user = User.objects.get(email=email)
            
            if hasattr(user, "ict_profile"):
                profile = user.ict_profile
                role = "ict"
            elif hasattr(user, "staff_profile"):
                profile = user.staff_profile
                role = "staff"
            else:
                messages.error(request, "No valid account found.")
                return redirect("login_request")
            
            # Generate OTP
            if hasattr(profile, 'generate_otp'):
                otp = profile.generate_otp()
            elif hasattr(profile, 'generate_otp_code'):
                otp = profile.generate_otp_code()
            else:
                messages.error(request, "System error: OTP generation failed.")
                return redirect("login_request")
            
            # Store in session
            request.session['otp_user_id'] = user.id
            request.session['otp_role'] = role
            request.session['otp_email'] = email
            request.session['otp_created'] = timezone.now().isoformat()
            
            messages.success(request, f"OTP sent to {email}!")
            return redirect("verify_otp")
           
        except User.DoesNotExist:
            messages.error(request, "No account found with this email.")
    
    return render(request, "registration/otp_page.html")

# attendanceapp/views.py
from django.core.paginator import Paginator
from django.db.models import Q, OuterRef, Subquery
from django.utils import timezone
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

# attendanceapp/views.py
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from io import BytesIO
import csv
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.utils import get_column_letter


def _people_queryset_for_dashboard(request, current_event):
    """Apply status filter, search and sort. Returns (qs, meta)."""
    today = timezone.now().date()

    # Recompute the same annotate block used in dashboard
    if current_event:
        attended_subq = AttendanceRecord.objects.filter(
            user=OuterRef("user"), event=current_event, time_in__date=today,
        ).order_by("-time_in")
        qs = People.objects.select_related(
            "department", "faculty", "session", "user"
        ).annotate(
            today_time_in=Subquery(attended_subq.values("time_in")[:1]),
            today_time_out=Subquery(attended_subq.values("time_out")[:1]),
            today_record_id=Subquery(attended_subq.values("id")[:1]),
        )
    else:
        qs = People.objects.select_related(
            "department", "faculty", "session", "user"
        )

    status_filter = request.GET.get("status", "all").lower()
    if current_event and status_filter == "present":
        qs = qs.filter(today_record_id__isnull=False)
    elif current_event and status_filter == "absent":
        qs = qs.filter(today_record_id__isnull=True)

    search = request.GET.get("q", "").strip()
    if search:
        s = search.lower()
        if s in ("present", "checked in", "checked-in") and current_event:
            qs = qs.filter(today_record_id__isnull=False)
        elif s in ("absent", "not present") and current_event:
            qs = qs.filter(today_record_id__isnull=True)
        else:
            qs = qs.filter(
                Q(firstname__icontains=search)
                | Q(lastname__icontains=search)
                | Q(barcode_id__icontains=search)
                | Q(email__icontains=search)
                | Q(department__name__icontains=search)
                | Q(faculty__name__icontains=search)
            )

    sort = request.GET.get("sort", "name")
    direction = request.GET.get("dir", "asc")
    if direction not in ("asc", "desc"):
        direction = "asc"
    sort_map = {
        "name": "firstname",
        "id_no": "barcode_id",
        "email": "email",
        "department": "department__name",
        "faculty": "faculty__name",
        "status": "today_record_id",
    }
    field = sort_map.get(sort, "firstname")
    if direction == "desc":
        field = "-" + field
    qs = qs.order_by(field, "lastname")
    return qs, status_filter, search, sort, direction

@require_GET
def api_search_people(request):
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})

    qs = (
        People.objects
        .filter(
            Q(firstname__icontains=q)
            | Q(lastname__icontains=q)
            | Q(email__icontains=q)
            | Q(barcode_id__icontains=q)          # or id_no / matriculation_numbers
        )
        .distinct()[:20]
    )

    results = [{
        "id": p.id,
        "name": f"{p.firstname} {p.lastname}",
        "email": p.email,
        "id_no": p.barcode_id or "",              # ← what the user sees as "ID"
    } for p in qs]

    return JsonResponse({"results": results})



import csv
from django.http import HttpResponse
from django.utils import timezone

@login_required
def dashboard(request):
    now = timezone.now()
    active_session = Session.objects.filter(status="active").first()

    current_event = None
    if active_session:
        current_event = AttendanceEvent.objects.filter(
            session=active_session, is_active=True,
            start_time__lte=now, end_time__gte=now,
        ).select_related("location", "session").first()
        if not current_event:
            current_event = (AttendanceEvent.objects
                             .filter(session=active_session, is_active=True)
                             .order_by("-start_time")
                             .select_related("location", "session")
                             .first())

    qs, status_filter, search, sort, direction = _people_queryset_for_dashboard(
        request, current_event
    )

    today = now.date()
    present_user_ids = set()
    if current_event:
        present_user_ids = set(
            AttendanceRecord.objects
            .filter(event=current_event, time_in__date=today)
            .values_list("user_id", flat=True)
            .distinct()
        )

    # ------------------------------------------------------------------
    # CSV EXPORT — same view, triggered by ?export=csv
    # ------------------------------------------------------------------
    if request.GET.get("export") == "csv":
        scope = (request.GET.get("scope") or status_filter or "all").lower()
        if scope not in {"all", "present", "absent"}:
            scope = "all"

        export_qs = qs
        if scope == "present":
            export_qs = export_qs.filter(user_id__in=present_user_ids) \
                if present_user_ids else export_qs.none()
        elif scope == "absent":
            export_qs = export_qs.exclude(user_id__in=present_user_ids) \
                if present_user_ids else export_qs

        # earliest time_in today per user, for the Time In column
        time_in_by_user = {}
        if current_event:
            for rec in (AttendanceRecord.objects
                        .filter(event=current_event, time_in__date=today)
                        .order_by("user_id", "time_in")):
                time_in_by_user.setdefault(rec.user_id, rec.time_in)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="attendance_{scope}_{today.isoformat()}.csv"'
        )
        writer = csv.writer(response)
        writer.writerow([
            "Barcode ID", "First Name", "Last Name", "Email", "Phone",
            "Department", "Faculty", "Status", "Time In",
        ])
        for person in export_qs.select_related("department", "faculty").iterator():
            is_present = person.user_id in present_user_ids
            t_in = time_in_by_user.get(person.user_id)
            writer.writerow([
                person.barcode_id,
                person.firstname,
                person.lastname,
                person.email,
                person.phone or "",
                getattr(person.department, "name", "") or "",
                getattr(person.faculty, "name", "") or "",
                "Present" if is_present else "Absent",
                timezone.localtime(t_in).strftime("%Y-%m-%d %H:%M:%S") if t_in else "",
            ])
        return response
    # ------------------------------------------------------------------
    # Normal HTML render (unchanged)
    # ------------------------------------------------------------------
    paginator = Paginator(qs, 25)
    page_obj  = paginator.get_page(request.GET.get("page", 1))

    query_params = request.GET.copy(); query_params.pop("page", None)

    total_people = People.objects.count()
    present_count = len(present_user_ids)
    absent_count = total_people - present_count
    attendance_rate = round(present_count / total_people * 100, 1) if total_people else 0

    return render(request, "registration/dashboard.html", {
        "event": current_event, "session": active_session,
        "page_obj": page_obj, "people": page_obj.object_list,
        "search": search, "status_filter": status_filter,
        "sort": sort, "dir": direction,
        "querystring": query_params.urlencode(),
        "stats": {"total_people": total_people, "present": present_count,
                  "absent": absent_count, "attendance_rate": attendance_rate},
    })



@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def people_list(request):
    """Staff view: list all People with search, filter, sort, pagination."""
    qs = People.objects.select_related(
        "department", "faculty", "session", "user"
    ).order_by("firstname", "lastname")

    search = request.GET.get("q", "").strip()
    if search:
        qs = qs.filter(
            Q(firstname__icontains=search)
            | Q(lastname__icontains=search)
            | Q(barcode_id__icontains=search)
            | Q(email__icontains=search)
            | Q(department__name__icontains=search)
            | Q(faculty__name__icontains=search)
        )

    active_filter = request.GET.get("active", "all")
    if active_filter == "yes":
        qs = qs.filter(is_active=True)
    elif active_filter == "no":
        qs = qs.filter(is_active=False)

    sort = request.GET.get("sort", "name")
    direction = request.GET.get("dir", "asc")
    sort_map = {
        "name": "firstname",
        "barcode": "barcode_id",
        "email": "email",
        "department": "department__name",
        "faculty": "faculty__name",
    }
    order_field = sort_map.get(sort, "firstname")
    if direction == "desc":
        order_field = "-" + order_field
    qs = qs.order_by(order_field, "lastname")

    page_obj = Paginator(qs, 25).get_page(request.GET.get("page", 1))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    return render(request, "attendance/people_list.html", {
        "page_obj": page_obj,
        "people": page_obj.object_list,
        "search": search,
        "active_filter": active_filter,
        "sort": sort,
        "dir": direction,
        "querystring": querystring,
        "total": qs.count(),
    })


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
        return redirect('people') 
    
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


@login_required(login_url='people_login')
def people(request):
    """Student dashboard: their attendance history + stats."""
    try:
        person = People.objects.select_related(
            "department", "faculty", "session"
        ).get(user=request.user)
    except People.DoesNotExist:
        messages.error(request, "Access denied. Student accounts only.")
        return redirect("people_logout")

    now = timezone.now()

    history_qs = (
        AttendanceRecord.objects
        .filter(user=request.user)
        .select_related("event", "event__location")
        .order_by("-time_in")
    )

    total = history_qs.count()
    completed = history_qs.filter(time_out__isnull=False).count()
    pending = history_qs.filter(time_out__isnull=True).count()

    # Events from their session
    session_events = AttendanceEvent.objects.filter(session=person.session)
    total_events = session_events.count()
    attended_events = (
        history_qs.filter(event__session=person.session)
        .values("event").distinct().count()
    )
    rate = round((attended_events / total_events * 100) if total_events else 0, 1)

    # Upcoming / current events
    upcoming = session_events.filter(end_time__gte=now).order_by("start_time")[:10]

    page = Paginator(history_qs, 20).get_page(request.GET.get("page", 1))

    return render(request, "attendance/people_portal.html", {
        "person": person,
        "history_page": page,
        "upcoming_events": upcoming,
        "stats": {
            "total": total,
            "completed": completed,
            "pending": pending,
            "attended_events": attended_events,
            "total_events": total_events,
            "rate": rate,
        },
    })


def people_login(request):
    """Login view specifically for Students (People) - Email/Password login"""
    
    # Redirect if already logged in as People
    if request.user.is_authenticated:
        if hasattr(request.user, 'people_profile'):
            return redirect('people')
        else:
            messages.warning(request, "Please use the appropriate login page for your account type.")
            return redirect('logout')
    
    if request.method == 'POST':
        email = request.POST.get('email', '').lower().strip()
        password = request.POST.get('password', '')
        
        print(f"\n=== STUDENT LOGIN ATTEMPT ===")
        print(f"Email: {email}")
        
        # Validate input
        if not email:
            messages.error(request, "Email is required.")
            return render(request, 'attendance/people_login.html')
        
        if not password:
            messages.error(request, "Password is required.")
            return render(request, 'attendance/people_login.html')
        
        try:
            # Authenticate using EmailBackend
            user = authenticate(request, username=email, password=password)
            
            if user is not None:
                # Check if user has a People profile
                try:
                    person = People.objects.get(user=user)
                    
                    # Check if account is active
                    if not person.is_active:
                        messages.error(request, "Your account is not active. Please contact administrator.")
                        return render(request, 'attendance/people_login.html')
                    
                    # Login successful
                    login(request, user)
                    messages.success(request, f"Welcome back, {person.firstname}!")
                    
                    print(f"✓ Student login successful: {person.get_full_name()}")
                    
                    return redirect('attendance_checker')
                    
                except People.DoesNotExist:
                    # Check if user is Staff or ICT
                    if hasattr(user, 'staff_profile'):
                        messages.error(request, "This is a Staff account. Please use Staff/ICT login.")
                        return redirect('login_request')
                    elif hasattr(user, 'ict_profile'):
                        messages.error(request, "This is an ICT account. Please use Staff/ICT login.")
                        return redirect('login_request')
                    else:
                        messages.error(request, "This account is not registered as a student.")
                        
            else:
                messages.error(request, "Invalid email or password.")
                
        except Exception as e:
            print(f"Login error: {e}")
            messages.error(request, "An error occurred during login.")
    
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


# views.py - Simple version

def location(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            # This will create if doesn't exist, do nothing if exists
            Location.objects.get_or_create(name=name)
        # Always redirect back to form for another entry
        return redirect('location')
    
    return render(request, 'attendance/location.html')

def is_staff_or_ict(user):
    """Check if user is staff or ICT member"""
    # IMPORTANT: Make sure you're checking all possibilities
    if not user or not user.is_authenticated:
        return False
    
    # Check all possible staff/ICT indicators
    is_staff_flag = user.is_staff
    has_ict = hasattr(user, 'ict_profile')
    has_staff = hasattr(user, 'staff_profile')
    
    print(f"\n=== DEBUG is_staff_or_ict ===")
    print(f"User: {user.username}")
    print(f"is_staff: {is_staff_flag}")
    print(f"has_ict_profile: {has_ict}")
    print(f"has_staff_profile: {has_staff}")
    print(f"Result: {is_staff_flag or has_ict or has_staff}")
    print("=== END DEBUG ===\n")
    
    return is_staff_flag or has_ict or has_staff


@login_required
def custom_logout(request):
    auth_logout(request)  # This calls Django's built-in logout function
    messages.success(request, "Logged out successfully!")
    return redirect(reverse("login"))  # Redirect to login page after logout

def logout_view(request):
    """Logout user and clear OTP session"""
    logout(request)
    # Clear OTP session data
    for key in ['otp_user_id', 'otp_code', 'otp_verified', 'user_role']:
        if key in request.session:
            del request.session[key]
    
    messages.success(request, "You have been logged out successfully.")
    return redirect('index')

def verify_otp(request):
    """Verify OTP for Staff/ICT login"""
    if request.method == "POST":
        otp_entered = request.POST.get("otp_code", "").strip()
        
        print(f"\n=== OTP VERIFICATION ===")
        print(f"Entered OTP: '{otp_entered}'")
        
        # Get OTP session data
        user_id = request.session.get('otp_user_id')
        role = request.session.get('otp_role')
        email = request.session.get('otp_email')
        otp_created_str = request.session.get('otp_created')
        
        print(f"Session data - User ID: {user_id}, Role: {role}, Email: {email}")
        print(f"OTP created string: {otp_created_str}")
        
        # Check if OTP was entered
        if not otp_entered:
            messages.error(request, "Please enter the OTP code.")
            return render(request, "registration/verify_otp.html")
        
        if not all([user_id, role]):
            messages.error(request, "Invalid OTP session. Please login again.")
            return redirect("login_request")
        
        # Check OTP expiry (30 minutes)
        if otp_created_str:
            try:
                # Parse the datetime string
                from datetime import datetime
                otp_created = datetime.fromisoformat(otp_created_str.replace('Z', '+00:00'))
                now = timezone.now()
                
                # Check if OTP is expired (30 minutes)
                if (now - otp_created) > timedelta(minutes=30):
                    messages.error(request, "OTP has expired. Please request a new one.")
                    
                    # Clear session
                    for key in ['otp_user_id', 'otp_role', 'otp_email', 'otp_created']:
                        if key in request.session:
                            del request.session[key]
                    
                    return redirect("login_request")
                    
                print(f"OTP created: {otp_created}, Now: {now}, Difference: {now - otp_created}")
                
            except (ValueError, TypeError) as e:
                print(f"Error parsing OTP created time: {e}")
                # Continue anyway, let the model handle expiry
        
        try:
            # Get user
            user = User.objects.get(id=user_id)
            
            # Get profile based on role
            if role == 'staff':
                profile = user.staff_profile
                print(f"Found Staff profile: {profile}")
            elif role == 'ict':
                profile = user.ict_profile
                print(f"Found ICT profile: {profile}")
            else:
                messages.error(request, "Invalid user role.")
                return redirect("login_request")
            
            print(f"Verifying OTP for {role.upper()}: {user.email}")
            print(f"Profile OTP code: {profile.otp_code}")
            print(f"Profile OTP expiry: {profile.otp_code_expiry}")
            
            # Verify OTP
            if hasattr(profile, 'verify_otp'):
                is_valid = profile.verify_otp(otp_entered)
                print(f"Using verify_otp() method")
            elif hasattr(profile, 'verify_otp_code'):
                is_valid = profile.verify_otp_code(otp_entered)
                print(f"Using verify_otp_code() method")
            else:
                messages.error(request, "System error. Please contact administrator.")
                return redirect("login_request")
            
            if is_valid:
                print(f"OTP verified for {role}: {user.email}")
                
                # Clear OTP session
                for key in ['otp_user_id', 'otp_role', 'otp_email', 'otp_created']:
                    if key in request.session:
                        del request.session[key]
                
                # ========== IMPORTANT: Set the backend ==========
                # Option 1: Use OTPBackend (recommended)
                user.backend = 'attendanceapp.backends.OTPBackend'
                
                # Option 2: Or use ModelBackend (fallback)
                # user.backend = 'django.contrib.auth.backends.ModelBackend'
                
                # Login user with the specified backend
                login(request, user)
                print(f"User logged in successfully: {user.email}")
                
                messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
                
                # Redirect to dashboard
                return redirect("dashboard")
            else:
                messages.error(request, "Invalid or expired OTP.")
                print(f"Invalid OTP for {user.email}")
                
        except User.DoesNotExist:
            messages.error(request, "User not found.")
            print(f"User not found with ID: {user_id}")
        except Exception as e:
            print(f"OTP verification error: {e}")
            import traceback
            traceback.print_exc()
            messages.error(request, f"Verification failed: {str(e)}")
    
    # Render OTP verification page
    return render(request, "registration/verify_otp.html")

from django.views.decorators.http import require_POST

from django.contrib.auth.decorators import login_required, user_passes_test

def staff_ict_required(view_func):
    """Custom decorator that redirects to OTP login"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.info(request, "Please login to continue")
            return redirect('login_request')
        
        # Check if user is staff or ICT
        is_authorized = (request.user.is_staff or 
                         hasattr(request.user, 'ict_profile') or 
                         hasattr(request.user, 'staff_profile'))
        
        if not is_authorized:
            messages.error(request, "Only staff and ICT members can access this page")
            return redirect('dashboard')
        
        return view_func(request, *args, **kwargs)
    return wrapper


@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def create(request):
    """Display the create event form (GET only)"""
    
    if request.method == "POST":
        # This should not happen! Form should submit to create_event
        print("ERROR: POST request received in create (GET) view!")
        messages.error(request, "Form submission error. Please try again.")
        return redirect('create')

    """Display the create event form (GET request)"""
    print(f"\n=== CREATE FORM VIEW ===")
    print(f"User: {request.user.username}")
    
    # Check for active session
    active_session = Session.objects.filter(status="active").first()
    if not active_session:
        print("No active session")
        messages.error(request, "No active academic session. Cannot create event.")
        return redirect('dashboard')
    
    # Get default times
    now = timezone.now()
    default_start = (now + timezone.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    default_end = default_start + timezone.timedelta(hours=2)
    
    context = {
        'locations': Location.objects.all(),
        'active_session': active_session,
        'default_start': default_start.strftime("%Y-%m-%dT%H:%M"),
        'default_end': default_end.strftime("%Y-%m-%dT%H:%M"),
        'user_role': "Staff" if hasattr(request.user, 'staff_profile') else "ICT" if hasattr(request.user, 'ict_profile') else None
    }
    
    print(f"Rendering template with {context['locations'].count()} locations")
    return render(request, "attendance/create.html", context)



@login_required
@user_passes_test(is_staff_or_ict, login_url='login_request')
def create_event(request):
    """Process the create event form (POST only)"""
    
    print(f"\n=== CREATE_EVENT VIEW ===")
    print(f"Method: {request.method}")
    print(f"User: {request.user.username}")
    print(f"POST data: {dict(request.POST)}")
    
    if request.method != "POST":
        messages.error(request, "Invalid request method")
        return redirect('create')
    
    # Check for active session
    active_session = Session.objects.filter(status="active").first()
    if not active_session:
        print("ERROR: No active session")
        messages.error(request, "No active academic session. Cannot create event.")
        return redirect('create')
    
    print(f"Active session: {active_session.id} - {active_session.session}")
    
    # Get form data
    name = request.POST.get("event_name", "").strip()
    description = request.POST.get("description", "").strip()
    location_id = request.POST.get("location")
    start_time_str = request.POST.get("start_time")
    end_time_str = request.POST.get("end_time")
    
    print(f"Parsed data:")
    print(f"  Name: {name}")
    print(f"  Description: {description}")
    print(f"  Location ID: {location_id}")
    print(f"  Start time string: {start_time_str}")
    print(f"  End time string: {end_time_str}")
    
    # Validate required fields
    if not name:
        messages.error(request, "Event name is required")
        return redirect('create')
    if not location_id:
        messages.error(request, "Location is required")
        return redirect('create')
    if not start_time_str:
        messages.error(request, "Start time is required")
        return redirect('create')
    if not end_time_str:
        messages.error(request, "End time is required")
        return redirect('create')
    
    try:
        # Parse datetime - FIXED FORMAT
        print("Parsing datetime...")
        start_time = timezone.make_aware(
            datetime.strptime(start_time_str, "%Y-%m-%dT%H:%M")
        )
        end_time = timezone.make_aware(
            datetime.strptime(end_time_str, "%Y-%m-%dT%H:%M")
        )
        
        print(f"Parsed times:")
        print(f"  Start: {start_time}")
        print(f"  End: {end_time}")
        
        # Validate times
        now = timezone.now()
        print(f"Current time: {now}")
        
        if start_time < now:
            print("ERROR: Start time in past")
            messages.error(request, "Start time cannot be in the past")
            return redirect('create')
        
        if end_time <= start_time:
            print("ERROR: End time not after start")
            messages.error(request, "End time must be after start time")
            return redirect('create')
        
        # Check location exists
        try:
            location = Location.objects.get(id=location_id)
            print(f"Location found: {location.name}")
        except Location.DoesNotExist:
            print(f"ERROR: Location {location_id} not found")
            messages.error(request, f"Location with ID {location_id} does not exist")
            return redirect('create')
        
        # Create the event
        print("Creating event...")
        try:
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
             # Store event ID in session for index page
            request.session['recently_created_event'] = event.id
            print(f"SUCCESS: Event created with ID: {event.id}")
            print(f"Event details: {event.name} at {event.location.name}")
            
            messages.success(request, f"Event '{event.name}' created successfully!")
            return redirect('index')
            
        except Exception as e:
            print(f"ERROR creating event object: {str(e)}")
            import traceback
            traceback.print_exc()
            messages.error(request, f"Database error: {str(e)}")
            return redirect('create')
            
    except ValueError as e:
        print(f"ERROR parsing datetime: {str(e)}")
        messages.error(request, f"Invalid date/time format. Please use format: YYYY-MM-DDTHH:MM")
        return redirect('create')
    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        messages.error(request, f"Unexpected error: {str(e)}")
        return redirect('create')


@require_POST
def scan_barcode(request):
    """
    Scan barcode → return a student-shaped payload that the scanner JS can render.
    Student is clocked IN on first scan, OUT on second scan, blocked on third.
    """
    barcode_id = (request.POST.get('barcode_id')
                  or request.POST.get('id_no')
                  or '').strip()

    if not barcode_id:
        return JsonResponse({'success': False, 'code': 'no_barcode',
                             'message': 'Please scan a barcode.'})

    try:
        # ---- 1. Active session ----
        active_session = Session.objects.filter(status='active').first()
        if not active_session:
            return JsonResponse({'success': False, 'code': 'no_active_session',
                                 'message': 'No active academic session.'})

        # ---- 2. Active event now ----
        now = timezone.now()
        event = (AttendanceEvent.objects
                 .filter(session=active_session, is_active=True,
                         start_time__lte=now, end_time__gte=now)
                 .select_related('location', 'session')
                 .first())
        if not event:
            return JsonResponse({'success': False, 'code': 'no_active_event',
                                 'message': 'No event is running right now.'})

        # ---- 3. Student ----
        person = (People.objects
                  .select_related('user', 'department', 'faculty', 'session')
                  .filter(barcode_id=barcode_id, is_active=True)
                  .first())
        if not person:
            return JsonResponse({'success': False, 'code': 'student_not_found',
                                 'message': f'No student matches barcode "{barcode_id}".'})

        # Build the single source of truth for the UI
        student = {
            'user_id':     person.user_id,
            'fullname':    f'{person.firstname} {person.lastname}',
            'barcode_id':  person.barcode_id or '',
            'id_no':       getattr(person, 'id_no', '') or '',
            'department':  person.department.name if person.department else '',
            'faculty':     person.faculty.name    if person.faculty    else '',
            'course':      getattr(person, 'course', '') or '',
            'session':     person.session.session if person.session    else '',
            'gender':      person.gender or '',
            'profile_pic': (request.build_absolute_uri(person.profile_pic.url)
                            if person.profile_pic else ''),
        }

        # ---- 4. Existing record? ----
        record = (AttendanceRecord.objects
                  .filter(event=event, user=person.user)
                  .first())

        if record and record.time_out:
            duration = record.time_out - record.time_in
            return JsonResponse({
                'success': False,
                'code': 'already_completed',
                'message': f'{person.firstname} has already completed attendance.',
                'student':  student,
                'time_in':  record.time_in.strftime('%H:%M:%S'),
                'time_out': record.time_out.strftime('%H:%M:%S'),
                'duration': str(duration).split('.')[0],
            })

        if record:  # clock out
            record.time_out = now
            record.save(update_fields=['time_out'])
            duration = record.time_out - record.time_in
            return JsonResponse({
                'success': True,
                'code': 'time_out',
                'message': f'{person.firstname} clocked out successfully.',
                'student':  student,
                'time_in':  record.time_in.strftime('%H:%M:%S'),
                'time_out': record.time_out.strftime('%H:%M:%S'),
                'duration': str(duration).split('.')[0],
            })

        # clock in
        record = AttendanceRecord.objects.create(
            event=event,
            user=person.user,
            barcode_id=barcode_id,
            time_in=now,
        )
        return JsonResponse({
            'success': True,
            'code': 'time_in',
            'message': f'{person.firstname} clocked in successfully.',
            'student':  student,
            'time_in':  record.time_in.strftime('%H:%M:%S'),
            'time_out': None,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'code': 'server_error',
                             'message': f'System error: {e}'})
    

@require_GET
def get_current_event(request):
    """Return the currently running event, if any."""
    now = timezone.now()
    active_session = Session.objects.filter(status="active").first()
    if not active_session:
        return JsonResponse({'success': False, 'message': 'No active session'})

    event = AttendanceEvent.objects.filter(
        session=active_session,
        is_active=True,
        start_time__lte=now,
        end_time__gte=now,
    ).select_related('location', 'session').first()

    if not event:
        return JsonResponse({'success': False, 'message': 'No active event'})

    return JsonResponse({
        'success': True,
        'event': {
            'id': event.id,
            'name': event.name,
            'location': event.location.name,
            'start_time': event.start_time.strftime('%H:%M'),
            'end_time': event.end_time.strftime('%H:%M'),
        }
    })


@require_POST
def record_attendance(request):
    """Unified attendance recording — accepts barcode_id, id_no, user_id."""
    barcode_id = request.POST.get('barcode_id', '').strip()
    user_id = request.POST.get('user_id')
    id_no = request.POST.get('id_no', '').strip()
    event_id = request.POST.get('event_id')

    if not any([barcode_id, user_id, id_no]):
        return JsonResponse({'success': False,
                             'message': 'Provide barcode, id_no, or user_id'})

    try:
        now = timezone.now()

        # Resolve event
        if event_id:
            try:
                event = AttendanceEvent.objects.get(id=event_id, is_active=True)
            except AttendanceEvent.DoesNotExist:
                return JsonResponse({'success': False, 'message': 'Event not found'})
        else:
            event = AttendanceEvent.objects.filter(
                is_active=True, start_time__lte=now, end_time__gte=now
            ).first()
            if not event:
                return JsonResponse({'success': False,
                                     'message': 'No active event found'})

        if now < event.start_time:
            return JsonResponse({'success': False,
                                 'message': f'Event starts at {event.start_time:%H:%M}'})
        if now > event.end_time:
            return JsonResponse({'success': False, 'message': 'Event has ended'})

        # Resolve student
        person = None
        if barcode_id:
            person = People.objects.filter(barcode_id=barcode_id, is_active=True).first()
        if not person and id_no:
            person = People.objects.filter(id_no=id_no, is_active=True).first()
        if not person and user_id:
            person = People.objects.filter(user_id=user_id, is_active=True).first()

        if not person:
            return JsonResponse({'success': False, 'message': 'Student not found'})

        record = AttendanceRecord.objects.filter(event=event, user=person.user).first()

        if record and record.time_out:
            return JsonResponse({'success': False,
                                 'message': 'Already attended this event',
                                 'already_attended': True})

        if record:
            record.time_out = now
            record.save()
            action, message = 'clock_out', f'{person.firstname} clocked out'
        else:
            record = AttendanceRecord.objects.create(
                event=event,
                user=person.user,
                barcode_id=barcode_id or person.barcode_id,
                id_no=id_no or getattr(person, 'id_no', '') or '',
                time_in=now,
            )
            action, message = 'clock_in', f'{person.firstname} clocked in'

        return JsonResponse({
            'success': True,
            'action': action,
            'message': message,
            'name': f'{person.firstname} {person.lastname}',
            'barcode': person.barcode_id,
            'id_no': getattr(person, 'id_no', ''),
            'department': person.department.name if person.department else 'N/A',
            'faculty': person.faculty.name if person.faculty else 'N/A',
            'session': person.session.session if person.session else 'N/A',
            'profile_pic': (request.build_absolute_uri(person.profile_pic.url)
                            if person.profile_pic else ''),
            'time_in': record.time_in.strftime('%H:%M:%S'),
            'time_out': record.time_out.strftime('%H:%M:%S') if record.time_out else None,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'message': f'Error: {e}'})


