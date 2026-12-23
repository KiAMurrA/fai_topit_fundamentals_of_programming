"""Интерактивный консольный интерфейс CourseTracker.

CLI отвечает только за ввод, разбор команд и вывод: вся предметная логика
находится в сервисном слое (``Course``), форматирование — в ``formatting``.
"""
from __future__ import annotations

import argparse
import logging
import os
import shlex
import sys
from collections import deque
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Callable

from . import __version__, formatting as fmt, memory_tools
from .course import Course, transaction
from .exceptions import CommandError, CourseTrackerError, StorageError, ValidationError
from .exchange import export_csv, export_json, import_students, import_submissions
from .logging_utils import log_call, setup_logging
from .models import SubmissionStatus
from .storage import JsonStorage

PROMPT = "course-tracker> "
UNDO_LIMIT = 50
logger = logging.getLogger("course_tracker.cli")

Handler = Callable[[list[str]], "str | None"]


@dataclass(frozen=True)
class Command:
    handler: Handler
    usage: str
    summary: str
    min_args: int = 0
    max_args: int | None = 0
    mutating: bool = False


# ------------------------------------------------- разбор аргументов (ввод)
def parse_number(text: str, name: str) -> float:
    try:
        return float(text.replace(",", "."))
    except ValueError:
        raise ValidationError(f"{name}: {text!r} не является числом") from None


