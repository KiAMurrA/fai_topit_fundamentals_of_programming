"""Задание 2. Собственный итератор StepRange.

StepRange — итерируемый объект (iterable), StepRangeIterator — одноразовый
итератор с состоянием конкретного обхода.
"""

import sys
import time
from typing import Any


class StepRangeIterator:
    """Итератор по последовательности start, start+step, ... (до stop, не включая)."""

    def __init__(self, start: int, stop: int, step: int) -> None:
        """Сохраняет границы и текущее значение обхода."""
        self._current = start
        self._stop = stop
        self._step = step

    def __iter__(self) -> "StepRangeIterator":
        """Итератор возвращает сам себя (требование протокола итератора)."""
        return self

    def __next__(self) -> int:
        """Возвращает очередное значение или возбуждает StopIteration."""
        if self._step > 0:
            finished = self._current >= self._stop
        else:
            finished = self._current <= self._stop
        if finished:
            raise StopIteration
        value = self._current
        self._current += self._step
        return value

    def __repr__(self) -> str:
        """Показывает состояние обхода (для отладки и отчёта)."""
        return f"StepRangeIterator(current={self._current}, stop={self._stop}, step={self._step})"


class StepRange:
    """Последовательность целых чисел с произвольным ненулевым шагом.

    Значения не хранятся: объект помнит только start, stop и step.
    """

    def __init__(self, start: int, stop: int, step: int = 1) -> None:
        """Проверяет параметры и сохраняет их.

        Raises:
            TypeError: если параметр не является целым числом.
            ValueError: если шаг равен нулю.
        """
        for name, value in (("start", start), ("stop", stop), ("step", step)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"Параметр {name} должен быть целым числом, получено: {value!r}")
        if step == 0:
            raise ValueError("Шаг step не может быть равен нулю: последовательность была бы бесконечной")
        self._start = start
        self._stop = stop
        self._step = step

    @property
    def start(self) -> int:
        """Начало последовательности (включительно)."""
        return self._start

    @property
    def stop(self) -> int:
        """Конец последовательности (не включается)."""
        return self._stop

    @property
    def step(self) -> int:
        """Шаг последовательности."""
        return self._step

    def __iter__(self) -> StepRangeIterator:
        """Каждый вызов создаёт НОВЫЙ независимый итератор."""
        return StepRangeIterator(self._start, self._stop, self._step)

    def __len__(self) -> int:
        """Число элементов, вычисленное по формуле за O(1)."""
        if self._step > 0:
            span = self._stop - self._start
            step = self._step
        else:
            span = self._start - self._stop
            step = -self._step
        if span <= 0:
            return 0
        return (span + step - 1) // step

    def __contains__(self, value: Any) -> bool:
        """Проверка принадлежности вычислением за O(1), без перебора."""
        if not isinstance(value, int):
            return False
        if self._step > 0:
            in_bounds = self._start <= value < self._stop
        else:
            in_bounds = self._stop < value <= self._start
        return in_bounds and (value - self._start) % self._step == 0

    def __repr__(self) -> str:
        """Однозначное представление: StepRange(start=..., stop=..., step=...)."""
        return f"StepRange(start={self._start}, stop={self._stop}, step={self._step})"


def linear_contains(sequence: StepRange, target: int) -> tuple[bool, int]:
    """Явный последовательный поиск; возвращает (найдено, число проверенных элементов)."""
    checked = 0
    for item in sequence:
        checked += 1
        if item == target:
            return True, checked
    return False, checked


