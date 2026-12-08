"""Задание 5. Расширяемый журнал учебного курса."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from statistics import fmean
from typing import Any, overload

from task_4 import Course, Submission


class CourseEvent(ABC):
    """Абстрактное событие курса: общий интерфейс для всех видов событий."""

    def __init__(self, created_at: datetime | None = None) -> None:
        """Запоминает время создания (по умолчанию — текущее)."""
        self._created_at = created_at if created_at is not None else datetime.now()

    @property
    def created_at(self) -> datetime:
        """Время создания события (только чтение)."""
        return self._created_at

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Идентификатор студента, к которому относится событие."""

    @abstractmethod
    def describe(self) -> str:
        """Человекочитаемое описание события."""

    def __repr__(self) -> str:
        """Однозначное представление: имя класса, студент и время."""
        return f"{type(self).__name__}(student_id={self.student_id!r}, created_at={self._created_at:%Y-%m-%d %H:%M})"


class SubmissionEvent(CourseEvent):
    """Сдача лабораторной работы (композиция: событие содержит Submission)."""

    def __init__(self, submission: Submission, created_at: datetime | None = None) -> None:
        """Создаёт событие сдачи."""
        super().__init__(created_at)
        self._submission = submission

    @property
    def student_id(self) -> str:
        """Студент, сдавший работу."""
        return self._submission.student_id

    @property
    def score(self) -> float:
        """Результат попытки."""
        return self._submission.score

    def describe(self) -> str:
        """Описание сдачи."""
        s = self._submission
        return f"{s.student_id} сдал {s.laboratory_id} (попытка {s.attempt}), результат {s.score:g}"


class AttendanceEvent(CourseEvent):
    """Посещение (или пропуск) занятия."""

    def __init__(self, student_id: str, lesson: str, present: bool = True,
                 created_at: datetime | None = None) -> None:
        """Создаёт событие посещаемости."""
        super().__init__(created_at)
        self._student_id = student_id
        self._lesson = lesson
        self._present = present

    @property
    def student_id(self) -> str:
        """Студент."""
        return self._student_id

    def describe(self) -> str:
        """Описание посещения."""
        status = "присутствовал" if self._present else "отсутствовал"
        return f"{self._student_id} {status} на занятии «{self._lesson}»"


class CommentEvent(CourseEvent):
    """Текстовая обратная связь."""

    def __init__(self, student_id: str, author: str, text: str,
                 created_at: datetime | None = None) -> None:
        """Создаёт событие-комментарий."""
        super().__init__(created_at)
        self._student_id = student_id
        self._author = author
        self._text = text

    @property
    def student_id(self) -> str:
        """Студент, которому адресован комментарий."""
        return self._student_id

    def describe(self) -> str:
        """Описание комментария."""
        return f"{self._author} -> {self._student_id}: «{self._text}»"


class DeadlineEvent(CourseEvent):
    """Срок сдачи работы (расширение: render_timeline() при этом не меняется)."""

    def __init__(self, student_id: str, laboratory_id: str, due: datetime,
                 created_at: datetime | None = None) -> None:
        """Создаёт событие-дедлайн."""
        super().__init__(created_at)
        self._student_id = student_id
        self._laboratory_id = laboratory_id
        self._due = due

    @property
    def student_id(self) -> str:
        """Студент, для которого назначен срок."""
        return self._student_id

    def describe(self) -> str:
        """Описание дедлайна."""
        return f"Дедлайн {self._laboratory_id} для {self._student_id}: {self._due:%d.%m.%Y}"


