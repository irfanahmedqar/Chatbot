"""The document taxonomy is the backbone of the whole workflow. Ordering here
drives the progress stepper, the upload UI, and the compiled verification PDF.
Editing this list is all it takes to add/remove a required document."""
from __future__ import annotations

# Each document type:
#   key            unique slug used in the DB and API
#   label          human name shown in the UI
#   category       grouping / stepper section
#   required       counts toward completion when True
#   allow_multiple candidate may upload several files (e.g. photographs, bonds)
#   attested       needs Gazetted Officer attestation (shown as a badge)
#   hint           short instruction shown under the uploader

DOCUMENT_TYPES = [
    # --- Section 1: Testimonials (Attested by Gazetted Officer) ----------
    {"key": "cnic", "label": "CNIC (Photocopy)", "category": "Testimonials",
     "required": True, "allow_multiple": False, "attested": True,
     "hint": "Front and back of your CNIC, attested by a Gazetted Officer."},
    {"key": "photographs", "label": "Passport-size Photographs (Color)", "category": "Testimonials",
     "required": True, "allow_multiple": True, "attested": True,
     "hint": "Recent color photographs with a plain background."},
    {"key": "academic_certificates", "label": "Academic Certificates", "category": "Testimonials",
     "required": True, "allow_multiple": True, "attested": True,
     "hint": "Photocopies of degrees/certificates, attested."},
    {"key": "experience_certificates", "label": "Experience Certificates", "category": "Testimonials",
     "required": False, "allow_multiple": True, "attested": True,
     "hint": "Optional. Attach if you have prior work experience."},
    {"key": "offer_letter_previous", "label": "Appointment / Offer Letter (Previous Employer)",
     "category": "Testimonials", "required": False, "allow_multiple": False, "attested": True,
     "hint": "Optional. Copy of your latest appointment or offer letter."},
    {"key": "medical_fitness", "label": "Medical Fitness Certificate + Blood Group",
     "category": "Testimonials", "required": True, "allow_multiple": False, "attested": False,
     "hint": "Original certificate. Make sure blood group is clearly stated."},
    {"key": "medical_reports", "label": "Original Medical Reports", "category": "Testimonials",
     "required": True, "allow_multiple": True, "attested": False,
     "hint": "Original lab / medical reports."},

    # --- Section 2: Declarations & Bonds ---------------------------------
    {"key": "undertaking", "label": "Undertaking", "category": "Declarations",
     "required": True, "allow_multiple": False, "attested": False,
     "hint": "Signed undertaking form."},
    {"key": "undertaking_ipr", "label": "Undertaking (IPR)", "category": "Declarations",
     "required": True, "allow_multiple": False, "attested": False,
     "hint": "Signed Intellectual Property Rights undertaking."},
    {"key": "guarantee_bonds", "label": "Guarantee Bonds (2 Nos.)", "category": "Declarations",
     "required": True, "allow_multiple": True, "attested": False,
     "hint": "Upload both guarantee bonds."},

    # --- Section 3: Insurance & Allowances -------------------------------
    {"key": "group_life_insurance", "label": "Group Life Insurance Form", "category": "Insurance & Allowances",
     "required": True, "allow_multiple": False, "attested": False,
     "hint": "Completed group life insurance form."},
    {"key": "medical_health_insurance", "label": "Medical Health Insurance Form",
     "category": "Insurance & Allowances", "required": True, "allow_multiple": False, "attested": False,
     "hint": "Completed medical health insurance form."},
    {"key": "covid_certificate", "label": "Covid-19 Certificate (Copy)", "category": "Insurance & Allowances",
     "required": True, "allow_multiple": False, "attested": False,
     "hint": "Copy of your Covid-19 vaccination certificate."},
    {"key": "vehicle_allowance", "label": "Car / Motorcycle Allowance Form",
     "category": "Insurance & Allowances", "required": False, "allow_multiple": False, "attested": False,
     "hint": "Optional. Only if you are opting for a vehicle allowance."},
]

DOC_BY_KEY = {d["key"]: d for d in DOCUMENT_TYPES}

# Ordered category list (for the stepper) preserving first-seen order.
CATEGORIES: list[str] = []
for _d in DOCUMENT_TYPES:
    if _d["category"] not in CATEGORIES:
        CATEGORIES.append(_d["category"])

REQUIRED_KEYS = [d["key"] for d in DOCUMENT_TYPES if d["required"]]


def is_valid_key(key: str) -> bool:
    return key in DOC_BY_KEY


def documents_in_category(category: str):
    return [d for d in DOCUMENT_TYPES if d["category"] == category]