if __name__ == "__main__":
    print("=== Пример из условия ===")
    numbers = StepRange(2, 11, 3)
    print(list(numbers))  # [2, 5, 8]

    print("\n=== Проверка граничных случаев ===")
    print("StepRange(0, 5, 1)  ->", list(StepRange(0, 5, 1)))
    print("StepRange(5, 0, -1) ->", list(StepRange(5, 0, -1)))
    print("StepRange(0, 0, 1)  ->", list(StepRange(0, 0, 1)))
    print("StepRange(0, 5, -1) ->", list(StepRange(0, 5, -1)))
    print("StepRange(10, 0, -4) ->", list(StepRange(10, 0, -4)))

    print("\n=== Нулевой шаг ===")
    try:
        StepRange(0, 10, 0)
    except ValueError as error:
        print("ValueError:", error)
    try:
        StepRange(0, 10.5, 1)  # type: ignore[arg-type]
    except TypeError as error:
        print("TypeError:", error)

    print("\n=== Многократный обход одного объекта ===")
    r = StepRange(0, 4)
    print("обход 1:", list(r))
    print("обход 2:", list(r))

    print("\n=== Два независимых итератора ===")
    shared = StepRange(10, 40, 10)
    it_a, it_b = iter(shared), iter(shared)
    print(f"{'шаг':<5}{'действие':<12}{'значение':<10}{'итератор A':<52}итератор B")
    print(f"{0:<5}{'старт':<12}{'-':<10}{it_a!r:<52}{it_b!r}")
    plan = [("A", it_a), ("A", it_a), ("B", it_b), ("A", it_a), ("B", it_b), ("B", it_b)]
    for number, (name, it) in enumerate(plan, start=1):
        try:
            value = next(it)
        except StopIteration:
            value = "Stop"
        print(f"{number:<5}{'next(' + name + ')':<12}{value!s:<10}{it_a!r:<52}{it_b!r}")

    print("\n=== len(), in, repr() ===")
    r = StepRange(2, 11, 3)
    print("repr:", repr(r))
    print("len(StepRange(2, 11, 3))  =", len(r))
    print("len(StepRange(5, 0, -2))  =", len(StepRange(5, 0, -2)))
    print("len(StepRange(0, 0, 1))   =", len(StepRange(0, 0, 1)))
    print("5 in StepRange(2, 11, 3)  =", 5 in r)
    print("6 in StepRange(2, 11, 3)  =", 6 in r)
    print("11 in StepRange(2, 11, 3) =", 11 in r)
    print("3 in StepRange(9, 0, -3)  =", 3 in StepRange(9, 0, -3))
    # Сверка с эталоном (range используется ТОЛЬКО для проверки результата):
    checks = [(0, 20, 3), (20, 0, -3), (5, 5, 1), (0, 1, 7), (-10, 10, 4), (10, -10, -4)]
    all_ok = True
    for args in checks:
        mine, ref = StepRange(*args), range(*args)
        all_ok &= len(mine) == len(ref) and list(mine) == list(ref)
        all_ok &= all((x in mine) == (x in ref) for x in range(-15, 25))
    print("Сверка с встроенным range:", "OK" if all_ok else "ОШИБКА")

    print("\n=== Сравнение числа операций: __contains__ и перебор ===")
    big = StepRange(0, 1_000_000, 3)
    target = 999_999  # последний элемент диапазона (999999 = 3 * 333333)
    t0 = time.perf_counter()
    found_linear, checked = linear_contains(big, target)
    t_linear = time.perf_counter() - t0
    t0 = time.perf_counter()
    found_fast = target in big
    t_fast = time.perf_counter() - t0
    print(f"перебор:       найдено={found_linear}, проверено элементов={checked}, время={t_linear * 1000:.2f} мс")
    print(f"__contains__:  найдено={found_fast}, операций: 2 сравнения границ + 1 остаток = O(1), время={t_fast * 1000:.4f} мс")

    print("\n=== Память ===")
    print("sys.getsizeof(StepRange(0, 10))            =", sys.getsizeof(StepRange(0, 10)), "байт")
    print("sys.getsizeof(StepRange(0, 10**9))         =", sys.getsizeof(StepRange(0, 10**9)), "байт")
    print("sys.getsizeof(list(StepRange(0, 10**6)))   =", sys.getsizeof(list(StepRange(0, 10**6))), "байт (только массив указателей)")
