from django.contrib import admin
from .models import *
# Register your models here.
@admin.register(People)
@admin.register(Location)
@admin.register(Staff)
@admin.register(ICT)
class PeopleAdmin(admin.ModelAdmin):
    pass




