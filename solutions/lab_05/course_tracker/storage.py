"""Хранилище состояния: JSON-файл с атомарной записью."""
from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Iterator

from .course import Course
from .exceptions import CourseTrackerError, StorageError
from .logging_utils import log_call


@contextmanager
def atomic_write(path: str | Path, newline: str | None = None) -> Iterator[IO[str]]:
    """Контекстный менеджер атомарной записи текстового файла.

    Данные пишутся во временный файл в том же каталоге, сбрасываются на диск
    (``fsync``), и только затем файл подменяется через ``os.replace``.
    Если внутри блока произошла ошибка, временный файл удаляется, а старая
    версия целевого файла остаётся нетронутой.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


class JsonStorage:
    """Загрузка и сохранение курса в JSON."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> Course:
        """Читает курс; если файла нет — возвращает пустой курс."""
        if not self.path.exists():
            return Course()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise StorageError("корневой элемент JSON должен быть объектом")
            return Course.from_dict(data)
        except StorageError:
            raise
        except (OSError, ValueError, TypeError, AttributeError, CourseTrackerError) as exc:
            raise StorageError(f"Не удалось загрузить {self.path}: {exc}") from exc

    @log_call
    def save(self, course: Course) -> None:
        try:
            with atomic_write(self.path) as handle:
                json.dump(course.to_dict(), handle, ensure_ascii=False, indent=2)
        except OSError as exc:
            raise StorageError(f"Не удалось сохранить {self.path}: {exc}") from exc
