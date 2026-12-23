"""Сервисный слой: учебный курс, история попыток, снимки и транзакции."""
from __future__ import annotations

import copy
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterable, Iterator

from .exceptions import (
    DuplicateError,
    NotFoundError,
    ValidationError,
)
from .logging_utils import log_call
from .models import (
    Laboratory,
    Student,
    Submission,
    SubmissionStatus,
)
from .stats import (
    GroupReport,
    LabProgress,
    LabReport,
    RankedStudent,
    ReportRow,
    StudentReport,
    dense_places,
    distribution,
    mean,
)

STUDENT_SORT_KEYS = ("name", "group", "id")
LAB_SORT_KEYS = ("id", "title", "deadline")


class SubmissionHistory:
    """Повторно итерируемая история попыток студента.

    Каждый вызов ``iter()`` создаёт новый независимый генератор, поэтому
    историю можно обходить несколько раз и параллельно. Внутри хранится
    кортеж (то есть история не меняется при изменении курса); элементы —
    те же объекты ``Submission``, что и в курсе.
    """

    def __init__(self, submissions: Iterable[Submission]) -> None:
        self._items: tuple[Submission, ...] = tuple(
            sorted(submissions, key=lambda s: (s.submitted_at, s.laboratory_id, s.attempt))
        )

    def __iter__(self) -> Iterator[Submission]:
        for item in self._items:
            yield item

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, index: int) -> Submission:
        return self._items[index]

    def __repr__(self) -> str:
        return f"SubmissionHistory({len(self)} попыток)"

    def best(self) -> Submission | None:
        """Попытка с максимальным процентом среди учитываемых."""
        counted = [s for s in self._items if s.is_counted]
        return max(counted, key=lambda s: (s.percent, s.score), default=None)


