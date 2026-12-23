"""Модели предметной области: студент, лабораторная работа, попытка сдачи.

Инварианты проверяются в ``__post_init__``: невалидный объект создать нельзя.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Iterable

from .exceptions import ValidationError

DEFAULT_MAX_SCORE = 100.0


# ----------------------------------------------------------------- помощники
def _clean_text(value: Any, name: str) -> str:
    """Возвращает обрезанную непустую строку или бросает ValidationError."""
    if not isinstance(value, str):
        raise ValidationError(f"{name}: ожидается строка")
    value = value.strip()
    if not value:
        raise ValidationError(f"{name} не может быть пустым")
    return value


def _to_number(value: Any, name: str) -> float:
    """Преобразует int/float в конечное float; bool и NaN запрещены."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} должен быть числом")
    number = float(value)
    if not math.isfinite(number):
        raise ValidationError(f"{name} должен быть конечным числом")
    return number


def normalize_tags(raw: str | Iterable[str] | None) -> frozenset[str]:
    """Нормализует теги: обрезает пробелы, приводит к нижнему регистру,
    убирает повторы. Пустой тег — ошибка.

    Строка разбивается по запятым: ``"Python, types"`` -> {"python", "types"}.
    """
    if raw is None:
        return frozenset()
    if isinstance(raw, str):
        raw = [] if not raw.strip() else raw.split(",")
    tags: set[str] = set()
    for tag in raw:
        if not isinstance(tag, str):
            raise ValidationError("Тег должен быть строкой")
        cleaned = tag.strip().lower()
        if not cleaned:
            raise ValidationError("Тег не может быть пустым")
        tags.add(cleaned)
    return frozenset(tags)


def _parse_date(value: Any, name: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{name}: ожидается дата в формате ГГГГ-ММ-ДД") from exc


# ------------------------------------------------------------------- студент
@dataclass
class Student:
    student_id: str
    full_name: str
    group: str = ""
    registered_at: date = field(default_factory=date.today)
    active: bool = True

    def __post_init__(self) -> None:
        if (
            not isinstance(self.student_id, str)
            or not self.student_id
            or any(ch.isspace() for ch in self.student_id)
        ):
            raise ValidationError(
                "Идентификатор студента не должен быть пустым и содержать пробелы"
            )
        self.full_name = _clean_text(self.full_name, "Полное имя")
        if not isinstance(self.group, str):
            raise ValidationError("Группа должна быть строкой")
        self.group = self.group.strip()
        if not isinstance(self.registered_at, date):
            raise ValidationError("Дата регистрации должна быть датой")
        self.active = bool(self.active)

    def matches(self, query: str) -> bool:
        """Поиск без учёта регистра по идентификатору, имени и группе."""
        needle = query.casefold()
        return any(
            needle in text.casefold()
            for text in (self.student_id, self.full_name, self.group)
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "group": self.group,
            "registered_at": self.registered_at.isoformat(),
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Student":
        try:
            return cls(
                student_id=data["student_id"],
                full_name=data["full_name"],
                group=data.get("group", ""),
                registered_at=_parse_date(data["registered_at"], "Дата регистрации"),
                active=data.get("active", True),
            )
        except KeyError as exc:
            raise ValidationError(f"В данных студента нет поля {exc}") from exc


# ------------------------------------------------------ лабораторная работа
@dataclass
class Laboratory:
    laboratory_id: str
    title: str
    max_score: float
    deadline: date | None = None
    tags: frozenset[str] = field(default_factory=frozenset)
    description: str = ""

    def __post_init__(self) -> None:
        self.laboratory_id = _clean_text(self.laboratory_id, "Идентификатор работы")
        self.title = _clean_text(self.title, "Название работы")
        self.max_score = _to_number(self.max_score, "Максимальный результат")
        if self.max_score <= 0:
            raise ValidationError("Максимальный результат должен быть положительным")
        if self.deadline is not None and not isinstance(self.deadline, date):
            raise ValidationError("Дата окончания приема должна быть датой")
        self.tags = normalize_tags(self.tags)
        if not isinstance(self.description, str):
            raise ValidationError("Описание должно быть строкой")
        self.description = self.description.strip()

    def matches(self, query: str) -> bool:
        """Поиск по названию, описанию и тегам без учёта регистра."""
        needle = query.casefold()
        if needle in self.title.casefold() or needle in self.description.casefold():
            return True
        return any(needle in tag for tag in self.tags)

    def to_dict(self) -> dict[str, Any]:
        return {
            "laboratory_id": self.laboratory_id,
            "title": self.title,
            "description": self.description,
            "max_score": self.max_score,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "tags": sorted(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Laboratory":
        try:
            deadline = data.get("deadline")
            return cls(
                laboratory_id=data["laboratory_id"],
                title=data["title"],
                max_score=data["max_score"],
                deadline=_parse_date(deadline, "Дата окончания приема") if deadline else None,
                tags=data.get("tags", []),
                description=data.get("description", ""),
            )
        except KeyError as exc:
            raise ValidationError(f"В данных работы нет поля {exc}") from exc


# ------------------------------------------------------------ попытка сдачи
class SubmissionStatus(str, Enum):
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


@dataclass
class Submission:
    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=_now)
    comment: str = ""
    status: SubmissionStatus = SubmissionStatus.SUBMITTED
    max_score: float = DEFAULT_MAX_SCORE

    def __post_init__(self) -> None:
        self.student_id = _clean_text(self.student_id, "Идентификатор студента")
        self.laboratory_id = _clean_text(self.laboratory_id, "Идентификатор работы")
        if isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt < 1:
            raise ValidationError("Номер попытки должен быть положительным целым числом")
        self.max_score = _to_number(self.max_score, "Максимальный результат")
        if self.max_score <= 0:
            raise ValidationError("Максимальный результат должен быть положительным")
        self.score = _to_number(self.score, "Результат")
        if not 0 <= self.score <= self.max_score:
            raise ValidationError(
                f"Результат {self.score:g} вне допустимого диапазона 0..{self.max_score:g}"
            )
        if not isinstance(self.submitted_at, datetime):
            raise ValidationError("Время сдачи должно быть datetime")
        if not isinstance(self.comment, str):
            raise ValidationError("Комментарий должен быть строкой")
        self.comment = self.comment.strip()
        try:
            self.status = SubmissionStatus(self.status)
        except ValueError as exc:
            raise ValidationError(f"Неизвестный статус попытки: {self.status!r}") from exc

    @property
    def percent(self) -> float:
        """Результат в процентах от максимума."""
        return self.score / self.max_score * 100

    @property
    def is_counted(self) -> bool:
        """Отклонённые попытки не учитываются в статистике."""
        return self.status is not SubmissionStatus.REJECTED

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student_id,
            "laboratory_id": self.laboratory_id,
            "attempt": self.attempt,
            "score": self.score,
            "max_score": self.max_score,
            "submitted_at": self.submitted_at.isoformat(timespec="seconds"),
            "comment": self.comment,
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Submission":
        try:
            return cls(
                student_id=data["student_id"],
                laboratory_id=data["laboratory_id"],
                attempt=data["attempt"],
                score=data["score"],
                max_score=data.get("max_score", DEFAULT_MAX_SCORE),
                submitted_at=datetime.fromisoformat(data["submitted_at"]),
                comment=data.get("comment", ""),
                status=data.get("status", "submitted"),
            )
        except KeyError as exc:
            raise ValidationError(f"В данных попытки нет поля {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Некорректное время сдачи: {exc}") from exc