class CourseJournal:
    """Журнал событий в порядке добавления (контейнер с протоколами Python)."""

    def __init__(self, events: Iterable[CourseEvent] = ()) -> None:
        """Создаёт журнал, при необходимости сразу добавляя события."""
        self._events: list[CourseEvent] = []
        for event in events:
            self.add(event)

    def add(self, event: CourseEvent) -> None:
        """Добавляет событие.

        Raises:
            TypeError: если объект не является CourseEvent.
        """
        if not isinstance(event, CourseEvent):
            raise TypeError(f"Ожидался CourseEvent, получено: {type(event).__name__}")
        self._events.append(event)

    def __len__(self) -> int:
        """Количество событий."""
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        """Обход событий (по снимку: добавление во время обхода не ломает цикл)."""
        return iter(tuple(self._events))

    @overload
    def __getitem__(self, index: int) -> CourseEvent: ...
    @overload
    def __getitem__(self, index: slice) -> "CourseJournal": ...

    def __getitem__(self, index: int | slice) -> "CourseEvent | CourseJournal":
        """Индекс возвращает событие, срез — новый журнал."""
        if isinstance(index, slice):
            return CourseJournal(self._events[index])
        if isinstance(index, int):
            return self._events[index]
        raise TypeError(f"Индекс должен быть int или slice, получено: {type(index).__name__}")

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Лениво выдаёт события одного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type[CourseEvent]) -> Iterator[CourseEvent]:
        """Лениво выдаёт события заданного типа (включая подклассы)."""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict[str, Any]:
        """Агрегированные данные; внутренний список наружу не отдаётся."""
        by_type: dict[str, int] = {}
        by_student: dict[str, int] = {}
        for event in self._events:
            by_type[type(event).__name__] = by_type.get(type(event).__name__, 0) + 1
            by_student[event.student_id] = by_student.get(event.student_id, 0) + 1
        return {"total": len(self._events), "by_type": by_type, "by_student": by_student}

    def __str__(self) -> str:
        """Краткое описание журнала."""
        info = self.summary()
        return f"Журнал: {info['total']} событий, студентов: {len(info['by_student'])}"

    def __repr__(self) -> str:
        """Однозначное представление."""
        return f"CourseJournal(events={len(self._events)})"


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события.

    Конкретные типы не проверяются: используется только общий интерфейс
    (created_at и describe()).
    """
    ordered = sorted(events, key=lambda event: event.created_at)
    if not ordered:
        return "(событий нет)"
    return "\n".join(f"{event.created_at:%d.%m.%Y %H:%M} | {event.describe()}" for event in ordered)


class ScoreView:
    """Ленивое итерируемое представление результатов событий сдачи."""

    def __init__(self, journal: CourseJournal) -> None:
        """Запоминает журнал (копия не создаётся — представление «живое»)."""
        self._journal = journal

    def __iter__(self) -> Iterator[float]:
        """Каждый вызов создаёт новый генератор, поэтому обход повторяем."""
        for event in self._journal.events_by_type(SubmissionEvent):
            yield event.score  # type: ignore[attr-defined]


class FilteredJournalView:
    """Ленивое представление журнала: только события, удовлетворяющие предикату."""

    def __init__(self, journal: CourseJournal, predicate: Callable[[CourseEvent], bool]) -> None:
        """Запоминает журнал и предикат."""
        self._journal = journal
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        """Новый генератор при каждом обходе."""
        for event in self._journal:
            if self._predicate(event):
                yield event


def is_attendance(event: CourseEvent) -> bool:
    """Именованный предикат: событие — посещаемость."""
    return isinstance(event, AttendanceEvent)


if __name__ == "__main__":
    from task_4 import Student

    def at(day: int, hour: int, minute: int = 0) -> datetime:
        """Фиксированное время для воспроизводимого вывода."""
        return datetime(2026, 11, day, hour, minute)

    course = Course("Основы программирования")
    course.add_student(Student.from_full_name("S001", "Иванов Иван"))
    course.add_student(Student.from_full_name("S002", "Петрова Анна"))
    course.add_student(Student.from_full_name("S003", "Сидоров Пётр"))

    journal = CourseJournal()
    journal.add(AttendanceEvent("S001", "Лекция 1", True, at(2, 10)))
    journal.add(AttendanceEvent("S002", "Лекция 1", True, at(2, 10, 5)))
    journal.add(AttendanceEvent("S003", "Лекция 1", False, at(2, 10, 10)))
    journal.add(SubmissionEvent(course.submit("S001", "lab_01", 1, 70), at(5, 14)))
    journal.add(SubmissionEvent(course.submit("S001", "lab_01", 2, 90), at(9, 16)))  # вторая попытка
    journal.add(SubmissionEvent(course.submit("S002", "lab_01", 1, 85), at(6, 12)))
    journal.add(SubmissionEvent(course.submit("S003", "lab_02", 1, 55), at(10, 18)))
    journal.add(SubmissionEvent(course.submit("S002", "lab_02", 1, 92), at(11, 9)))
    journal.add(CommentEvent("S001", "Преподаватель", "Исправьте оформление отчёта", at(7, 11)))
    journal.add(AttendanceEvent("S001", "Лекция 2", True, at(9, 10)))
    journal.add(CommentEvent("S002", "Преподаватель", "Отличная работа", at(11, 10)))
    # Событие с более ранним временем, добавленное позже всех:
    journal.add(CommentEvent("S003", "Преподаватель", "Приходите на консультацию", at(4, 9)))

    print("=== Журнал ===")
    print(journal)
    print(repr(journal))
    print("len(journal) =", len(journal))
    print("summary():")
    for key, value in journal.summary().items():
        print(f"  {key}: {value}")

    print("\n=== События студента S001 ===")
    for event in journal.events_for_student("S001"):
        print(" ", event.describe())

    print("\n=== События типа SubmissionEvent ===")
    for event in journal.events_by_type(SubmissionEvent):
        print(" ", event.describe())

    print("\n=== Индекс и срез ===")
    print("journal[0]  :", repr(journal[0]))
    print("journal[-1] :", repr(journal[-1]))
    part = journal[3:6]
    print("journal[3:6]:", repr(part), "->", [type(e).__name__ for e in part])
    print("журнал вне диапазона:", end=" ")
    try:
        journal[100]
    except IndexError as error:
        print("IndexError:", error)

    print("\n=== Временная шкала (по времени, а не по порядку добавления) ===")
    print(render_timeline(journal))

    print("\n=== ScoreView ===")
    scores = ScoreView(journal)
    print("результаты:", list(scores))
    print("повторный обход:", list(scores))
    print(f"количество={sum(1 for _ in scores)}, среднее={fmean(scores):.2f}, "
          f"минимум={min(scores):g}, максимум={max(scores):g}")
    journal.add(SubmissionEvent(course.submit("S003", "lab_02", 2, 75), at(12, 15)))
    print("после новой сдачи (представление «живое»):", list(scores))

    print("\n=== DeadlineEvent: render_timeline() не менялась ===")
    journal.add(DeadlineEvent("S003", "lab_03", datetime(2026, 12, 10), at(12, 16)))
    print(render_timeline(journal.events_for_student("S003")))

    print("\n=== FilteredJournalView ===")
    by_name = FilteredJournalView(journal, is_attendance)
    by_lambda = FilteredJournalView(journal, lambda e: e.student_id == "S002")
    print("именованная функция (посещаемость):", [e.student_id for e in by_name])
    print("lambda (события S002)             :", [type(e).__name__ for e in by_lambda])
    print("повторный обход представления     :", len(list(by_lambda)), "=", len(list(by_lambda)))

    print("\n=== Проверка типов ===")
    try:
        journal.add("не событие")  # type: ignore[arg-type]
    except TypeError as error:
        print("TypeError:", error)
    try:
        CourseEvent()  # type: ignore[abstract]
    except TypeError as error:
        print("TypeError:", error)
