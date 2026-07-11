"""Data models: a Session holds the whole interview; extracted fields live on it."""
from django.db import models


class InterviewSession(models.Model):
    STAGE_INTRO = "intro"
    STAGE_JD = "jd"
    STAGE_PERSONAL = "personal"
    STAGE_DONE = "done"
    STAGE_CHOICES = [
        (STAGE_INTRO, "Introduction"),
        (STAGE_JD, "JD Questions"),
        (STAGE_PERSONAL, "Personal Questions"),
        (STAGE_DONE, "Completed"),
    ]

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    job_title = models.CharField(max_length=200)
    job_description = models.TextField()

    stage = models.CharField(max_length=20, choices=STAGE_CHOICES, default=STAGE_INTRO)

    # Generated JD questions and progress pointers
    jd_questions = models.JSONField(default=list)     # list[str]
    jd_index = models.IntegerField(default=0)
    personal_index = models.IntegerField(default=0)

    # Raw collected answers keyed by question key / index
    answers = models.JSONField(default=dict)          # dict
    transcript = models.JSONField(default=list)       # list[{"role","content"}]

    # Structured, extracted fields (filled at the end)
    extracted = models.JSONField(default=dict, blank=True)
    completed = models.BooleanField(default=False)
    export_path = models.CharField(max_length=500, blank=True, default="")
    # identifier of the question awaiting a follow-up answer ("" = none)
    pending_fu = models.CharField(max_length=50, blank=True, default="")

    def add_turn(self, role, content):
        self.transcript.append({"role": role, "content": content})

    def transcript_text(self):
        lines = []
        for t in self.transcript:
            who = {"assistant": "HR", "user": "Candidate"}.get(t["role"], t["role"])
            lines.append(f"{who}: {t['content']}")
        return "\n".join(lines)

    def __str__(self):
        name = self.extracted.get("candidate_name") or "Unknown"
        return f"[{self.id}] {name} - {self.job_title} ({self.stage})"
