from pydantic import BaseModel


class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def forbidden():
    return DomainError("FORBIDDEN", "Access denied", 403)


def unauthorized():
    return DomainError("UNAUTHORIZED", "Invalid or expired credentials", 401)


# Shared response contract for OpenAPI and HTTP error handling.


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
