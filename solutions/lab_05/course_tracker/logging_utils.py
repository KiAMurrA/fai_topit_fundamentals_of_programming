"""Логирование и декоратор журналирования вызовов."""
from __future__ import annotations

import functools
import logging
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

LOGGER_NAME = "course_tracker"


def setup_logging(log_path: str | Path, level: int = logging.INFO) -> None:
    """Настраивает запись журнала в файл (консоль не засоряется)."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if any(getattr(h, "_course_tracker", False) for h in logger.handlers):
        return
    handler = logging.FileHandler(path, encoding="utf-8")
    handler._course_tracker = True  # type: ignore[attr-defined]
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    logger.addHandler(handler)


def _short(value: Any, limit: int = 60) -> str:
    text = repr(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def log_call(func: F) -> F:
    """Декоратор: пишет в журнал вызов, длительность и ошибку метода.

    ``functools.wraps`` сохраняет имя и docstring исходной функции.
    Первый аргумент (``self``) в журнал не попадает.
    """
    logger = logging.getLogger(f"{LOGGER_NAME}.{func.__module__.rpartition('.')[2]}")

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        shown = ", ".join(
            [_short(a) for a in args[1:]] + [f"{k}={_short(v)}" for k, v in kwargs.items()]
        )
        started = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception as exc:
            logger.warning("%s(%s) отклонён: %s: %s", func.__name__, shown, type(exc).__name__, exc)
            raise
        elapsed = (time.perf_counter() - started) * 1000
        logger.info("%s(%s) выполнен за %.3f мс", func.__name__, shown, elapsed)
        return result

    return wrapper  # type: ignore[return-value]
