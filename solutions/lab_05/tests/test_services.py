"""Модульные тесты сервисного слоя (Course) — без файлов и без CLI."""
import pytest

from course_tracker.course import Course, transaction
from course_tracker.exceptions import DuplicateError, NotFoundError, ValidationError
from course_tracker.models import SubmissionStatus


@pytest.fixture
def course():
    c = Course()
    c.register_student("s001", "Анна Смирнова", "P3120")
    c.register_student("s002", "Борис Иванов", "P3120")
    c.create_laboratory("lab_01", "Базовые типы", 100, tags="python,types")
    c.create_laboratory("lab_02", "Алгоритмы", 50)
    return c


def test_register_student_rejects_duplicate_id(course):
    with pytest.raises(DuplicateError):
        course.register_student("s001", "Другой Человек")
    assert course.student_count == 2


def test_submit_rejects_score_above_lab_maximum(course):
    with pytest.raises(ValidationError):
        course.submit("s001", "lab_02", 51)  # максимум lab_02 = 50
    assert course.submission_count == 0


def test_submit_unknown_student_or_lab(course):
    with pytest.raises(NotFoundError):
        course.submit("nope", "lab_01", 10)
    with pytest.raises(NotFoundError):
        course.submit("s001", "nope", 10)


def test_attempt_numbers_are_assigned_automatically(course):
    first = course.submit("s001", "lab_01", 40)
    second = course.submit("s001", "lab_01", 70)

    assert (first.attempt, second.attempt) == (1, 2)


def test_best_score_over_several_attempts(course):
    course.submit("s001", "lab_01", 40)
    course.submit("s001", "lab_01", 87.5)
    course.submit("s001", "lab_01", 60)

    assert course.best_score("s001", "lab_01") == pytest.approx(87.5)


def test_rejected_attempt_is_not_counted(course):
    course.submit("s001", "lab_01", 95)
    course.set_submission_status("s001", "lab_01", 1, SubmissionStatus.REJECTED)
    course.submit("s001", "lab_01", 60)

    assert course.best_score("s001", "lab_01") == pytest.approx(60)


def test_average_score_of_student(course):
    course.submit("s001", "lab_01", 80)
    course.submit("s001", "lab_01", 90)
    course.submit("s001", "lab_02", 40)

    assert course.average_score("s001") == pytest.approx(70.0)
    assert course.average_score("s002") is None


def test_missing_laboratories(course):
    course.submit("s001", "lab_01", 90)
    course.set_submission_status("s001", "lab_01", 1, SubmissionStatus.ACCEPTED)

    missing = [lab.laboratory_id for lab in course.missing_laboratories("s001")]

    assert missing == ["lab_02"]
    assert [lab.laboratory_id for lab in course.missing_laboratories("s002")] == ["lab_01", "lab_02"]


def test_ranking_shares_place_between_equal_results(course):
    course.register_student("s003", "Виктор Петров", "P3121")
    course.submit("s001", "lab_01", 90)
    course.submit("s002", "lab_01", 90)
    course.submit("s003", "lab_01", 70)

    ranking = course.ranking()

    assert [(r.student.student_id, r.place) for r in ranking] == [("s001", 1), ("s002", 1), ("s003", 2)]
    assert len(course.top(1)) == 2  # два лидера


def test_deactivated_student_keeps_history_but_cannot_submit(course):
    course.submit("s001", "lab_01", 90)
    course.set_student_active("s001", False)

    assert len(course.history("s001")) == 1
    with pytest.raises(ValidationError):
        course.submit("s001", "lab_01", 95)
    assert all(r.student.student_id != "s001" for r in course.ranking())


def test_search_is_case_insensitive(course):
    assert [s.student_id for s in course.search_students("СМИР")] == ["s001"]
    assert [lab.laboratory_id for lab in course.search_laboratories("PYTHON")] == ["lab_01"]


def test_history_can_be_iterated_repeatedly_and_independently(course):
    course.submit("s001", "lab_01", 40)
    course.submit("s001", "lab_01", 70)
    history = course.history("s001")

    first, second = iter(history), iter(history)
    assert next(first).attempt == 1
    assert next(first).attempt == 2
    assert next(second).attempt == 1  # второй итератор не зависит от первого
    assert [s.attempt for s in history] == [1, 2]  # повторный обход
    assert len(history) == 2


def test_snapshot_is_independent_of_current_state(course):
    course.submit("s001", "lab_01", 50)
    snapshot = course.snapshot()

    course.submit("s001", "lab_01", 99)
    course.set_student_active("s002", False)
    course.restore(snapshot)

    assert course.submission_count == 1
    assert course.get_student("s002").active is True
    course.submit("s001", "lab_01", 10)  # изменение после restore не портит снимок
    course.restore(snapshot)
    assert course.submission_count == 1


def test_transaction_rolls_back_on_error(course):
    with pytest.raises(RuntimeError):
        with transaction(course):
            course.register_student("s003", "Виктор Петров")
            course.submit("s003", "lab_01", 10)
            raise RuntimeError("искусственная ошибка")

    assert "s003" not in course
    assert course.submission_count == 0


def test_to_dict_from_dict_round_trip(course):
    course.submit("s001", "lab_01", 87.5, "первая")
    restored = Course.from_dict(course.to_dict())

    assert restored.to_dict() == course.to_dict()


def test_group_leaders_are_equal_despite_float_error(course):
    # 0.1 + 0.2 != 0.3 в float, но суммы баллов считаются равными
    course.submit("s001", "lab_01", 0.1)
    course.submit("s001", "lab_02", 0.2)
    course.submit("s002", "lab_01", 0.3)

    leaders = course.group_reports("P3120")[0].leaders

    assert {s.student_id for s in leaders} == {"s001", "s002"}
