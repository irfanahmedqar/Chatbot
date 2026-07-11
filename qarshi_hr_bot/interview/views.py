"""Views: a setup page (paste JD), the chat page, and a JSON message endpoint."""
from django.http import JsonResponse, HttpResponse, FileResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from . import engine
from .models import InterviewSession
from .excel_export import MASTER_FILE
from django.conf import settings


def setup(request):
    """Landing page: recruiter pastes the job title + JD to start an interview."""
    if request.method == "POST":
        title = request.POST.get("job_title", "").strip() or "Open Position"
        jd = request.POST.get("job_description", "").strip()
        session = InterviewSession.objects.create(job_title=title, job_description=jd)
        engine.start_session(session)
        return redirect("chat", session_id=session.id)
    return render(request, "interview/setup.html")


def chat(request, session_id):
    session = get_object_or_404(InterviewSession, id=session_id)
    return render(request, "interview/chat.html", {
        "session": session,
        "transcript": session.transcript,
    })


@require_POST
def message(request, session_id):
    session = get_object_or_404(InterviewSession, id=session_id)
    user_text = (request.POST.get("message") or "").strip()
    if not user_text:
        return JsonResponse({"error": "empty message"}, status=400)
    reply = engine.handle_message(session, user_text)
    return JsonResponse({
        "reply": reply,
        "stage": session.stage,
        "completed": session.completed,
    })


def download_master(request):
    path = settings.EXPORT_DIR / MASTER_FILE
    if not path.exists():
        raise Http404("No interviews have been recorded yet.")
    return FileResponse(open(path, "rb"), as_attachment=True, filename=MASTER_FILE)
