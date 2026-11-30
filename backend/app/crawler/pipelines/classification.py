import re

from app.crawler.spiders.base import JobCandidate

POSITIVE_TITLE_RE = re.compile(
    r"\b(intern|internship|interns|trainee|apprentice|co-?op|summer analyst|research intern)\b",
    re.IGNORECASE,
)
FALSE_POSITIVE_RE = re.compile(
    r"\b(internal|international|internet|internship (coordinator|program manager|lead)|intern(ship)? mentor)\b",
    re.IGNORECASE,
)
SENIOR_RE = re.compile(
    r"\b(senior|sr\.?|lead|manager|director|principal|staff|vp|vice president|head)\b",
    re.IGNORECASE,
)
PEOPLE_OPS_RE = re.compile(
    r"\b(recruiter|recruiting|talent|people ops|hr|program manager|coordinator)\b",
    re.IGNORECASE,
)
STRUCTURED_INTERN_RE = re.compile(
    r"^\s*(intern|internship|internships|co-?op)\s*$", re.IGNORECASE
)
EARLY_CAREERS_INTERNSHIP_RE = re.compile(
    r"\b(internship|interns|early[- ]careers?(?:\s+interns(?:hips?)?)?)\b",
    re.IGNORECASE,
)


def classify(candidate: JobCandidate) -> tuple[str, list[str]]:
    title = candidate.title or ""
    employment_type = candidate.employment_type or ""
    department = candidate.department or ""
    structured_positive = bool(
        STRUCTURED_INTERN_RE.match(employment_type)
        or EARLY_CAREERS_INTERNSHIP_RE.search(department)
    )
    title_positive = bool(POSITIVE_TITLE_RE.search(title))
    positives: list[str] = []
    negatives: list[str] = []

    if structured_positive:
        positives.append("structured_intern_signal")
    if title_positive:
        positives.append("title_intern_signal")
    if FALSE_POSITIVE_RE.search(title) and not structured_positive:
        negatives.append("false_positive_title")
    if SENIOR_RE.search(title):
        negatives.append("senior_or_lead_role")
    if PEOPLE_OPS_RE.search(title) and (
        title_positive or "intern" in department.lower()
    ):
        negatives.append("recruiter_or_people_ops_role")

    if negatives:
        return "excluded", positives + negatives
    if not positives:
        return "uncertain", ["no_positive_signal"]
    return "internship", positives
