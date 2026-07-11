"""Export interview results into a structured Excel workbook.

One workbook (candidates.xlsx) accumulates all candidates as rows under a fixed
set of structured headers.
"""
from datetime import datetime

from django.conf import settings
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# The structured fields (Excel column headers), in order.
HEADERS = [
    ("id", "Session ID"),
    ("interview_date", "Interview Date"),
    ("job_title", "Applied Position"),
    ("candidate_name", "Candidate Name"),
    ("email", "Email"),
    ("phone", "Phone"),
    ("city_of_residence", "City of Residence"),
    ("highest_education", "Highest Education"),
    ("years_of_experience", "Years of Experience"),
    ("currently_employed", "Currently Employed"),
    ("current_company", "Current Company"),
    ("current_designation", "Current Designation"),
    ("current_salary", "Current Salary"),
    ("expected_salary", "Expected Salary"),
    ("notice_period", "Notice Period"),
    ("jd_answers_summary", "JD Answers Summary"),
    ("overall_summary", "Overall Summary"),
    ("recommendation", "Recommendation"),
]

MASTER_FILE = "candidates.xlsx"

_HEADER_FILL = PatternFill("solid", fgColor="ED1C24")   # Qarshi red
_HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
_THIN = Side(style="thin", color="CCCCCC")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _row_from_session(session):
    e = session.extracted or {}
    return {
        "id": session.id,
        "interview_date": session.created_at.strftime("%Y-%m-%d %H:%M") if session.created_at else datetime.now().strftime("%Y-%m-%d %H:%M"),
        "job_title": session.job_title,
        "candidate_name": e.get("candidate_name", ""),
        "email": e.get("email", ""),
        "phone": e.get("phone", ""),
        "city_of_residence": e.get("city_of_residence", ""),
        "highest_education": e.get("highest_education", ""),
        "years_of_experience": e.get("years_of_experience", ""),
        "currently_employed": e.get("currently_employed", ""),
        "current_company": e.get("current_company", ""),
        "current_designation": e.get("current_designation", ""),
        "current_salary": e.get("current_salary", ""),
        "expected_salary": e.get("expected_salary", ""),
        "notice_period": e.get("notice_period", ""),
        "jd_answers_summary": e.get("jd_answers_summary", ""),
        "overall_summary": e.get("overall_summary", ""),
        "recommendation": e.get("recommendation", ""),
    }


def _style_header(ws):
    for col, (_key, label) in enumerate(HEADERS, start=1):
        c = ws.cell(row=1, column=col, value=label)
        c.fill = _HEADER_FILL
        c.font = _HEADER_FONT
        c.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
        c.border = _BORDER
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 30
    widths = [10, 17, 20, 20, 24, 16, 16, 26, 14, 16, 20, 20, 16, 16, 14, 40, 40, 24]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w


def _append_row(ws, row_dict, r):
    for col, (key, _label) in enumerate(HEADERS, start=1):
        c = ws.cell(row=r, column=col, value=row_dict.get(key, ""))
        c.alignment = Alignment(vertical="top", wrap_text=True)
        c.border = _BORDER


def export_session(session):
    """Append this session to the master workbook. Returns the file path."""
    settings.EXPORT_DIR.mkdir(exist_ok=True)
    path = settings.EXPORT_DIR / MASTER_FILE
    row = _row_from_session(session)

    expected = [label for _key, label in HEADERS]
    if path.exists():
        wb = load_workbook(path)
        ws = wb["Candidates"] if "Candidates" in wb.sheetnames else wb.active
        current = [c.value for c in ws[1]][:len(expected)]
        if current != expected:
            # Header layout changed (e.g. after an upgrade). Archive the old file
            # so old rows are not misaligned, and start a fresh workbook.
            backup = path.with_name(
                f"candidates_backup_{datetime.now():%Y%m%d_%H%M%S}.xlsx")
            path.replace(backup)
            wb = Workbook()
            ws = wb.active
            ws.title = "Candidates"
            _style_header(ws)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Candidates"
        _style_header(ws)

    next_row = ws.max_row + 1
    if next_row < 2:
        next_row = 2
    _append_row(ws, row, next_row)
    wb.save(path)
    return path


def create_template(path):
    """Write an empty, styled template workbook (headers only)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Candidates"
    _style_header(ws)
    note = wb.create_sheet("README")
    note["A1"] = "Qarshi AI Recruiter - Candidate Data"
    note["A1"].font = Font(bold=True, size=13)
    lines = [
        "",
        "Each row in the 'Candidates' sheet is one screening interview.",
        "The chatbot fills these fields automatically after every interview.",
        "",
        "Notes:",
        "- 'Currently Employed' = Yes / No.",
        "- If a candidate is NOT employed, 'Current Company' and 'Current Designation'",
        "  are left blank and 'Current Salary' is 'N/A (not employed)'.",
        "- Values are normalised/cleaned by the AI, not raw candidate text.",
        "- 'Recommendation' is the bot's suggestion: Shortlist / Maybe / Reject.",
    ]
    for i, line in enumerate(lines, start=2):
        note[f"A{i}"] = line
    note.column_dimensions["A"].width = 80
    wb.save(path)
    return path
