from collections.abc import Callable

import pytest

from app.crawler.pipelines.classification import classify
from app.crawler.spiders.base import JobCandidate


@pytest.fixture
def candidate_factory(
    job_candidate_factory: Callable[..., JobCandidate],
) -> Callable[..., JobCandidate]:
    return job_candidate_factory


@pytest.mark.parametrize(
    "title",
    [
        "Software Engineering Intern",
        "Summer 2026 Data Science Internship",
        "Hardware Engineering Co-op (Fall 2026)",
        "Cybersecurity Apprentice",
        "Undergraduate Research Intern",
    ],
)
def test_positive_title_signals(
    title: str, candidate_factory: Callable[..., JobCandidate]
) -> None:
    classification, reasons = classify(candidate_factory(title))

    assert classification == "internship"
    assert "title_intern_signal" in reasons


def test_structured_intern_signal(
    candidate_factory: Callable[..., JobCandidate],
) -> None:
    classification, reasons = classify(
        candidate_factory(
            "Prime Video Engineering Program", employment_type="Internship"
        )
    )

    assert classification == "internship"
    assert reasons == ["structured_intern_signal"]


def test_department_internship_signal(
    candidate_factory: Callable[..., JobCandidate],
) -> None:
    classification, reasons = classify(
        candidate_factory(
            "Backend Engineering Program", department="Early Careers Internships"
        )
    )

    assert classification == "internship"
    assert reasons == ["structured_intern_signal"]


@pytest.mark.parametrize(
    "title",
    [
        "Senior Software Engineer",
        "Staff Backend Engineer",
        "Engineering Director",
        "VP of Engineering",
        "Internal Communications Manager",
        "International Business Analyst",
        "Internet Systems Architect",
        "Head of Design",
        "Principal Machine Learning Researcher",
        "Internship Coordinator",
        "Intern Recruiter",
    ],
)
def test_exclusion_signals(
    title: str, candidate_factory: Callable[..., JobCandidate]
) -> None:
    classification, _ = classify(candidate_factory(title))

    assert classification == "excluded"


def test_ambiguous_title_is_uncertain(
    candidate_factory: Callable[..., JobCandidate],
) -> None:
    classification, reasons = classify(candidate_factory("Product Design Fellow"))

    assert classification == "uncertain"
    assert reasons == ["no_positive_signal"]
