from django.core.management.base import BaseCommand
from django.db import transaction
from attendanceapp.models import Session

class Command(BaseCommand):
    help = "Activate one academic session (deactivates all others)."

    def add_arguments(self, parser):
        parser.add_argument("session", help="e.g. 2025/2026")
        parser.add_argument("--create", action="store_true",
                            help="Create the session if it doesn't exist.")

    def handle(self, *args, session, create, **opts):
        with transaction.atomic():
            obj = Session.objects.filter(session=session).first()
            if not obj:
                if not create:
                    self.stderr.write(self.style.ERROR(
                        f"Session '{session}' not found. Use --create to add it."
                    ))
                    return
                obj = Session.objects.create(session=session, status="active")
            Session.objects.exclude(pk=obj.pk).update(status="inactive")
            obj.status = "active"
            obj.save(update_fields=["status"])
        self.stdout.write(self.style.SUCCESS(f"Active session: {session}"))