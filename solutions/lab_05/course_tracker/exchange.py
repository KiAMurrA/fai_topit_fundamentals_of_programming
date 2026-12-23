"""Импорт данных из CSV и экспорт отчётов в JSON и CSV."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Iterator

from .course import Course
from .exceptions import CourseTrackerError, ImportDataError, StorageError
from .logging_utils import log_call
from .models import SubmissionStatus
from .storage import atomic_write

STUDENT_COLUMNS = ("student_id", "full_name", "group")
SUBMISSION_COLUMNS = ("student_id", "laboratory_id", "score")
CSV_DELIMITERS = (",", ";", "\t")
EXPORT_COLUMNS = (
    "student_id", "full_name", "group", "active", "attempts", "best_score",
    "average_score", "total_points", "completed", "total_labs",
)


@dataclass
class ImportResult:
    """Итог импорта: сколько строк принято и какие отклонены (с причинами)."""

    accepted: int = 0
    rejected: list[tuple[int, str]] = field(default_factory=list)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected)


def _rows(path: str | Path, required: tuple[str, ...]) -> Iterator[tuple[int, dict[str, str]]]:
    """Генератор строк CSV вместе с номерами строк в файле."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            header = handle.readline()
            handle.seek(0)
            # Excel в русской локали сохраняет CSV с ';', поэтому берём самый частый
            # из допустимых разделителей в строке заголовка
            delimiter = max(CSV_DELIMITERS, key=header.count)
            reader = csv.DictReader(handle, delimiter=delimiter)
            missing = [c for c in required if c not in (reader.fieldnames or [])]
            if missing:
                raise ImportDataError(f"В файле нет обязательных столбцов: {', '.join(missing)}")
            for row in reader:
                yield reader.line_num, {k: (v or "").strip() for k, v in row.items() if k}
    except FileNotFoundError:
        raise ImportDataError(f"Файл не найден: {path}") from None
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise ImportDataError(f"Не удалось прочитать {path}: {exc}") from exc


def _import(path: str | Path, required: tuple[str, ...], handle_row: Callable[[dict[str, str]], None]) -> ImportResult:
    result = ImportResult()
    for line_no, row in _rows(path, required):
        try:
            handle_row(row)
        except (CourseTrackerError, ValueError) as exc:
            result.rejected.append((line_no, str(exc)))
        else:
            result.accepted += 1
    return result


@log_call
def import_students(course: Course, path: str | Path) -> ImportResult:
    """Столбцы: student_id, full_name, group[, registered_at]."""

    def handle(row: dict[str, str]) -> None:
        registered = row.get("registered_at")
        course.register_student(
            row["student_id"], row["full_name"], row["group"],
            date.fromisoformat(registered) if registered else None,
        )

    return _import(path, STUDENT_COLUMNS, handle)


@log_call
def import_submissions(course: Course, path: str | Path) -> ImportResult:
    """Столбцы: student_id, laboratory_id, score[, comment, status, submitted_at]."""

    def handle(row: dict[str, str]) -> None:
        try:
            score = float(row["score"].replace(",", "."))  # 87,5 -> 87.5 (русская локаль)
        except ValueError:
            raise ValueError(f"результат {row['score']!r} не является числом") from None
        submitted = row.get("submitted_at")
        course.submit(
            row["student_id"], row["laboratory_id"], score, row.get("comment", ""),
            status=row.get("status") or SubmissionStatus.SUBMITTED,
            submitted_at=datetime.fromisoformat(submitted) if submitted else None,
        )

    return _import(path, SUBMISSION_COLUMNS, handle)


def build_report_data(course: Course) -> dict[str, Any]:
    """Данные итогового отчёта по курсу для экспорта."""
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "totals": {
            "students": course.student_count,
            "laboratories": course.laboratory_count,
            "submissions": course.submission_count,
        },
        "students": [course.student_report(s.student_id).to_dict() for s in course.list_students("id")],
        "laboratories": [course.lab_report(lab.laboratory_id).to_dict() for lab in course.list_laboratories()],
        "ranking": [r.to_dict() for r in course.ranking()],
    }


@log_call
def export_json(course: Course, path: str | Path) -> int:
    """Экспортирует отчёт в JSON; возвращает число студентов."""
    data = build_report_data(course)
    try:
        with atomic_write(path) as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
    except OSError as exc:
        raise StorageError(f"Не удалось записать {path}: {exc}") from exc
    return len(data["students"])


@log_call
def export_csv(course: Course, path: str | Path) -> int:
    """Экспортирует таблицу по студентам в CSV; возвращает число строк."""
    rows = build_report_data(course)["students"]
    try:
        with atomic_write(path, newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=EXPORT_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({k: ("" if v is None else v) for k, v in row.items()})
    except OSError as exc:
        raise StorageError(f"Не удалось записать {path}: {exc}") from exc
    return len(rows)
