"""Иерархия исключений приложения CourseTracker.

CourseTrackerError
├── ValidationError        — нарушен инвариант модели или некорректные входные данные
│   └── DuplicateError     — повторная регистрация уникального идентификатора
├── NotFoundError          — студент / работа / попытка не найдены
├── StorageError           — ошибки чтения и записи файлов
│   └── ImportDataError    — файл импорта нельзя разобрать целиком
└── CommandError           — неверная команда или неверное число аргументов в CLI

Все ошибки предметной области наследуются от одного класса, поэтому CLI
может перехватить их единым ``except CourseTrackerError`` и показать
понятное сообщение, не завершаясь аварийно.
"""


class CourseTrackerError(Exception):
    """Базовое исключение приложения."""


class ValidationError(CourseTrackerError):
    """Нарушен инвариант предметной области."""


class DuplicateError(ValidationError):
    """Объект с таким идентификатором уже существует."""


class NotFoundError(CourseTrackerError):
    """Запрошенный объект не найден."""


class StorageError(CourseTrackerError):
    """Ошибка чтения или записи данных."""


class ImportDataError(StorageError):
    """Файл импорта имеет неверную структуру."""


class CommandError(CourseTrackerError):
    """Ошибка в команде пользователя."""
