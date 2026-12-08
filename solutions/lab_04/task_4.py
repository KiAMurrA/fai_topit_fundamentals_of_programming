"""Задание 4. Объектная модель системы сдачи лабораторных работ."""

import re
from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Submission:
    """Одна попытка сдачи лабораторной работы.

    Объект неизменяемый (frozen): после успешной проверки в __post_init__
    инварианты нельзя нарушить присваиванием поля.

    Attributes:
        student_id: идентификатор студента (непустая строка).
        laboratory_id: идентификатор лабораторной работы (непустая строка).
        attempt: номер попытки (целое число >= 1).
        score: результат от 0 до 100 включительно.
        comment: необязательный комментарий преподавателя.
    """

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        """Проверяет инварианты объекта.

        Raises:
            ValueError: если нарушено любое из условий.
        """
        if not isinstance(self.student_id, str) or not self.student_id.strip():
            raise ValueError("Идентификатор студента должен быть непустой строкой")
        if not isinstance(self.laboratory_id, str) or not self.laboratory_id.strip():
            raise ValueError("Идентификатор лабораторной работы должен быть непустой строкой")
        if not isinstance(self.attempt, int) or isinstance(self.attempt, bool) or self.attempt < 1:
            raise ValueError(f"Номер попытки должен быть целым числом >= 1, получено: {self.attempt!r}")
        if isinstance(self.score, bool) or not isinstance(self.score, (int, float)):
            raise ValueError(f"Результат должен быть числом, получено: {self.score!r}")
        if not 0 <= self.score <= 100:  # NaN тоже не проходит это сравнение
            raise ValueError(f"Результат должен быть в диапазоне от 0 до 100, получено: {self.score!r}")

    @property
    def sort_key(self) -> tuple[int, float]:
        """Ключ сортировки: сначала номер попытки, затем результат."""
        return self.attempt, self.score


class Student:
    """Студент и его (приватный) список попыток сдачи."""

    _ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,32}")

    def __init__(self, student_id: str, name: str) -> None:
        """Создаёт студента.

        Raises:
            ValueError: если идентификатор некорректен или имя пустое.
        """
        if not self.is_valid_student_id(student_id):
            raise ValueError(
                f"Некорректный идентификатор студента: {student_id!r} "
                "(допустимы латинские буквы, цифры, '-' и '_', длина 1..32)"
            )
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Имя студента не может быть пустым")
        self._student_id = student_id
        self._name = name.strip()
        self._submissions: list[Submission] = []

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> "Student":
        """Альтернативный конструктор: нормализует пробелы и требует фамилию и имя."""
        parts = full_name.split() if isinstance(full_name, str) else []
        if len(parts) < 2:
            raise ValueError("Полное имя должно содержать минимум фамилию и имя")
        return cls(student_id, " ".join(parts))

    @staticmethod
    def is_valid_student_id(student_id: object) -> bool:
        """Проверяет корректность идентификатора без создания объекта."""
        return isinstance(student_id, str) and Student._ID_PATTERN.fullmatch(student_id) is not None

    @property
    def student_id(self) -> str:
        """Идентификатор студента (только чтение)."""
        return self._student_id

    @property
    def name(self) -> str:
        """Имя студента (только чтение)."""
        return self._name

    @property
    def submissions(self) -> tuple[Submission, ...]:
        """Копия списка попыток в виде кортежа: изменить внутренний список нельзя."""
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        """Среднее арифметическое результатов всех попыток (0.0, если попыток нет)."""
        if not self._submissions:
            return 0.0
        return sum(s.score for s in self._submissions) / len(self._submissions)

    def add_submission(self, submission: Submission) -> None:
        """Добавляет попытку.

        Raises:
            TypeError: если передан не Submission.
            ValueError: если работа принадлежит другому студенту или такая попытка уже есть.
        """
        if not isinstance(submission, Submission):
            raise TypeError("Ожидался объект Submission")
        if submission.student_id != self._student_id:
            raise ValueError(
                f"Работа студента {submission.student_id!r} не может быть добавлена студенту {self._student_id!r}"
            )
        for existing in self._submissions:
            if (existing.laboratory_id, existing.attempt) == (submission.laboratory_id, submission.attempt):
                raise ValueError(
                    f"Попытка {submission.attempt} по работе {submission.laboratory_id!r} уже зарегистрирована"
                )
        self._submissions.append(submission)

    def best_score(self, laboratory_id: str) -> float | None:
        """Лучший результат по работе или None, если попыток по ней не было."""
        scores = [s.score for s in self._submissions if s.laboratory_id == laboratory_id]
        return max(scores) if scores else None

    def sorted_submissions(self) -> list[Submission]:
        """Отсортированное представление (по попытке, затем по результату).

        Внутренний список не изменяется: sorted() создаёт новый список.
        """
        return sorted(self._submissions, key=lambda s: s.sort_key)

    def __len__(self) -> int:
        """Количество попыток."""
        return len(self._submissions)

    def __iter__(self) -> Iterator[Submission]:
        """Обход попыток студента (по снимку списка)."""
        return iter(tuple(self._submissions))

    def __str__(self) -> str:
        """Человекочитаемое представление."""
        return f"{self._name} [{self._student_id}]: попыток {len(self)}, средний балл {self.average_score:.2f}"

    def __repr__(self) -> str:
        """Однозначное отладочное представление."""
        return f"Student(student_id={self._student_id!r}, name={self._name!r}, submissions={len(self)})"


