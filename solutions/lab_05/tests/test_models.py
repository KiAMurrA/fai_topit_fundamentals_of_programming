"""Модульные тесты моделей предметной области."""
from datetime import date

import pytest

from course_tracker.exceptions import ValidationError
from course_tracker.models import Laboratory, Student, Submission, SubmissionStatus


# --- студент ---------------------------------------------------------------
def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.active is True


@pytest.mark.parametrize(
    "student_id, full_name",
    [("", "Анна Смирнова"), ("s 001", "Анна Смирнова"), ("s001", ""), ("s001", "   ")],
)
def test_student_rejects_empty_id_or_name(student_id, full_name):
    with pytest.raises(ValidationError):
        Student(student_id, full_name, "P3120")


# --- лабораторная работа ---------------------------------------------------
def test_laboratory_is_created():
    lab = Laboratory("lab_01", "Базовые типы", 100, date(2026, 10, 15), ["python", "types"])

    assert lab.laboratory_id == "lab_01"
    assert lab.max_score == 100
    assert lab.tags == {"python", "types"}


def test_laboratory_normalizes_tags():
    lab = Laboratory("lab_01", "Базовые типы", 100, tags="Python, python ,TYPES")

    assert lab.tags == {"python", "types"}


@pytest.mark.parametrize("max_score", [0, -5])
def test_laboratory_rejects_non_positive_max_score(max_score):
    with pytest.raises(ValidationError):
        Laboratory("lab_01", "Базовые типы", max_score)


def test_laboratory_rejects_empty_tag():
    with pytest.raises(ValidationError):
        Laboratory("lab_01", "Базовые типы", 100, tags="python,,types")


# --- попытка сдачи ---------------------------------------------------------
def test_submission_is_created():
    submission = Submission("s001", "lab_01", attempt=1, score=87.5)

    assert submission.score == pytest.approx(87.5)
    assert submission.status is SubmissionStatus.SUBMITTED
    assert submission.percent == pytest.approx(87.5)


def test_submission_rejects_too_large_score():
    with pytest.raises(ValidationError):
        Submission(student_id="s001", laboratory_id="lab_01", attempt=1, score=101)


def test_submission_rejects_negative_score_and_bad_attempt():
    with pytest.raises(ValidationError):
        Submission("s001", "lab_01", attempt=1, score=-1)
    with pytest.raises(ValidationError):
        Submission("s001", "lab_01", attempt=0, score=50)
