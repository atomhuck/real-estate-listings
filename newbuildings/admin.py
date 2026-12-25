from django.contrib import admin

from .models import *


class LayoutInline(admin.TabularInline):
    model = Layout
    max_num = 8
    extra = 0


class DescriptionBuildInline(admin.StackedInline):
    model = DescriptionBuild
    extra = 1
    max_num = 1


class BuildingImageAdmin(admin.ModelAdmin):
    pass


class BuildingImageInline(admin.StackedInline):
    model = BuildingImage
    max_num = 10
    extra = 0


class BuildingAdmin(admin.ModelAdmin):
    inlines = [BuildingImageInline, DescriptionBuildInline, LayoutInline]


class PersonAdmin(admin.ModelAdmin):
    search_fields = ('lastname', 'name', 'middle_name', 'phone_number')
    fields = ('lastname', 'name', 'middle_name', 'phone_number', 'from_email')


admin.site.register(Building, BuildingAdmin)
admin.site.register(Person, PersonAdmin)
