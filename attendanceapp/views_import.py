# api/views_import.py
import json
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from attendanceapp import views_import    # ← you already added this
from attendanceapp.models import (
    Department, Faculty, People, Session,
)

logger = logging.getLogger(__name__)
User = get_user_model()


# ==================================================================
# Helpers
# ==================================================================
def _authorized(request):
    expected = getattr(settings, 'JUPEB_INGEST_API_KEY', '')
    if not expected:
        return False
    auth = request.headers.get('Authorization', '')
    token = auth[7:].strip() if auth.startswith('Bearer ') else request.headers.get('X-Api-Key', '').strip()
    return token == expected


def _get_or_create_department(name):
    name = (name or '').strip() or 'Unassigned'
    dept, _ = Department.objects.get_or_create(name=name)
    return dept


def _get_or_create_faculty(name):
    name = (name or '').strip() or 'Unassigned'
    fac, _ = Faculty.objects.get_or_create(name=name)
    return fac


def _get_or_create_session(data):
    if not data:
        return None
    sid = data.get('jupeb_session_id')
    if not sid:
        return None
    session, _ = Session.objects.update_or_create(
        # the attendance Session model has year + session + status only
        # we can't store jupeb_session_id — use the name as the key
        session=data.get('session', ''),
        defaults={
            'year':   data.get('year', 2025),
            'status': data.get('status', 'inactive'),
        },
    )
    return session


def _generate_barcode_id(existing_ids, matric_number):
    """
    Prefer matric_number; fall back to a sequential code.
    Ensures uniqueness against existing_ids (set of str).
    """
    candidate = (matric_number or '').strip()
    if candidate and candidate not in existing_ids:
        return candidate

    i = 1
    while True:
        code = f"STU{i:06d}"
        if code not in existing_ids:
            return code
        i += 1


# ==================================================================
# Endpoint
# ==================================================================
@csrf_exempt
@require_POST
def import_people(request):
    """
    POST /api/people/import/
    Body:
      {
        "jupeb_candidate_id": ...,
        "email": ..., "firstname": ..., "lastname": ...,
        "phone": ..., "address": ..., "city": ..., "state": ...,
        "country": ..., "dob": ..., "gender": ...,
        "matric_number": ...,
        "department": "Computer Science",
        "faculty":    "Science & Technology",
        "session": {"jupeb_session_id": 3, "session": "2026/2027", "year": 2026, "status": "active"},
        "password_hash": "...",
        "is_active": true
      }
    """
    if not _authorized(request):
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as e:
        logger.warning(f"IMPORT 400: invalid JSON — {e}")
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    email = (payload.get('email') or '').strip().lower()
    if not email:
        return JsonResponse({'error': 'email is required'}, status=400)

    jupeb_id = payload.get('jupeb_candidate_id')
    if not jupeb_id:
        return JsonResponse({'error': 'jupeb_candidate_id is required'}, status=400)

    logger.info(f"IMPORT {email}: matric={payload.get('matric_number')!r} dept={payload.get('department')!r}")

    try:
        with transaction.atomic():
            # ---- 1. User ----
            user = User.objects.filter(email__iexact=email).first()
            if not user:
                username = email
                i = 1
                while User.objects.filter(username=username).exists():
                    username = f"{email}+{i}"
                    i += 1
                user = User.objects.create_user(username=username, email=email)
                user.set_unusable_password()
                user.save(update_fields=['password'])

            # Apply password hash from jupeb
            password_hash = payload.get('password_hash') or ''
            if password_hash and user.password != password_hash:
                user.password = password_hash
                user.save(update_fields=['password'])

            # ---- 2. Department & Faculty ----
            department = _get_or_create_department(payload.get('department'))
            faculty    = _get_or_create_faculty(payload.get('faculty'))

            # ---- 3. Session (optional) ----
            session = _get_or_create_session(payload.get('session'))

            # ---- 4. People ----
            # barcode_id: generate if new, preserve if existing
            existing_person = People.objects.filter(user=user).first()
            if existing_person and existing_person.barcode_id:
                barcode_id = existing_person.barcode_id
            else:
                all_ids = set(People.objects.exclude(barcode_id__isnull=True).values_list('barcode_id', flat=True))
                barcode_id = _generate_barcode_id(all_ids, payload.get('matric_number'))

            person, created = People.objects.update_or_create(
                user=user,
                defaults={
                    'department':  department,
                    'faculty':     faculty,
                    'session':     session,
                    'email':       email,
                    'firstname':   (payload.get('firstname') or '')[:50],
                    'lastname':    (payload.get('lastname') or '')[:50],
                    'phone':       (payload.get('phone') or '+0000000000')[:17],
                    'address':     (payload.get('address') or 'N/A')[:150],
                    'country':     (payload.get('country') or 'Nigeria')[:50],
                    'city':        (payload.get('city') or 'N/A')[:50],
                    'state':       (payload.get('state') or 'N/A')[:50],
                    'dob':         payload.get('dob') or None,
                    'gender':      payload.get('gender') or 'Other',
                    'barcode_id':  barcode_id,
                    'is_active':   bool(payload.get('is_active', True)),
                },
            )

    except Exception as e:
        logger.exception(f"IMPORT 500: create failed for {email} — {e}")
        return JsonResponse({'error': f'create failed: {e}'}, status=500)

    logger.info(
        f"IMPORT: {'created' if created else 'updated'} {email} "
        f"barcode={person.barcode_id!r} dept={department.name!r}"
    )

    return JsonResponse(
        {
            'status':       'created' if created else 'updated',
            'user_id':      user.pk,
            'person_id':    person.pk,
            'barcode_id':   person.barcode_id,
            'email':        person.email,
            'department':   person.department.name,
            'faculty':      person.faculty.name,
        },
        status=201 if created else 200,
    )