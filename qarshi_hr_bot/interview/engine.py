"""Interview flow engine.

Drives the conversation through four stages:
  intro  -> jd (generic JD-based questions) -> personal -> done

Salary logic: if the candidate says they are NOT currently employed, the bot
skips 'current company' and marks current salary as N/A, going straight to the
expected salary question.
"""
from django.conf import settings

from . import ollama_client, prompts
from .excel_export import export_session

NUM_JD_QUESTIONS = 5

# Keys, in personal-stage order, from prompts.PERSONAL_QUESTIONS
_PQ = prompts.PERSONAL_QUESTIONS

# Personal keys for which a smart follow-up is allowed (open-ended answers only).
# Structured fields (name, email, phone, salary, yes/no, etc.) never trigger one.
FOLLOWUP_KEYS = {"highest_education", "years_of_experience", "current_company"}


def _maybe_followup(question, answer):
    """Ask the model if the answer is adequate; return ONE follow-up or None."""
    messages = [
        {"role": "system", "content": prompts.SYSTEM_PERSONA},
        {"role": "user", "content": prompts.FOLLOWUP_PROMPT.format(
            question=question, answer=answer)},
    ]
    try:
        data = ollama_client.chat_json(messages)
    except ollama_client.OllamaError:
        return None  # if the model is unreachable, just move on
    if data.get("adequate") is False:
        fu = (data.get("followup") or "").strip()
        return fu or None
    return None


import re


def _looks_negative(text):
    """True if the candidate indicated they are NOT currently employed.

    Uses whole-word matching so answers like "I am working now" or "you know"
    are not misread as a "no".
    """
    t = (text or "").strip().lower()
    if not t:
        return False
    if re.match(r"^\s*(yes|yeah|yep|yup|currently|employed)\b", t):
        return False
    words = re.findall(r"[a-z']+", t)
    if "no" in words or "nope" in words or "unemployed" in words or "jobless" in words:
        return True
    phrases = ["not employed", "not working", "currently not", "no i am not",
               "not currently", "in between jobs", "without a job", "looking for"]
    return any(ph in t for ph in phrases)


def start_session(session):
    """Generate JD questions and return the intro message."""
    session.jd_questions = _generate_jd_questions(session.job_title, session.job_description)
    intro = prompts.INTRO_MESSAGE.format(title=session.job_title)
    session.stage = session.STAGE_INTRO
    session.add_turn("assistant", intro)
    session.save()
    return intro


def _generate_jd_questions(title, jd):
    messages = [
        {"role": "system", "content": prompts.SYSTEM_PERSONA},
        {"role": "user", "content": prompts.JD_QUESTION_PROMPT.format(
            title=title, jd=jd, n=NUM_JD_QUESTIONS)},
    ]
    try:
        data = ollama_client.chat_json(messages)
        qs = data.get("questions", [])
        qs = [q.strip() for q in qs if isinstance(q, str) and q.strip()]
        if qs:
            return qs[:NUM_JD_QUESTIONS]
    except ollama_client.OllamaError:
        pass
    # Fallback generic questions if the model is unreachable / misbehaves.
    return [
        f"What interests you about this {title} role at Qarshi?",
        "Can you walk me through your most relevant experience for this position?",
        "What do you consider your key strengths for this kind of work?",
        "Can you describe a challenge you handled well in a previous role?",
        "Why are you looking to make a move at this time?",
    ]


def _current_personal_question(session):
    """Return (key, text) for the current personal question, applying salary logic."""
    idx = session.personal_index
    while idx < len(_PQ):
        key, text = _PQ[idx]
        # Salary/company logic based on employment status
        if key in ("current_company", "current_salary"):
            if _looks_negative(session.answers.get("currently_employed", "")):
                # Skip and record N/A
                if key == "current_company":
                    session.answers[key] = "N/A (not currently employed)"
                if key == "current_salary":
                    session.answers[key] = "N/A (not currently employed)"
                idx += 1
                continue
        return idx, key, text
    return None, None, None


def handle_message(session, user_text):
    """Advance the interview by one user message. Returns the bot's reply."""
    session.add_turn("user", user_text)

    # ---- INTRO -> first JD question ----
    if session.stage == session.STAGE_INTRO:
        session.stage = session.STAGE_JD
        session.jd_index = 0
        reply = _ask_jd(session)
        return _finish(session, reply)

    # ---- JD stage ----
    if session.stage == session.STAGE_JD:
        session.answers.setdefault("jd", {})
        q = session.jd_questions[session.jd_index]
        fu_id = f"jd:{session.jd_index}"

        if session.pending_fu == fu_id:
            # this message answers a follow-up -> append and advance
            session.answers["jd"][q] = f'{session.answers["jd"].get(q, "")} | {user_text}'
            session.pending_fu = ""
        else:
            session.answers["jd"][q] = user_text
            fu = _maybe_followup(q, user_text)
            if fu:
                session.pending_fu = fu_id
                return _finish(session, fu)  # ask follow-up, do not advance

        session.jd_index += 1
        if session.jd_index < len(session.jd_questions):
            reply = _ask_jd(session)
        else:
            session.stage = session.STAGE_PERSONAL
            session.personal_index = 0
            reply = _ask_personal(session, first=True)
        return _finish(session, reply)

    # ---- PERSONAL stage ----
    if session.stage == session.STAGE_PERSONAL:
        idx, key, qtext = _current_personal_question(session)
        if key is not None:
            if session.pending_fu == key:
                # answering a follow-up -> append and advance
                session.answers[key] = f"{session.answers.get(key, '')} | {user_text}"
                session.pending_fu = ""
                session.personal_index = idx + 1
            else:
                session.answers[key] = user_text
                fu = _maybe_followup(qtext, user_text) if key in FOLLOWUP_KEYS else None
                if fu:
                    session.pending_fu = key
                    return _finish(session, fu)  # ask follow-up, do not advance
                session.personal_index = idx + 1
        # ask next (salary logic may skip some)
        reply = _ask_personal(session)
        if reply is None:
            return _complete(session)
        return _finish(session, reply)

    # ---- DONE ----
    return _finish(session, prompts.CLOSING_MESSAGE)


