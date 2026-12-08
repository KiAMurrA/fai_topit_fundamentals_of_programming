"""Задание 3. Генераторы и ленивый конвейер обработки измерений."""

import time
import tracemalloc
from collections import deque
from collections.abc import Iterable, Iterator
from typing import Any


def read_measurements(lines: Iterable[str]) -> Iterator[float]:
    """Преобразует непустые строки в вещественные числа.

    Пустые строки (и строки из одних пробелов) пропускаются.

    Raises:
        ValueError: если непустая строка не является числом.
    """
    for line in lines:
        text = line.strip()
        if not text:
            continue
        try:
            yield float(text)
        except ValueError:
            raise ValueError(f"Некорректное измерение: {line!r}") from None


def filter_range(values: Iterable[float], minimum: float, maximum: float) -> Iterator[float]:
    """Пропускает только значения из закрытого диапазона [minimum, maximum].

    Raises:
        ValueError: если minimum > maximum (проверка выполняется при первом next()).
    """
    if minimum > maximum:
        raise ValueError(f"minimum ({minimum}) не может быть больше maximum ({maximum})")
    for value in values:
        if minimum <= value <= maximum:
            yield value


def moving_average(values: Iterable[float], window_size: int) -> Iterator[float]:
    """Выдаёт скользящее среднее для окна размера window_size.

    Окно хранится в deque(maxlen=window_size), то есть в памяти находятся
    только последние window_size элементов. Первое значение выдаётся, когда
    окно заполнено.

    Raises:
        ValueError: если window_size не является положительным целым числом
            (проверка выполняется при первом next(), как у любого генератора).
    """
    if not isinstance(window_size, int) or isinstance(window_size, bool) or window_size < 1:
        raise ValueError(f"Размер окна должен быть целым числом >= 1, получено: {window_size!r}")
    window: deque[float] = deque(maxlen=window_size)
    for value in values:
        window.append(value)
        if len(window) == window_size:
            yield sum(window) / window_size


def take(n: int, iterable: Iterable[Any]) -> Iterator[Any]:
    """Лениво выдаёт не более n первых элементов (лишнего элемента не читает)."""
    if n < 0:
        raise ValueError("n не может быть отрицательным")
    iterator = iter(iterable)
    for _ in range(n):
        try:
            yield next(iterator)
        except StopIteration:
            return


def drop(n: int, iterable: Iterable[Any]) -> Iterator[Any]:
    """Пропускает n первых элементов и лениво выдаёт остальные."""
    if n < 0:
        raise ValueError("n не может быть отрицательным")
    iterator = iter(iterable)
    for _ in range(n):
        try:
            next(iterator)
        except StopIteration:
            return
    yield from iterator


def batch(iterable: Iterable[Any], size: int) -> Iterator[tuple[Any, ...]]:
    """Лениво группирует элементы в кортежи длины size (последний может быть короче)."""
    if not isinstance(size, int) or size < 1:
        raise ValueError(f"size должен быть целым числом >= 1, получено: {size!r}")
    iterator = iter(iterable)
    while True:
        chunk: list[Any] = []
        for item in iterator:
            chunk.append(item)
            if len(chunk) == size:
                break
        if not chunk:
            return
        yield tuple(chunk)


def build_pipeline(lines: Iterable[str], minimum: float = 5.0, maximum: float = 50.0,
                   window_size: int = 2) -> Iterator[float]:
    """Собирает конвейер: строки -> числа -> фильтр диапазона -> скользящее среднее."""
    numbers = read_measurements(lines)
    in_range = filter_range(numbers, minimum, maximum)
    return moving_average(in_range, window_size)


def traced_lines(lines: Iterable[str]) -> Iterator[str]:
    """Генератор-обёртка, печатающий момент чтения каждой строки (демонстрация лени)."""
    for line in lines:
        print(f"    [источник] прочитана строка {line!r}")
        yield line


def synthetic_lines(count: int) -> Iterator[str]:
    """Лениво порождает count строк: числа 10..22, выбросы 100.0 и пустые строки."""
    for i in range(count):
        if i % 10 == 9:
            yield ""
        elif i % 25 == 24:
            yield "100.0"
        else:
            yield f"{10 + (i * 7) % 13}.5"


def eager_pipeline_peak(count: int) -> tuple[int, float]:
    """Тот же конвейер, но на каждом этапе создаётся новый список. Возвращает (сумма-контроль, пик)."""
    tracemalloc.start()
    lines = list(synthetic_lines(count))                         # список строк
    numbers = [float(s) for s in lines if s.strip()]             # список чисел
    in_range = [x for x in numbers if 5.0 <= x <= 50.0]          # список после фильтра
    averages = [sum(in_range[i - 1:i + 2]) / 3 for i in range(1, len(in_range) - 1)]  # окно 3
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return len(averages), peak


def lazy_pipeline_peak(count: int) -> tuple[int, float]:
    """Ленивый конвейер с тем же результатом: ни один этап не хранит список."""
    tracemalloc.start()
    total = sum(1 for _ in build_pipeline(synthetic_lines(count), window_size=3))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return total, peak


