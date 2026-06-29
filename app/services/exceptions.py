"""Исключения сервисного слоя"""


class ServiceError(Exception):
    """Базовое исключение для ожидаемых ошибок бизнес-логики"""


class NotFoundError(ValueError, ServiceError):
    """Запрошенная сущность не найдена"""


class BadRequestError(ValueError, ServiceError):
    """Запрос противоречит модели данных или правилам домена"""


class ConflictError(ValueError, ServiceError):
    """Операция конфликтует с текущим состоянием данных"""