def parse_int(text: str, name: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ValidationError(f"{name}: {text!r} не является целым числом") from None


def parse_date(text: str) -> date | None:
    if text == "-":
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValidationError(f"Дата {text!r}: ожидается формат ГГГГ-ММ-ДД или '-'") from None


class CourseTrackerCLI:
    def __init__(
        self,
        course: Course,
        storage: JsonStorage,
        input_func: Callable[[str], str] = input,
        output_func: Callable[[str], None] = print,
    ) -> None:
        self.course = course
        self.storage = storage
        self._input = input_func
        self._print = output_func
        self._undo: deque[dict[str, Any]] = deque(maxlen=UNDO_LIMIT)
        self._manual_snapshot: dict[str, Any] | None = None
        self._running = True
        self._commands = self._build_commands()
        self._groups = {key.split()[0] for key in self._commands if " " in key}

    # ------------------------------------------------------ таблица команд
    def _build_commands(self) -> dict[str, Command]:
        c = Command
        return {
            "help": c(self._help, "help", "справка по командам"),
            "exit": c(self._exit, "exit [force]", "сохранить данные и выйти", 0, 1),
            "student add": c(self._student_add, "student add <id> <имя> [группа]", "зарегистрировать студента", 2, 3, True),
            "student list": c(self._student_list, "student list [name|group|id]", "список студентов", 0, 1),
            "student show": c(self._student_show, "student show <id>", "карточка студента", 1, 1),
            "student deactivate": c(self._student_deactivate, "student deactivate <id>", "деактивировать студента", 1, 1, True),
            "student activate": c(self._student_activate, "student activate <id>", "активировать студента", 1, 1, True),
            "student search": c(self._student_search, "student search <текст>", "поиск студентов", 1, None),
            "lab add": c(self._lab_add, "lab add <id> <название> <макс> <срок|-> [теги] [описание]", "создать работу", 4, 6, True),
            "lab list": c(self._lab_list, "lab list [id|title|deadline]", "список работ", 0, 1),
            "lab show": c(self._lab_show, "lab show <id>", "карточка работы", 1, 1),
            "lab search": c(self._lab_search, "lab search <текст>", "поиск по названию, описанию, тегам", 1, None),
            "submit": c(self._submit, "submit <студент> <работа> <результат> [комментарий]", "зарегистрировать попытку", 3, 4, True),
            "submission accept": c(self._accept, "submission accept <студент> <работа> <№> [комментарий]", "принять попытку", 3, 4, True),
            "submission reject": c(self._reject, "submission reject <студент> <работа> <№> [комментарий]", "отклонить попытку", 3, 4, True),
            "history": c(self._history, "history <студент>", "история попыток студента", 1, 1),
            "report student": c(self._report_student, "report student <id>", "отчёт по студенту", 1, 1),
            "report group": c(self._report_group, "report group [группа]", "отчёт по группам", 0, 1),
            "report lab": c(self._report_lab, "report lab <id>", "отчёт по работе", 1, 1),
            "report missing": c(self._report_missing, "report missing", "несданные работы", 0, 0),
            "top": c(self._top, "top [N]", "рейтинг студентов", 0, 1),
            "import students": c(self._import_students, "import students <файл.csv>", "импорт студентов", 1, 1, True),
            "import submissions": c(self._import_submissions, "import submissions <файл.csv>", "импорт попыток", 1, 1, True),
            "export json": c(self._export_json, "export json <файл>", "экспорт отчёта в JSON", 1, 1),
            "export csv": c(self._export_csv, "export csv <файл>", "экспорт отчёта в CSV", 1, 1),
            "save": c(self._save, "save", "сохранить состояние", 0, 0),
            "snapshot create": c(self._snapshot_create, "snapshot create", "создать снимок состояния", 0, 0),
            "snapshot restore": c(self._snapshot_restore, "snapshot restore", "восстановить снимок", 0, 0, True),
            "undo": c(self._undo_last, "undo", "отменить последнее изменение", 0, 0),
            "memory": c(self._memory, "memory", "использование памяти", 0, 0),
            "memory profile": c(self._memory_profile, "memory profile", "память: список и генератор", 0, 0),
        }

    # --------------------------------------------------- основной цикл
    def run(self) -> None:
        self._print(f"CourseTracker {__version__}")
        self._print("Введите help для просмотра команд.\n")
        while self._running:
            try:
                line = self._input(PROMPT)
            except EOFError:
                line = "exit"
            except KeyboardInterrupt:
                self._print("")
                continue
            self.handle_line(line)

    def handle_line(self, line: str) -> bool:
        """Выполняет одну строку; возвращает False после выхода."""
        line = line.strip()
        if not line:
            return self._running
        try:
            tokens = shlex.split(line)
        except ValueError as exc:
            self._print(f"Ошибка: не удалось разобрать команду ({exc}).")
            return self._running
        try:
            output = self._dispatch(tokens)
            if output:
                self._print(output)
        except CourseTrackerError as exc:
            self._print(f"Ошибка: {exc}")
        except Exception as exc:  # неожиданная ошибка не должна ронять приложение
            logger.exception("Необработанная ошибка в команде %r", line)
            self._print(f"Внутренняя ошибка: {type(exc).__name__}: {exc}. Подробности в журнале.")
        return self._running

    def _resolve(self, tokens: list[str]) -> tuple[Command, list[str]]:
        if len(tokens) >= 2 and f"{tokens[0]} {tokens[1]}" in self._commands:
            return self._commands[f"{tokens[0]} {tokens[1]}"], tokens[2:]
        if tokens[0] in self._commands:
            return self._commands[tokens[0]], tokens[1:]
        if tokens[0] in self._groups:
            subs = ", ".join(k.split()[1] for k in self._commands if k.startswith(tokens[0] + " "))
            raise CommandError(f"Неизвестная подкоманда для {tokens[0]!r}. Доступно: {subs}")
        raise CommandError(f"Неизвестная команда {tokens[0]!r}. Введите help.")

    @log_call
    def _dispatch(self, tokens: list[str]) -> str | None:
        command, args = self._resolve(tokens)
        if len(args) < command.min_args or (command.max_args is not None and len(args) > command.max_args):
            raise CommandError(f"Использование: {command.usage}")
        if not command.mutating:
            return command.handler(args)
        with transaction(self.course) as before:  # откат при ошибке
            result = command.handler(args)
        self._undo.append(before)  # только после успешного изменения
        return result

    # ---------------------------------------------------------- обработчики
    def _help(self, args: list[str]) -> str:
        width = max(len(c.usage) for c in self._commands.values())
        lines = ["Команды:"] + [f"  {c.usage.ljust(width)}  {c.summary}" for c in self._commands.values()]
        lines += [
            "",
            "Примеры:",
            '  student add s001 "Анна Смирнова" P3120',
            "  lab add lab_01 \"Базовые типы\" 100 2026-10-15 python,types",
            '  submit s001 lab_01 87.5 "Первая попытка"',
            "  report student s001",
        ]
        return "\n".join(lines)

    def _exit(self, args: list[str]) -> str:
        if args and args[0] != "force":
            raise CommandError("Использование: exit [force]")
        if not args:
            try:
                self.storage.save(self.course)
            except StorageError as exc:
                raise StorageError(f"{exc}. Исправьте проблему или введите 'exit force' (без сохранения)") from exc
        self._running = False
        return "Работа завершена."

    def _student_add(self, a: list[str]) -> str:
        self.course.register_student(a[0], a[1], a[2] if len(a) > 2 else "")
        return f"Студент {a[0]} добавлен."

    def _student_list(self, a: list[str]) -> str:
        return fmt.students_table(self.course.list_students(a[0] if a else "name"))

    def _student_show(self, a: list[str]) -> str:
        return fmt.student_card(self.course.get_student(a[0]))

    def _student_deactivate(self, a: list[str]) -> str:
        self.course.set_student_active(a[0], False)
        return f"Студент {a[0]} деактивирован."

    def _student_activate(self, a: list[str]) -> str:
        self.course.set_student_active(a[0], True)
        return f"Студент {a[0]} активирован."

    def _student_search(self, a: list[str]) -> str:
        found = self.course.search_students(" ".join(a))
        return fmt.students_table(found) if found else "Ничего не найдено."

    def _lab_add(self, a: list[str]) -> str:
        self.course.create_laboratory(
            a[0], a[1], parse_number(a[2], "Максимальный результат"), parse_date(a[3]),
            a[4] if len(a) > 4 else "", a[5] if len(a) > 5 else "",
        )
        return f"Лабораторная работа {a[0]} добавлена."

    def _lab_list(self, a: list[str]) -> str:
        return fmt.labs_table(self.course.list_laboratories(a[0] if a else "id"))

    def _lab_show(self, a: list[str]) -> str:
        return fmt.lab_card(self.course.get_laboratory(a[0]))

    def _lab_search(self, a: list[str]) -> str:
        found = self.course.search_laboratories(" ".join(a))
        return fmt.labs_table(found) if found else "Ничего не найдено."

    def _submit(self, a: list[str]) -> str:
        sub = self.course.submit(a[0], a[1], parse_number(a[2], "Результат"), a[3] if len(a) > 3 else "")
        return f"Сохранена попытка № {sub.attempt}."

    def _set_status(self, a: list[str], status: SubmissionStatus) -> None:
        self.course.set_submission_status(
            a[0], a[1], parse_int(a[2], "Номер попытки"), status, a[3] if len(a) > 3 else None
        )

    def _accept(self, a: list[str]) -> str:
        self._set_status(a, SubmissionStatus.ACCEPTED)
        return "Попытка принята."

    def _reject(self, a: list[str]) -> str:
        self._set_status(a, SubmissionStatus.REJECTED)
        return "Попытка отклонена."

    def _history(self, a: list[str]) -> str:
        return fmt.history_table(self.course.history(a[0]))

    def _report_student(self, a: list[str]) -> str:
        return fmt.student_report(self.course.student_report(a[0]))

    def _report_group(self, a: list[str]) -> str:
        return fmt.group_reports(self.course.group_reports(a[0] if a else None))

    def _report_lab(self, a: list[str]) -> str:
        return fmt.lab_report(self.course.lab_report(a[0]))

    def _report_missing(self, a: list[str]) -> str:
        return fmt.missing_report(self.course.missing_report())

    def _top(self, a: list[str]) -> str:
        return fmt.ranking(self.course.top(parse_int(a[0], "N") if a else 5))

    def _import_students(self, a: list[str]) -> str:
        return fmt.import_result(import_students(self.course, a[0]))

    def _import_submissions(self, a: list[str]) -> str:
        return fmt.import_result(import_submissions(self.course, a[0]))

    def _export_json(self, a: list[str]) -> str:
        return f"Экспортировано студентов: {export_json(self.course, a[0])} → {a[0]}"

    def _export_csv(self, a: list[str]) -> str:
        return f"Экспортировано строк: {export_csv(self.course, a[0])} → {a[0]}"

    def _save(self, a: list[str]) -> str:
        self.storage.save(self.course)
        return "Данные сохранены."

    def _snapshot_create(self, a: list[str]) -> str:
        self._manual_snapshot = self.course.snapshot()
        return "Снимок состояния создан."

    def _snapshot_restore(self, a: list[str]) -> str:
        if self._manual_snapshot is None:
            raise CommandError("Снимок не создан: сначала выполните 'snapshot create'")
        self.course.restore(self._manual_snapshot)
        return "Состояние восстановлено из снимка."

    def _undo_last(self, a: list[str]) -> str:
        if not self._undo:
            return "Нечего отменять."
        self.course.restore(self._undo.pop())
        return "Последнее изменение отменено."

    def _memory(self, a: list[str]) -> str:
        return fmt.memory(memory_tools.summarize(self.course))

    def _memory_profile(self, a: list[str]) -> str:
        return fmt.memory_profile(memory_tools.profile_report(self.course))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m course_tracker", description="CourseTracker — учёт сдачи лабораторных работ")
    parser.add_argument("--data", default="data/course_tracker.json", help="файл состояния (JSON)")
    parser.add_argument("--log", default="logs/course_tracker.log", help="файл журнала")
    args = parser.parse_args(argv)

    setup_logging(args.log)
    memory_tools.ensure_tracing()
    storage = JsonStorage(args.data)
    try:
        course = storage.load()
    except StorageError as exc:
        backup = storage.path.with_name(storage.path.name + ".corrupt")
        try:
            os.replace(storage.path, backup)
        except OSError as os_exc:
            print(f"Ошибка: {exc}\nНе удалось сохранить копию повреждённого файла: {os_exc}", file=sys.stderr)
            return 1
        print(f"Предупреждение: {exc}\nПовреждённый файл перемещён в {backup}; начато пустое состояние.")
        course = Course()
    CourseTrackerCLI(course, storage).run()
    return 0