def _ask_jd(session):
    q = session.jd_questions[session.jd_index]
    n = session.jd_index + 1
    total = len(session.jd_questions)
    return f"({n}/{total}) {q}"


def _ask_personal(session, first=False):
    idx, key, text = _current_personal_question(session)
    if key is None:
        return None
    session.personal_index = idx  # ensure pointer is at the question we ask
    prefix = "Now a few quick questions about you.\n\n" if first else ""
    return prefix + text


def _complete(session):
    """Run extraction, export Excel, close out."""
    extracted = _extract_fields(session)
    session.extracted = extracted
    session.stage = session.STAGE_DONE
    session.completed = True
    path = export_session(session)
    session.export_path = str(path)
    session.add_turn("assistant", prompts.CLOSING_MESSAGE)
    session.save()
    return prompts.CLOSING_MESSAGE


def _clean_raw(value):
    """Fallback cleaner used only if the model is unreachable.

    Answers may contain two halves joined by ' | ' (original + follow-up).
    Keep the more informative (longer) half and trim filler.
    """
    if not value:
        return ""
    parts = [p.strip() for p in str(value).split("|") if p.strip()]
    if not parts:
        return ""
    best = max(parts, key=len)
    return best.strip()


def _raw_answers_block(session):
    """Human-readable list of the raw answers to feed the extractor."""
    a = session.answers
    labels = [
        ("candidate_name", "Full name"),
        ("email", "Email"),
        ("phone", "Phone"),
        ("city_of_residence", "City of residence"),
        ("highest_education", "Highest education"),
        ("years_of_experience", "Years of experience"),
        ("currently_employed", "Currently employed?"),
        ("current_company", "Current company & role"),
        ("current_salary", "Current salary"),
        ("expected_salary", "Expected salary"),
        ("notice_period", "Notice period"),
    ]
    lines = [f"- {label}: {a.get(key, '')}" for key, label in labels]
    jd = a.get("jd", {})
    if jd:
        lines.append("- Job-specific Q&A:")
        for q, ans in jd.items():
            lines.append(f"    Q: {q}\n    A: {ans}")
    return "\n".join(lines)


def _extract_fields(session):
    """Ask the model to normalise the raw answers into clean structured fields.

    The model output is PREFERRED (it removes filler, typos and ' | ' duplicates).
    We only fall back to the cleaned raw answers if the model is unreachable or
    leaves a field blank.
    """
    messages = [
        {"role": "system", "content": prompts.SYSTEM_PERSONA},
        {"role": "user", "content": prompts.EXTRACTION_PROMPT.format(
            answers=_raw_answers_block(session))},
    ]
    try:
        data = ollama_client.chat_json(messages)
    except ollama_client.OllamaError:
        data = {}

    a = session.answers
    emp_raw = a.get("currently_employed", "")
    emp_norm = "No" if _looks_negative(emp_raw) else ("Yes" if emp_raw.strip() else "")
    not_employed = emp_norm == "No"

    def pick(key):
        """Prefer the model's clean value; fall back to the cleaned raw answer."""
        return (data.get(key, "") or "").strip() or _clean_raw(a.get(key, ""))

    merged = {
        "candidate_name": pick("candidate_name"),
        "email": pick("email"),
        "phone": pick("phone"),
        "city_of_residence": pick("city_of_residence"),
        "highest_education": pick("highest_education"),
        "years_of_experience": pick("years_of_experience"),
        "currently_employed": emp_norm or data.get("currently_employed", ""),
        "current_company": "" if not_employed else pick("current_company"),
        "current_designation": "" if not_employed else (data.get("current_designation", "") or "").strip(),
        "current_salary": "N/A (not employed)" if not_employed else pick("current_salary"),
        "expected_salary": pick("expected_salary"),
        "notice_period": pick("notice_period"),
        "jd_answers_summary": data.get("jd_answers_summary", ""),
        "overall_summary": data.get("overall_summary", ""),
        "recommendation": data.get("recommendation", ""),
    }
    return merged


def _finish(session, reply):
    session.add_turn("assistant", reply)
    session.save()
    return reply
