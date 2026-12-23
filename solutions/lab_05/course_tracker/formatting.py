"""Текстовое представление результатов для консоли (без вычислений)."""
from __future__ import annotations

from typing import Iterable, Sequence

from .course import SubmissionHistory
from .exchange import ImportResult
from .memory_tools import MemorySummary, ProfileResult
from .models import Laboratory, Student, Submission
from .stats import BUCKET_LABELS, GroupReport, LabReport, RankedStudent, StudentReport


def num(value: float) -> str:
    return f"{value:g}"


def score(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def kib(size: int) -> str:
    return f"{size / 1024:.1f} КиБ ({size} Б)"


def table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    body = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *body)]
    line = lambda cells: "  ".join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()
    return "\n".join([line(list(headers)), line(["-" * w for w in widths]), *map(line, body)])


def student_line(s: Student) -> str:
    return f"{s.student_id}  {s.full_name}  {s.group or '—'}  {'активен' if s.active else 'деактивирован'}"


def students_table(students: Sequence[Student]) -> str:
    if not students:
        return "Студентов нет."
    return table(
        ("ID", "Имя", "Группа", "Статус"),
        [(s.student_id, s.full_name, s.group or "—", "активен" if s.active else "деактивирован") for s in students],
    )


def student_card(s: Student) -> str:
    return (
        f"{s.full_name}\nID: {s.student_id}\nГруппа: {s.group or '—'}\n"
        f"Дата регистрации: {s.registered_at.isoformat()}\n"
        f"Статус: {'активен' if s.active else 'деактивирован'}"
    )


def labs_table(labs: Sequence[Laboratory]) -> str:
    if not labs:
        return "Лабораторных работ нет."
    return table(
        ("ID", "Название", "Макс.", "Срок", "Теги"),
        [
            (l.laboratory_id, l.title, num(l.max_score),
             l.deadline.isoformat() if l.deadline else "—", ",".join(sorted(l.tags)) or "—")
            for l in labs
        ],
    )


def lab_card(l: Laboratory) -> str:
    return (
        f"{l.title}\nID: {l.laboratory_id}\nМаксимальный результат: {num(l.max_score)}\n"
        f"Срок приема: {l.deadline.isoformat() if l.deadline else 'не задан'}\n"
        f"Теги: {', '.join(sorted(l.tags)) or '—'}\n"
        f"Описание: {l.description or '—'}"
    )


def history_table(history: SubmissionHistory) -> str:
    if not len(history):
        return "Попыток нет."
    return table(
        ("Работа", "№", "Результат", "Статус", "Время", "Комментарий"),
        [
            (s.laboratory_id, s.attempt, f"{s.score:.2f}/{num(s.max_score)}", s.status.value,
             s.submitted_at.isoformat(sep=" "), s.comment)
            for s in history
        ],
    )


def submission_line(s: Submission) -> str:
    return f"{s.student_id}/{s.laboratory_id} попытка {s.attempt}: {s.score:.2f}/{num(s.max_score)} [{s.status.value}]"


def student_report(r: StudentReport) -> str:
    best = "—" if r.best_score is None else f"{r.best_score:.2f}/{num(r.best_score_max or 0)}"
    lines = [
        r.student.full_name,
        f"Выполнено работ: {r.completed}/{r.total_labs}",
        f"Лучший результат: {best}",
        f"Группа: {r.student.group or '—'}",
        f"Попыток: {r.attempts_count}",
        f"Средний результат: {score(r.average_score)}",
        f"Сумма лучших результатов: {r.total_points:.2f}",
    ]
    if r.progress:
        lines += ["", "Прогресс:", table(
            ("Работа", "Попыток", "Лучший", "Принята"),
            [(f"{p.laboratory_id} ({p.title})", p.attempts,
              "—" if p.best_score is None else f"{p.best_score:.2f}/{num(p.max_score)}",
              "да" if p.accepted else "нет") for p in r.progress],
        )]
    lines.append("")
    lines.append("Несданные работы: " + (", ".join(l.laboratory_id for l in r.missing) or "нет"))
    return "\n".join(lines)


def lab_report(r: LabReport) -> str:
    lines = [
        f"{r.laboratory.title} ({r.laboratory.laboratory_id})",
        f"Попыток: {r.attempts_count}, студентов: {r.students_count}, принято: {r.accepted_count}",
        f"Лучший результат: {score(r.best_score)}/{num(r.laboratory.max_score)}",
        f"Средний результат: {score(r.average_score)}",
        "Лидеры: " + (", ".join(s.full_name for s in r.leaders) or "—"),
        "",
        "Распределение лучших результатов:",
    ]
    peak = max(r.distribution, default=0) or 1
    for label, count in zip(BUCKET_LABELS, r.distribution):
        lines.append(f"  {label:<8} {'#' * round(count / peak * 20):<20} {count}")
    return "\n".join(lines)


def group_reports(reports: Sequence[GroupReport]) -> str:
    if not reports:
        return "Нет активных студентов."
    return table(
        ("Группа", "Студентов", "Попыток", "Средняя сумма", "Максимум", "Лидеры"),
        [(g.group, g.students_count, g.attempts_count, f"{g.average_points:.2f}",
          f"{g.best_points:.2f}", ", ".join(s.full_name for s in g.leaders) or "—") for g in reports],
    )


def missing_report(data: Sequence[tuple[Student, Sequence[Laboratory]]]) -> str:
    if not data:
        return "Несданных работ нет."
    return "\n".join(f"{s.full_name} ({s.student_id}): " + ", ".join(l.laboratory_id for l in labs) for s, labs in data)


def ranking(items: Sequence[RankedStudent]) -> str:
    if not items:
        return "Рейтинг пуст: нет попыток."
    return table(
        ("Место", "Студент", "Сумма"),
        [(r.place, f"{r.student.full_name} ({r.student.student_id})", f"{r.total_points:.2f}") for r in items],
    )


def import_result(result: ImportResult) -> str:
    lines = [f"Принято записей: {result.accepted}, отклонено: {result.rejected_count}."]
    lines += [f"  строка {n}: {reason}" for n, reason in result.rejected]
    return "\n".join(lines)


def memory(summary: MemorySummary) -> str:
    lines = [f"Студенты: {summary.students}", f"Работы: {summary.laboratories}", f"Попытки: {summary.submissions}",
             "Размер внешних коллекций (sys.getsizeof):"]
    lines += [f"  {name}: {size} Б" for name, size in summary.collection_sizes]
    lines += [f"Текущая память (tracemalloc): {kib(summary.current_bytes)}",
              f"Пиковая память (tracemalloc): {kib(summary.peak_bytes)}"]
    return "\n".join(lines)


def memory_profile(result: ProfileResult | None) -> str:
    if result is None:
        return "Нет попыток для сравнения: добавьте данные командой submit или import."
    return "\n".join([
        f"Отчёт по попыткам: {result.rows} строк (повторов отчёта: {result.repeat}).",
        f"Список:    пик {kib(result.list_peak)}, размер самого списка {kib(result.list_object_size)}",
        f"Генератор: пик {kib(result.generator_peak)}, размер самого генератора {result.generator_object_size} Б",
    ])
