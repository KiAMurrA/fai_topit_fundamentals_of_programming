"""Задание 1. Протокол итерации.

Исследование iter()/next()/StopIteration, ручной сбор элементов (consume)
и упрощённые аналоги enumerate() и zip().
"""

from collections.abc import Iterable, Iterator
from typing import Any


def consume(iterable: Iterable[Any]) -> list:
    """Собирает элементы iterable, вручную используя iter() и next().

    Цикл for, list(iterable) и готовые функции накопления не используются:
    конец данных определяется по исключению StopIteration.
    """
    iterator = iter(iterable)
    result: list = []
    while True:
        try:
            item = next(iterator)
        except StopIteration:
            break
        result.append(item)
    return result


def my_enumerate(iterable: Iterable[Any], start: int = 0) -> Iterator[tuple[int, Any]]:
    """Упрощённый аналог enumerate(): лениво выдаёт пары (индекс, элемент)."""
    iterator = iter(iterable)
    index = start
    while True:
        try:
            item = next(iterator)
        except StopIteration:
            return  # внутри генератора вместо raise StopIteration (PEP 479)
        yield index, item
        index += 1


def my_zip(first: Iterable[Any], second: Iterable[Any]) -> Iterator[tuple[Any, Any]]:
    """Упрощённый аналог zip() для двух источников.

    Работа завершается, когда закончился самый короткий источник.
    """
    iterator_1 = iter(first)
    iterator_2 = iter(second)
    while True:
        try:
            item_1 = next(iterator_1)
            item_2 = next(iterator_2)
        except StopIteration:
            return
        yield item_1, item_2


def squares_generator(limit: int) -> Iterator[int]:
    """Вспомогательный генератор квадратов для проверки my_enumerate/my_zip."""
    for number in range(limit):
        yield number * number


def _section(title: str) -> None:
    print(f"\n=== {title} ===")


if __name__ == "__main__":
    # ------------------------------------------------------------------
    # 1. Исследование протокола итерации
    # ------------------------------------------------------------------
    _section("iter() и next()")
    values = [10, 20, 30]
    iterator = iter(values)

    print(iterator is values)  # False: список — iterable, а не iterator
    print(iter(iterator) is iterator)  # True: iter(iterator) возвращает сам итератор
    print(next(iterator))  # 10
    print(next(iterator))  # 20
    print(next(iterator))  # 30

    # Четвёртый вызов next() возбуждает StopIteration.
    # print(next(iterator))  # StopIteration
    try:
        print(next(iterator))
    except StopIteration as error:
        print(f"Зафиксировано исключение: {type(error).__name__} (args={error.args})")

    # ------------------------------------------------------------------
    # 2. consume()
    # ------------------------------------------------------------------
    _section("consume()")
    partially_used = iter([1, 2, 3, 4, 5])
    next(partially_used)  # забираем 1
    next(partially_used)  # забираем 2

    samples: list[tuple[str, Iterable[Any]]] = [
        ("список", [1, 2, 3]),
        ("кортеж", (4, 5, 6)),
        ("строка", "abc"),
        ("range", range(3, 8)),
        ("частично использованный итератор", partially_used),
    ]
    for name, source in samples:
        print(f"{name:<34} -> {consume(source)}")

    # ------------------------------------------------------------------
    # 3. Повторный обход списка и итератора
    # ------------------------------------------------------------------
    _section("Повторный обход: список и его итератор")
    data = [1, 2, 3]
    print("список, обход 1:  ", consume(data))
    print("список, обход 2:  ", consume(data))
    data_iterator = iter(data)
    print("итератор, обход 1:", consume(data_iterator))
    print("итератор, обход 2:", consume(data_iterator))
    # Список при каждом iter() создаёт НОВЫЙ итератор со своим состоянием,
    # а итератор хранит состояние внутри себя и после исчерпания остаётся пустым.

    # ------------------------------------------------------------------
    # 4. my_enumerate() и my_zip()
    # ------------------------------------------------------------------
    from task_2 import StepRange  # импорт здесь, чтобы не создавать зависимость при импорте модуля

    _section("my_enumerate()")
    print("список    :", consume(my_enumerate(["a", "b", "c"])))
    print("start=1   :", consume(my_enumerate("xyz", start=1)))
    print("генератор :", consume(my_enumerate(squares_generator(4))))
    print("StepRange :", consume(my_enumerate(StepRange(10, 0, -3))))
    print("эталон    :", list(enumerate(["a", "b", "c"])) == consume(my_enumerate(["a", "b", "c"])))

    _section("my_zip()")
    print("списки          :", consume(my_zip([1, 2, 3], ["a", "b", "c"])))
    print("разная длина    :", consume(my_zip("abcdef", [10, 20])))
    print("строка+генерат. :", consume(my_zip("abc", squares_generator(10))))
    print("StepRange+list  :", consume(my_zip(StepRange(0, 10, 2), ["x", "y", "z"])))
    print("StepRange x2    :", consume(my_zip(StepRange(0, 100, 25), StepRange(5, 0, -2))))
    print("эталон          :", list(zip("abcdef", [10, 20])) == consume(my_zip("abcdef", [10, 20])))