class Course:
    """Курс: хранит студентов по идентификатору (композиция Course -> Student)."""

    def __init__(self, title: str = "Курс") -> None:
        """Создаёт пустой курс."""
        self._title = title
        self._students: dict[str, Student] = {}

    @property
    def title(self) -> str:
        """Название курса."""
        return self._title

    def add_student(self, student: Student) -> None:
        """Регистрирует студента.

        Raises:
            ValueError: если студент с таким идентификатором уже есть.
        """
        if student.student_id in self._students:
            raise ValueError(f"Студент {student.student_id!r} уже зарегистрирован")
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по идентификатору.

        Raises:
            KeyError: если студент не найден.
        """
        try:
            return self._students[student_id]
        except KeyError:
            raise KeyError(f"Студент {student_id!r} не найден") from None

    def submit(self, student_id: str, laboratory_id: str, attempt: int, score: float,
               comment: str = "") -> Submission:
        """Создаёт Submission и добавляет его студенту; возвращает созданный объект."""
        student = self.get_student(student_id)
        submission = Submission(student_id, laboratory_id, attempt, score, comment)
        student.add_submission(submission)
        return submission

    def top_students(self, limit: int = 3) -> list[Student]:
        """Лучшие студенты по среднему баллу (при равенстве — по имени)."""
        if limit < 0:
            raise ValueError("limit не может быть отрицательным")
        ranked = sorted(self._students.values(), key=lambda s: (-s.average_score, s.name))
        return ranked[:limit]

    def __contains__(self, student_id: object) -> bool:
        """Проверка `student_id in course` по идентификатору."""
        return student_id in self._students

    def __len__(self) -> int:
        """Число зарегистрированных студентов."""
        return len(self._students)

    def __iter__(self) -> Iterator[Student]:
        """Обход студентов в порядке регистрации."""
        return iter(tuple(self._students.values()))

    def __repr__(self) -> str:
        """Однозначное представление."""
        return f"Course(title={self._title!r}, students={len(self)})"


if __name__ == "__main__":
    print("=== Submission: корректные и некорректные данные ===")
    ok = Submission("S001", "lab_01", 1, 85.5, "Хорошо")
    print(ok)
    bad_cases = [
        ("пустой student_id", dict(student_id="", laboratory_id="lab_01", attempt=1, score=50)),
        ("пустой laboratory_id", dict(student_id="S001", laboratory_id=" ", attempt=1, score=50)),
        ("attempt = 0", dict(student_id="S001", laboratory_id="lab_01", attempt=0, score=50)),
        ("score = 101", dict(student_id="S001", laboratory_id="lab_01", attempt=1, score=101)),
        ("score = -1", dict(student_id="S001", laboratory_id="lab_01", attempt=1, score=-1)),
    ]
    for label, kwargs in bad_cases:
        try:
            Submission(**kwargs)  # type: ignore[arg-type]
        except ValueError as error:
            print(f"{label:<22} -> ValueError: {error}")
    try:
        ok.score = 100  # type: ignore[misc]
    except Exception as error:  # FrozenInstanceError
        print(f"изменение поля          -> {type(error).__name__}")

    print("\n=== Сравнение по содержимому ===")
    a = Submission("S001", "lab_01", 1, 70)
    b = Submission("S001", "lab_01", 1, 70)
    print("a == b:", a == b, "| a is b:", a is b)
    print("a == Submission('S001','lab_01',1,71):", a == Submission("S001", "lab_01", 1, 71))

    print("\n=== Student ===")
    ivan = Student.from_full_name("S001", "  Иванов    Иван  ")
    print(repr(ivan))
    print("Student.is_valid_student_id('S001') =", Student.is_valid_student_id("S001"))
    print("Student.is_valid_student_id('S 01') =", Student.is_valid_student_id("S 01"))
    print("Student.is_valid_student_id('')     =", Student.is_valid_student_id(""))
    for submission in (Submission("S001", "lab_02", 2, 60), Submission("S001", "lab_01", 2, 90),
                       Submission("S001", "lab_01", 1, 70)):
        ivan.add_submission(submission)
    print(ivan)
    print("best_score('lab_01') =", ivan.best_score("lab_01"))
    print("best_score('lab_09') =", ivan.best_score("lab_09"))
    print("average_score        =", round(ivan.average_score, 2))
    print("порядок внутреннего списка:", [(s.laboratory_id, s.attempt) for s in ivan])
    print("sorted_submissions        :", [(s.attempt, s.score) for s in ivan.sorted_submissions()])
    print("порядок после сортировки  :", [(s.laboratory_id, s.attempt) for s in ivan])
    try:
        ivan.submissions.append(Submission("S001", "lab_03", 1, 10))  # type: ignore[attr-defined]
    except AttributeError as error:
        print("submissions.append ->", error)
    try:
        ivan.add_submission(Submission("S001", "lab_01", 1, 99))
    except ValueError as error:
        print("дубликат попытки ->", error)
    try:
        ivan.add_submission(Submission("S999", "lab_01", 3, 99))
    except ValueError as error:
        print("чужая работа ->", error)

    print("\n=== Course ===")
    course = Course("Основы программирования")
    course.add_student(ivan)
    course.add_student(Student.from_full_name("S002", "Петрова Анна"))
    course.add_student(Student.from_full_name("S003", "Сидоров Пётр"))
    course.add_student(Student("S004", "Кузнецова Мария"))
    course.submit("S002", "lab_01", 1, 95)
    course.submit("S002", "lab_02", 1, 88, "Отлично")
    course.submit("S003", "lab_01", 1, 55)
    print(repr(course))
    print("top_students(3):")
    for place, student in enumerate(course.top_students(), start=1):
        print(f"  {place}. {student}")
    try:
        course.add_student(Student("S001", "Дубликат Иван"))
    except ValueError as error:
        print("повторная регистрация ->", error)
    try:
        course.get_student("S404")
    except KeyError as error:
        print("get_student ->", error)

    print("\n=== Стандартные функции и операторы ===")
    print("len(ivan)            =", len(ivan))
    print("len(course)          =", len(course))
    print("'S001' in course     =", "S001" in course)
    print("'S404' in course     =", "S404" in course)
    iterator = iter(course)
    print("next(iter(course))   =", repr(next(iterator)))
    print("[s.student_id for s in course] =", [s.student_id for s in course])
    print("max(ivan, key=score) =", max(ivan, key=lambda s: s.score))
    print("sum(1 for _ in ivan) =", sum(1 for _ in ivan))
