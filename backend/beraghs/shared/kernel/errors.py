from __future__ import annotations


class DomainError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ValidationError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__("VALIDATION_ERROR", message)


class DuplicateActiveOrderError(DomainError):
    def __init__(self, student_id: str, course_id: str, existing_order_id: str) -> None:
        super().__init__(
            "DUPLICATE_ACTIVE_ORDER",
            f'Student "{student_id}" already has an active order ("{existing_order_id}") for course "{course_id}".',
        )
        self.student_id = student_id
        self.course_id = course_id
        self.existing_order_id = existing_order_id


class InvalidOrderTransitionError(DomainError):
    def __init__(self, order_id: str, from_status: str, action: str) -> None:
        super().__init__(
            "INVALID_ORDER_TRANSITION",
            f'Cannot perform "{action}" on order "{order_id}" in status "{from_status}".',
        )
        self.order_id = order_id
        self.from_status = from_status
        self.action = action


class AccessDeniedError(DomainError):
    def __init__(self, reason: str, message: str | None = None) -> None:
        super().__init__("ACCESS_DENIED", message or f"Access denied: {reason}")
        self.reason = reason


class NotFoundError(DomainError):
    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__("NOT_FOUND", f'{resource} "{resource_id}" was not found.')
        self.resource = resource
        self.resource_id = resource_id