def _section(title: str) -> None:
    print(f"\n=== {title} ===")


if __name__ == "__main__":
    raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]
    original = list(raw_lines)

    _section("Конвейер: строки -> числа -> диапазон [5; 50] -> среднее по окну 2")
    pipeline = build_pipeline(raw_lines, 5.0, 50.0, 2)
    print("тип конвейера:", type(pipeline).__name__)
    first = next(pipeline)
    second = next(pipeline)
    print("первые два значения:", first, second)
    rest = list(pipeline)
    print("остаток списком   :", rest)
    print("повторный обход исчерпанного генератора:", list(pipeline))
    try:
        next(pipeline)
    except StopIteration:
        print("next() у исчерпанного генератора -> StopIteration")
    new_pipeline = build_pipeline(raw_lines, 5.0, 50.0, 2)
    print("новый конвейер    :", list(new_pipeline))
    print("исходные строки не изменились:", raw_lines == original)

    _section("Промежуточные этапы по отдельности")
    print("read_measurements:", list(read_measurements(raw_lines)))
    print("filter_range     :", list(filter_range(read_measurements(raw_lines), 5.0, 50.0)))
    print("moving_average(3):", list(build_pipeline(raw_lines, 5.0, 50.0, 3)))

    _section("Ленивость: порядок чтения источника")
    lazy = build_pipeline(traced_lines(raw_lines), 5.0, 50.0, 2)
    print("конвейер создан, ни одна строка ещё не прочитана")
    print("  next() ->", next(lazy))
    print("  next() ->", next(lazy))

    _section("Проверка некорректных параметров")
    for bad_window in (0, -3, 2.5):
        try:
            next(moving_average([1.0, 2.0, 3.0], bad_window))  # type: ignore[arg-type]
        except ValueError as error:
            print(f"window_size={bad_window!r}: ValueError: {error}")
    try:
        next(filter_range([1.0], 10.0, 5.0))
    except ValueError as error:
        print("filter_range(10, 5): ValueError:", error)
    try:
        list(read_measurements(["1.5", "abc"]))
    except ValueError as error:
        print("read_measurements:", error)

    _section("Включения и генераторное выражение")
    even_squares = [x * x for x in range(1, 21) if x % 2 == 0]
    print("квадраты чётных 1..20:", even_squares)
    words = ["alpha", "", "beta", "gamma", "", "pi", "delta", "ab"]
    lengths = {len(w) for w in words if w}
    print("множество длин непустых строк:", sorted(lengths))
    squares_map = {n: n * n for n in range(1, 11)}
    print("словарь число:квадрат:", squares_map)

    N = 1_000_000
    # Время измеряем БЕЗ tracemalloc (он сильно замедляет выполнение), память — отдельно.
    t0 = time.perf_counter()
    total_gen = sum(x * x for x in range(N))
    t_gen = time.perf_counter() - t0
    t0 = time.perf_counter()
    total_list = sum([x * x for x in range(N)])
    t_list = time.perf_counter() - t0

    tracemalloc.start()
    sum(x * x for x in range(N))
    _, peak_gen = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    tracemalloc.start()
    sum([x * x for x in range(N)])
    _, peak_list = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"\nсумма квадратов range({N:_}):")
    print(f"  генераторное выражение: {total_gen}, пик памяти {peak_gen / 1024:.1f} КиБ, время {t_gen * 1000:.0f} мс")
    print(f"  list comprehension    : {total_list}, пик памяти {peak_list / 1024 / 1024:.1f} МиБ, время {t_list * 1000:.0f} мс")

    _section("take / drop / batch")
    print("take(3, count)  :", list(take(3, iter(range(100)))))
    print("take(10, [1,2]) :", list(take(10, [1, 2])))
    print("drop(2, 'abcde'):", list(drop(2, "abcde")))
    print("batch('abcdefg', 3):", list(batch("abcdefg", 3)))
    source = iter(range(10))
    print("take(0) не читает источник:", list(take(0, source)), "-> next(source) =", next(source))

    _section("Пакеты обработанных значений (30 строк, окно 3)")
    processed = build_pipeline(synthetic_lines(30), 5.0, 50.0, 3)
    for number, pack in enumerate(take(3, batch(processed, 4)), start=1):
        print(f"  пакет {number}:", [round(v, 3) for v in pack])
    skipped = build_pipeline(synthetic_lines(30), 5.0, 50.0, 3)
    print("  drop(5) + take(3):", [round(v, 3) for v in take(3, drop(5, skipped))])

    _section("tracemalloc: ленивый конвейер и список на каждом этапе (100 000 значений)")
    n_eager, peak_eager = eager_pipeline_peak(100_000)
    n_lazy, peak_lazy = lazy_pipeline_peak(100_000)
    print(f"  списки на каждом этапе: {n_eager} результатов, пик {peak_eager / 1024 / 1024:.2f} МиБ")
    print(f"  ленивый конвейер      : {n_lazy} результатов, пик {peak_lazy / 1024:.2f} КиБ")
    print(f"  отношение пиков       : {peak_eager / peak_lazy:.0f}x")
