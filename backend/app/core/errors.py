"""Error aplikasi + pemetaan ke kode HTTP (04_API_SPEC.md §2).

Handler-nya didaftarkan di `app.main`. Semua respons error memakai bentuk
``{"error": {"code", "message", "details"}}``. Stack trace tidak pernah dikirim.
"""


class AppError(Exception):
    """Kesalahan aplikasi yang sudah dipetakan ke HTTP."""

    code: str = "internal_error"
    http_status: int = 500

    def __init__(self, message: str, *, details: list | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class ValidationError(AppError):
    code = "validation_error"
    http_status = 422


class NotFoundError(AppError):
    code = "not_found"
    http_status = 404


class ServiceUnavailableError(AppError):
    code = "service_unavailable"
    http_status = 503


class RateLimitedError(AppError):
    code = "rate_limited"
    http_status = 429


class PayloadTooLargeError(AppError):
    code = "file_too_large"
    http_status = 413


class UnsupportedMediaTypeError(AppError):
    code = "unsupported_media_type"
    http_status = 415
