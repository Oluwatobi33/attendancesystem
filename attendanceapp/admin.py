from django.contrib import admin
from .models import *


# Register your models here.
@admin.register(People)
@admin.register(Location)
@admin.register(Staff)
@admin.register(ICT)
@admin.register(AttendanceEvent)
@admin.register(Course)
@admin.register(Session)
@admin.register(Department)
@admin.register(Faculty)
@admin.register(AttendanceRecord)
class PeopleAdmin(admin.ModelAdmin):
    pass