class Course:
    """Учебный курс: студенты, лабораторные работы и попытки сдачи."""

    def __init__(self) -> None:
        self._students: dict[str, Student] = {}
        self._labs: dict[str, Laboratory] = {}
        # (student_id, laboratory_id) -> попытки по порядку номеров
        self._attempts: dict[tuple[str, str], list[Submission]] = {}

    # ------------------------------------------------ специальные методы
    def __iter__(self) -> Iterator[Submission]:
        """Обход всех попыток курса (генератор, без копирования)."""
        for attempts in self._attempts.values():
            yield from attempts

    def __contains__(self, student_id: object) -> bool:
        return student_id in self._students

    def __repr__(self) -> str:
        return (
            f"Course(students={self.student_count}, labs={self.laboratory_count}, "
            f"submissions={self.submission_count})"
        )

    @property
    def student_count(self) -> int:
        return len(self._students)

    @property
    def laboratory_count(self) -> int:
        return len(self._labs)

    @property
    def submission_count(self) -> int:
        return sum(len(a) for a in self._attempts.values())

    def internal_collections(self) -> dict[str, object]:
        """Основные внутренние коллекции (для анализа памяти)."""
        return {
            "студенты (dict)": self._students,
            "работы (dict)": self._labs,
            "попытки (dict списков)": self._attempts,
        }

    # ------------------------------------------------------------ студенты
    @log_call
    def register_student(
        self,
        student_id: str,
        full_name: str,
        group: str = "",
        registered_at: date | None = None,
    ) -> Student:
        student = Student(
            student_id, full_name, group, registered_at or date.today()
        )
        if student.student_id in self._students:
            raise DuplicateError(f"Студент {student.student_id} уже зарегистрирован")
        self._students[student.student_id] = student
        return student

    def get_student(self, student_id: str) -> Student:
        try:
            return self._students[student_id]
        except KeyError:
            raise NotFoundError(f"Студент {student_id} не найден") from None

    @log_call
    def set_student_active(self, student_id: str, active: bool) -> Student:
        student = self.get_student(student_id)
        student.active = active
        return student

    def list_students(self, sort_by: str = "name") -> list[Student]:
        keys = {
            "name": lambda s: (s.full_name.casefold(), s.student_id),
            "group": lambda s: (s.group.casefold(), s.full_name.casefold(), s.student_id),
            "id": lambda s: s.student_id,
        }
        if sort_by not in keys:
            raise ValidationError(
                f"Неизвестный ключ сортировки {sort_by!r}; допустимо: {', '.join(STUDENT_SORT_KEYS)}"
            )
        return sorted(self._students.values(), key=keys[sort_by])

    def search_students(self, query: str) -> list[Student]:
        query = query.strip()
        if not query:
            raise ValidationError("Поисковый запрос не может быть пустым")
        return [s for s in self.list_students("name") if s.matches(query)]

    # ------------------------------------------------------ лабораторные
    @log_call
    def create_laboratory(
        self,
        laboratory_id: str,
        title: str,
        max_score: float,
        deadline: date | None = None,
        tags: Iterable[str] | str = (),
        description: str = "",
    ) -> Laboratory:
        lab = Laboratory(laboratory_id, title, max_score, deadline, tags, description)  # type: ignore[arg-type]
        if lab.laboratory_id in self._labs:
            raise DuplicateError(f"Работа {lab.laboratory_id} уже создана")
        self._labs[lab.laboratory_id] = lab
        return lab

    def get_laboratory(self, laboratory_id: str) -> Laboratory:
        try:
            return self._labs[laboratory_id]
        except KeyError:
            raise NotFoundError(f"Работа {laboratory_id} не найдена") from None

    def list_laboratories(self, sort_by: str = "id") -> list[Laboratory]:
        keys = {
            "id": lambda x: x.laboratory_id,
            "title": lambda x: (x.title.casefold(), x.laboratory_id),
            "deadline": lambda x: (x.deadline is None, x.deadline or date.max, x.laboratory_id),
        }
        if sort_by not in keys:
            raise ValidationError(
                f"Неизвестный ключ сортировки {sort_by!r}; допустимо: {', '.join(LAB_SORT_KEYS)}"
            )
        return sorted(self._labs.values(), key=keys[sort_by])

    def search_laboratories(self, query: str) -> list[Laboratory]:
        query = query.strip()
        if not query:
            raise ValidationError("Поисковый запрос не может быть пустым")
        return [lab for lab in self.list_laboratories() if lab.matches(query)]

    # -------------------------------------------------------------- попытки
    @log_call
    def submit(
        self,
        student_id: str,
        laboratory_id: str,
        score: float,
        comment: str = "",
        *,
        status: SubmissionStatus | str = SubmissionStatus.SUBMITTED,
        submitted_at: datetime | None = None,
    ) -> Submission:
        """Регистрирует попытку; номер назначается автоматически."""
        student = self.get_student(student_id)
        lab = self.get_laboratory(laboratory_id)
        if not student.active:
            raise ValidationError(f"Студент {student_id} деактивирован: сдача невозможна")
        attempts = self._attempts.setdefault((student_id, laboratory_id), [])
        kwargs: dict[str, Any] = {}
        if submitted_at is not None:
            kwargs["submitted_at"] = submitted_at
        try:
            submission = Submission(
                student_id=student_id,
                laboratory_id=laboratory_id,
                attempt=len(attempts) + 1,
                score=score,
                comment=comment,
                status=status,  # type: ignore[arg-type]
                max_score=lab.max_score,
                **kwargs,
            )
        except ValidationError:
            if not attempts:  # не оставляем пустой список после неудачной попытки
                del self._attempts[(student_id, laboratory_id)]
            raise
        attempts.append(submission)
        return submission

    @log_call
    def set_submission_status(
        self,
        student_id: str,
        laboratory_id: str,
        attempt: int,
        status: SubmissionStatus,
        comment: str | None = None,
    ) -> Submission:
        attempts = self._attempts.get((student_id, laboratory_id), [])
        if not 1 <= attempt <= len(attempts):
            raise NotFoundError(
                f"Попытка {attempt} студента {student_id} по работе {laboratory_id} не найдена"
            )
        submission = attempts[attempt - 1]
        submission.status = SubmissionStatus(status)
        if comment is not None:
            submission.comment = comment.strip()
        return submission

    def history(self, student_id: str) -> SubmissionHistory:
        self.get_student(student_id)
        return SubmissionHistory(
            s for (sid, _), attempts in self._attempts.items() if sid == student_id
            for s in attempts
        )

    def iter_submissions(
        self,
        student_id: str | None = None,
        laboratory_id: str | None = None,
        status: SubmissionStatus | None = None,
    ) -> Iterator[Submission]:
        """Генератор попыток с необязательными фильтрами."""
        for submission in self:
            if student_id is not None and submission.student_id != student_id:
                continue
            if laboratory_id is not None and submission.laboratory_id != laboratory_id:
                continue
            if status is not None and submission.status is not status:
                continue
            yield submission

    # ------------------------------------------------------------ статистика
    def _counted(self, student_id: str, laboratory_id: str) -> list[Submission]:
        return [s for s in self._attempts.get((student_id, laboratory_id), ()) if s.is_counted]

    def best_score(self, student_id: str, laboratory_id: str) -> float | None:
        """Лучший результат студента по работе (отклонённые не учитываются)."""
        self.get_student(student_id)
        self.get_laboratory(laboratory_id)
        return max((s.score for s in self._counted(student_id, laboratory_id)), default=None)

    def average_score(self, student_id: str) -> float | None:
        """Средний результат по всем учитываемым попыткам студента."""
        self.get_student(student_id)
        return mean(
            s.score
            for (sid, _), attempts in self._attempts.items() if sid == student_id
            for s in attempts if s.is_counted
        )

    def missing_laboratories(self, student_id: str) -> list[Laboratory]:
        """Работы без принятой попытки (accepted)."""
        self.get_student(student_id)
        return [
            lab for lab in self.list_laboratories()
            if not self._is_accepted(student_id, lab.laboratory_id)
        ]

    def _is_accepted(self, student_id: str, laboratory_id: str) -> bool:
        return any(
            s.status is SubmissionStatus.ACCEPTED
            for s in self._attempts.get((student_id, laboratory_id), ())
        )

    def _points(self, student_id: str) -> tuple[float, int]:
        """Сумма лучших результатов по работам и число учитываемых попыток."""
        total, counted = 0.0, 0
        for lab_id in self._labs:
            scores = [s.score for s in self._counted(student_id, lab_id)]
            if scores:
                total += max(scores)
                counted += len(scores)
        # округление убирает погрешность float (0.1 + 0.2 != 0.3) до сравнений
        return round(total, 6), counted

    def total_points(self, student_id: str) -> float:
        self.get_student(student_id)
        return self._points(student_id)[0]

    def student_report(self, student_id: str) -> StudentReport:
        student = self.get_student(student_id)
        progress: list[LabProgress] = []
        counted_all: list[Submission] = []
        total_points = 0.0
        attempts_count = 0
        for lab in self.list_laboratories():
            attempts = self._attempts.get((student_id, lab.laboratory_id), [])
            counted = [s for s in attempts if s.is_counted]
            best = max((s.score for s in counted), default=None)
            if best is not None:
                total_points += best
            attempts_count += len(attempts)
            counted_all.extend(counted)
            progress.append(
                LabProgress(
                    lab.laboratory_id, lab.title, lab.max_score, len(attempts), best,
                    self._is_accepted(student_id, lab.laboratory_id),
                )
            )
        best_attempt = max(counted_all, key=lambda s: (s.percent, s.score), default=None)
        return StudentReport(
            student=student,
            attempts_count=attempts_count,
            best_score=best_attempt.score if best_attempt else None,
            best_score_max=best_attempt.max_score if best_attempt else None,
            average_score=mean(s.score for s in counted_all),
            completed=sum(1 for p in progress if p.accepted),
            total_labs=len(progress),
            total_points=round(total_points, 6),
            progress=tuple(progress),
            missing=tuple(
                self._labs[p.laboratory_id] for p in progress if not p.accepted
            ),
        )

    def lab_report(self, laboratory_id: str) -> LabReport:
        lab = self.get_laboratory(laboratory_id)
        attempts_count = 0
        best_by_student: dict[str, float] = {}
        accepted: set[str] = set()
        all_scores: list[float] = []
        for (sid, lid), attempts in self._attempts.items():
            if lid != laboratory_id:
                continue
            attempts_count += len(attempts)
            for s in attempts:
                if s.status is SubmissionStatus.ACCEPTED:
                    accepted.add(sid)
                if s.is_counted:
                    all_scores.append(s.score)
                    best_by_student[sid] = max(best_by_student.get(sid, 0.0), s.score)
        top = max(best_by_student.values(), default=None)
        leaders = tuple(
            sorted(
                (self._students[sid] for sid, v in best_by_student.items() if v == top),
                key=lambda s: (s.full_name.casefold(), s.student_id),
            )
        )
        return LabReport(
            laboratory=lab,
            attempts_count=attempts_count,
            students_count=len({sid for (sid, lid) in self._attempts if lid == laboratory_id}),
            accepted_count=len(accepted),
            best_score=top,
            average_score=mean(all_scores),
            distribution=distribution(v / lab.max_score * 100 for v in best_by_student.values()),
            leaders=leaders,
        )

    def ranking(self) -> list[RankedStudent]:
        """Рейтинг активных студентов с хотя бы одной учитываемой попыткой.

        Сортировка: сумма лучших результатов по убыванию, затем имя.
        Равные суммы делят одно место, поэтому лидеров может быть несколько.
        """
        rows: list[tuple[Student, float]] = []
        for student in self._students.values():
            if not student.active:
                continue
            points, counted = self._points(student.student_id)
            if counted:
                rows.append((student, points))
        rows.sort(key=lambda r: (-r[1], r[0].full_name.casefold(), r[0].student_id))
        places = dense_places([points for _, points in rows])
        return [RankedStudent(p, s, pts) for p, (s, pts) in zip(places, rows)]

    def top(self, n: int) -> list[RankedStudent]:
        """Первые ``n`` мест рейтинга (с учётом одинаковых мест)."""
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValidationError("Число мест в рейтинге должно быть положительным")
        return [r for r in self.ranking() if r.place <= n]

    def group_reports(self, group: str | None = None) -> list[GroupReport]:
        """Статистика по учебным группам (только активные студенты)."""
        by_group: dict[str, list[Student]] = {}
        for student in self._students.values():
            if student.active and (group is None or student.group.casefold() == group.casefold()):
                by_group.setdefault(student.group, []).append(student)
        if group is not None and not by_group:
            raise NotFoundError(f"В группе {group} нет активных студентов")
        reports: list[GroupReport] = []
        for name in sorted(by_group, key=str.casefold):
            members = by_group[name]
            points = {s.student_id: self._points(s.student_id) for s in members}
            best = max(p for p, _ in points.values())
            reports.append(
                GroupReport(
                    group=name or "(без группы)",
                    students_count=len(members),
                    attempts_count=sum(
                        len(a) for (sid, _), a in self._attempts.items() if sid in points
                    ),
                    average_points=sum(p for p, _ in points.values()) / len(members),
                    best_points=best,
                    leaders=tuple(
                        sorted(
                            (s for s in members if points[s.student_id][0] == best and best > 0),
                            key=lambda s: (s.full_name.casefold(), s.student_id),
                        )
                    ),
                )
            )
        return reports

    def missing_report(self) -> list[tuple[Student, tuple[Laboratory, ...]]]:
        """Активные студенты, у которых есть несданные работы."""
        result = []
        for student in self.list_students("name"):
            if not student.active:
                continue
            missing = tuple(self.missing_laboratories(student.student_id))
            if missing:
                result.append((student, missing))
        return result

    def iter_report_rows(self, repeat: int = 1) -> Iterator[ReportRow]:
        """Генератор строк плоского отчёта по всем попыткам.

        ``repeat`` повторяет отчёт несколько раз — нужен только для
        профилирования памяти на больших объёмах.
        """
        for _ in range(repeat):
            for (sid, lid), attempts in self._attempts.items():
                name = self._students[sid].full_name
                for s in attempts:
                    yield ReportRow(sid, name, lid, s.attempt, s.score, s.percent, s.status.value)

    # ------------------------------------------------- снимки и сериализация
    def snapshot(self) -> dict[str, Any]:
        """Полная независимая копия состояния (deepcopy)."""
        return {
            "students": copy.deepcopy(self._students),
            "labs": copy.deepcopy(self._labs),
            "attempts": copy.deepcopy(self._attempts),
        }

    @log_call
    def restore(self, snapshot: dict[str, Any]) -> None:
        """Восстанавливает состояние из снимка.

        Снимок копируется ещё раз, поэтому он остаётся независимым и его
        можно применять повторно.
        """
        self._students = copy.deepcopy(snapshot["students"])
        self._labs = copy.deepcopy(snapshot["labs"])
        self._attempts = copy.deepcopy(snapshot["attempts"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "students": [s.to_dict() for s in self._students.values()],
            "laboratories": [lab.to_dict() for lab in self._labs.values()],
            "submissions": [s.to_dict() for s in self],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Course":
        course = cls()
        for item in data.get("students", []):
            student = Student.from_dict(item)
            if student.student_id in course._students:
                raise DuplicateError(f"Студент {student.student_id} встречается дважды")
            course._students[student.student_id] = student
        for item in data.get("laboratories", []):
            lab = Laboratory.from_dict(item)
            if lab.laboratory_id in course._labs:
                raise DuplicateError(f"Работа {lab.laboratory_id} встречается дважды")
            course._labs[lab.laboratory_id] = lab
        for item in data.get("submissions", []):
            course._restore_submission(Submission.from_dict(item))
        return course

    def _restore_submission(self, submission: Submission) -> None:
        self.get_student(submission.student_id)
        self.get_laboratory(submission.laboratory_id)
        attempts = self._attempts.setdefault(
            (submission.student_id, submission.laboratory_id), []
        )
        if submission.attempt != len(attempts) + 1:
            raise ValidationError(
                f"Нарушена нумерация попыток {submission.student_id}/{submission.laboratory_id}: "
                f"ожидалась {len(attempts) + 1}, получена {submission.attempt}"
            )
        attempts.append(submission)


@contextmanager
def transaction(course: Course) -> Iterator[dict[str, Any]]:
    """Транзакция: при любой ошибке состояние курса откатывается к снимку.

    Менеджер отдаёт снимок, сделанный до начала блока (CLI использует его
    как точку возврата для команды undo).

    >>> with transaction(course) as before:
    ...     course.register_student("s1", "Анна")
    ...     raise RuntimeError   # регистрация будет отменена
    """
    saved = course.snapshot()
    try:
        yield saved
    except BaseException:
        course.restore(saved)
        raise
