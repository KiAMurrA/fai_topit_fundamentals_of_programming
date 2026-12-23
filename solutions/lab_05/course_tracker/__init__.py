"""CourseTracker — консольное приложение для учёта сдачи лабораторных работ."""
import logging

__version__ = "1.0"

# Без настройки логирования (например, в тестах) библиотека ничего не выводит.
logging.getLogger("course_tracker").addHandler(logging.NullHandler())
