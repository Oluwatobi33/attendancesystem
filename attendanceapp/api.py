# attendance/api.py
from rest_framework import serializers, viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from django.utils import timezone
from .models import AttendanceEvent, AttendanceRecord, People


# ---------- Serializers ----------
class PeopleSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = People
        fields = [
            'id', 'barcode_id', 'firstname', 'lastname', 'full_name',
            'email', 'phone', 'gender', 'department', 'faculty',
            'session', 'is_active',
        ]

    def get_full_name(self, obj):
        return obj.get_full_name()


class AttendanceRecordSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.people_profile.get_full_name', read_only=True)
    id_no = serializers.CharField(read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = ['id', 'event', 'user', 'full_name', 'id_no',
                  'time_in', 'time_out']


class AttendanceEventSerializer(serializers.ModelSerializer):
    records_count = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceEvent
        fields = [
            'id', 'name', 'description', 'location', 'session',
            'start_time', 'end_time', 'is_active', 'records_count',
        ]

    def get_records_count(self, obj):
        return obj.records.count()


# ---------- ViewSets ----------
class AttendanceEventViewSet(viewsets.ModelViewSet):
    queryset = AttendanceEvent.objects.all().order_by('-start_time')
    serializer_class = AttendanceEventSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @action(detail=False, methods=['get'], url_path='active')
    def active(self, request):
        """GET /api/events/active/ — the currently running event."""
        now = timezone.now()
        event = self.get_queryset().filter(
            is_active=True,
            start_time__lte=now,
            end_time__gte=now,
        ).first()
        if not event:
            return Response({'detail': 'No active event'}, status=404)
        return Response(self.get_serializer(event).data)


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    queryset = AttendanceRecord.objects.all().order_by('-time_in')
    serializer_class = AttendanceRecordSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        event_id = self.request.query_params.get('event')
        if event_id:
            qs = qs.filter(event_id=event_id)
        return qs

    @action(detail=False, methods=['post'], url_path='scan')
    def scan(self, request):
        """
        POST /api/records/scan/
        body: { "event_id": 1, "id_no": "P0520" }
        Clock-in or clock-out a person.
        """
        from django.contrib.auth.models import User

        event_id    = request.data.get('event_id')
        barcode_id  = request.data.get('barcode_id') or request.data.get('id_no')

        if not (event_id and barcode_id):
            return Response({'detail': 'event_id and barcode_id required'},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            event = AttendanceEvent.objects.get(id=event_id, is_active=True)
            person = People.objects.get(barcode_id=barcode_id)
        except (AttendanceEvent.DoesNotExist, People.DoesNotExist):
            return Response({'detail': 'Event or person not found'},
                            status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        if not (event.start_time <= now <= event.end_time):
            return Response({'detail': 'Outside event window'},
                            status=status.HTTP_400_BAD_REQUEST)

        user = person.user
        record = AttendanceRecord.objects.filter(event=event, user=user).first()

        if record and record.time_out:
            return Response({'detail': 'Already clocked in and out'},
                            status=status.HTTP_400_BAD_REQUEST)

        if record and not record.time_out:
            record.time_out = now
            record.save()
            return Response({'action': 'clock_out',
                             'time_out': record.time_out,
                             'full_name': person.get_full_name()})

        record = AttendanceRecord.objects.create(
            event=event, user=user, barcode_id=barcode_id
        )
        return Response({'action': 'clock_in',
                         'time_in': record.time_in,
                         'full_name': person.get_full_name()},
                        status=status.HTTP_201_CREATED)


class PeopleViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only for external apps. Use admin UI for editing."""
    queryset = People.objects.filter(is_active=True)
    serializer_class = PeopleSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = People.objects.filter(is_active=True).select_related(
            'department', 'faculty', 'session', 'user'
        )
        # ?logged_in=yes / no
        logged = self.request.query_params.get('logged_in')
        if logged == 'yes':
            qs = qs.filter(user__last_login__isnull=False)
        elif logged == 'no':
            qs = qs.filter(user__last_login__isnull=True)
        return qs

    @action(detail=False, methods=['get'], url_path='by-id')
    def by_id(self, request):
        """GET /api/people/by-id/?barcode_id=P0520"""
        barcode_id = (request.query_params.get('barcode_id')
                    or request.query_params.get('id_no'))       # accept legacy name too
        if not barcode_id:
            return Response({'detail': 'barcode_id required'}, status=400)
        try:
            p = People.objects.get(barcode_id=barcode_id)
        except People.DoesNotExist:
            return Response({'detail': 'Not found'}, status=404)
        return Response(self.get_serializer(p).data)

    @action(detail=False, methods=['get'], url_path='present-today')
    def present_today(self, request):
        """GET /api/people/present-today/?event_id=1"""
        event_id = request.query_params.get('event_id')
        qs = AttendanceRecord.objects.all()
        if event_id:
            qs = qs.filter(event_id=event_id)
        user_ids = qs.filter(time_in__date=timezone.now().date()) \
                    .values_list('user_id', flat=True).distinct()
        people = People.objects.filter(user_id__in=user_ids).select_related(
            'department', 'faculty', 'session', 'user'
        )
        return Response(self.get_serializer(people, many=True).data)