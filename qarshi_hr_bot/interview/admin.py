from django.contrib import admin

from .models import InterviewSession


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "job_title", "stage", "completed", "created_at")
    list_filter = ("stage", "completed", "job_title")
    readonly_fields = ("transcript", "extracted", "answers", "jd_questions")
