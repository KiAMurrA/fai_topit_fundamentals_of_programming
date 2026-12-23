"""Структуры результатов отчётов и небольшие статистические функции."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, NamedTuple, Sequence

from .models import Laboratory, Student

BUCKET_WIDTH = 20
BUCKET_LABELS = ("0–19%", "20–39%", "40–59%", "60–79%", "80–100%")


def mean(values: Iterable[float]) -> float | None:
    """Среднее арифметическое или None для пустой последовательности."""
    items = list(values)
    return sum(items) / len(items) if items else None


def bucket_index(percent: float) -> int:
    """Номер диапазона для результата в процентах (100% попадает в последний)."""
    return min(int(percent // BUCKET_WIDTH), len(BUCKET_LABELS) - 1)


def distribution(percents: Iterable[float]) -> tuple[int, ...]:
    """Сколько результатов попало в каждый диапазон (сложность O(n))."""
    counts = [0] * len(BUCKET_LABELS)
    for percent in percents:
        counts[bucket_index(percent)] += 1
    return tuple(counts)


def _r(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


@dataclass(frozen=True)
class LabProgress:
    laboratory_id: str
    title: str
    max_score: float
    attempts: int
    best_score: float | None
    accepted: bool


@dataclass(frozen=True)
class StudentReport:
    student: Student
    attempts_count: int
    best_score: float | None
    best_score_max: float | None
    average_score: float | None
    completed: int
    total_labs: int
    total_points: float
    progress: tuple[LabProgress, ...]
    missing: tuple[Laboratory, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student.student_id,
            "full_name": self.student.full_name,
            "group": self.student.group,
            "active": self.student.active,
            "attempts": self.attempts_count,
            "best_score": _r(self.best_score),
            "average_score": _r(self.average_score),
            "total_points": _r(self.total_points),
            "completed": self.completed,
            "total_labs": self.total_labs,
            "missing": [lab.laboratory_id for lab in self.missing],
        }


@dataclass(frozen=True)
class LabReport:
    laboratory: Laboratory
    attempts_count: int
    students_count: int
    accepted_count: int
    best_score: float | None
    average_score: float | None
    distribution: tuple[int, ...]
    leaders: tuple[Student, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "laboratory_id": self.laboratory.laboratory_id,
            "title": self.laboratory.title,
            "max_score": self.laboratory.max_score,
            "attempts": self.attempts_count,
            "students": self.students_count,
            "accepted": self.accepted_count,
            "best_score": _r(self.best_score),
            "average_score": _r(self.average_score),
            "distribution": dict(zip(BUCKET_LABELS, self.distribution)),
            "leaders": [s.student_id for s in self.leaders],
        }


@dataclass(frozen=True)
class GroupReport:
    group: str
    students_count: int
    attempts_count: int
    average_points: float
    best_points: float
    leaders: tuple[Student, ...]


@dataclass(frozen=True)
class RankedStudent:
    place: int
    student: Student
    total_points: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "place": self.place,
            "student_id": self.student.student_id,
            "full_name": self.student.full_name,
            "total_points": _r(self.total_points),
        }


class ReportRow(NamedTuple):
    """Строка плоского отчёта по попыткам (для генератора и памяти)."""

    student_id: str
    full_name: str
    laboratory_id: str
    attempt: int
    score: float
    percent: float
    status: str


def dense_places(values: Sequence[float]) -> list[int]:
    """Места для значений, отсортированных по убыванию.

    Равные значения получают одно место, следующее место идёт без пропуска
    (плотный рейтинг: 1, 1, 2, 3). Сложность O(n).
    """
    places: list[int] = []
    place = 0
    previous: float | None = None
    for value in values:
        if previous is None or value != previous:
            place += 1
            previous = value
        places.append(place)
    return places
