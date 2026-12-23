"""Анализ потребления памяти: sys.getsizeof и tracemalloc."""
from __future__ import annotations

import gc
import sys
import tracemalloc
from dataclasses import dataclass
from typing import Callable, Iterable

from .course import Course

MIN_PROFILE_ROWS = 20_000


def ensure_tracing() -> None:
    if not tracemalloc.is_tracing():
        tracemalloc.start()


@dataclass(frozen=True)
class MemorySummary:
    students: int
    laboratories: int
    submissions: int
    collection_sizes: tuple[tuple[str, int], ...]
    current_bytes: int
    peak_bytes: int


def summarize(course: Course) -> MemorySummary:
    """Число объектов, размеры внешних коллекций и память tracemalloc."""
    ensure_tracing()
    current, peak = tracemalloc.get_traced_memory()
    sizes = tuple((name, sys.getsizeof(obj)) for name, obj in course.internal_collections().items())
    return MemorySummary(
        course.student_count, course.laboratory_count, course.submission_count,
        sizes, current, peak,
    )


@dataclass(frozen=True)
class ProfileResult:
    rows: int
    repeat: int
    list_peak: int
    generator_peak: int
    list_object_size: int
    generator_object_size: int


def _measure(consume: Callable[[], None]) -> int:
    """Пиковый прирост памяти (байт) во время ``consume``."""
    gc.collect()
    base, _ = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    consume()
    _, peak = tracemalloc.get_traced_memory()
    return max(peak - base, 0)


def profile_report(course: Course) -> ProfileResult | None:
    """Сравнивает построение отчёта списком и генератором.

    Если попыток мало, отчёт повторяется ``repeat`` раз, чтобы разница
    была заметна. Возвращает None, если в курсе нет попыток.
    """
    n = course.submission_count
    if n == 0:
        return None
    ensure_tracing()
    repeat = max(1, -(-MIN_PROFILE_ROWS // n))  # потолок деления

    def with_list() -> None:
        rows = list(course.iter_report_rows(repeat))
        total = 0.0
        for row in rows:
            total += row.score

    def with_generator() -> None:
        total = 0.0
        for row in course.iter_report_rows(repeat):
            total += row.score

    list_peak = _measure(with_list)
    generator_peak = _measure(with_generator)
    return ProfileResult(
        rows=n * repeat,
        repeat=repeat,
        list_peak=list_peak,
        generator_peak=generator_peak,
        list_object_size=sys.getsizeof(list(course.iter_report_rows(repeat))),
        generator_object_size=sys.getsizeof(course.iter_report_rows(repeat)),
    )
