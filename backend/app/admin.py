from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Company, Placement, Submission, TimeLog, User


@admin.register(User)
class OjtUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("OJT role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("OJT role", {"fields": ("role",)}),)
    list_display = ("username", "first_name", "last_name", "role", "is_staff")
    list_filter = UserAdmin.list_filter + ("role",)


admin.site.register([Company, Placement, TimeLog, Submission])
