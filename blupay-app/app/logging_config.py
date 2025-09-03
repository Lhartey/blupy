import logging
from pythonjsonlogger import jsonlogger

# We can use a ContextVar to store request-specific data
# that can be accessed by the logger.
from contextvars import ContextVar
from app.config import settings


request_id_var = ContextVar("request_id", default="<no_request_id>")


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        log_record["request_id"] = request_id_var.get()
        # Add service name for better context in production
        if "name" not in log_record:
            log_record["name"] = record.name
        if "level" not in log_record:
            log_record["level"] = record.levelname


LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - [%(request_id)s] - %(message)s"
        },
        "json": {
            "()": CustomJsonFormatter,
            "format": "%(asctime)s %(name)s %(levelname)s %(request_id)s %(message)s"
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",  # Use 'json' for production
            "level": "INFO",
        },
    },
    "loggers": {
        "": {  # root logger
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "uvicorn.error": {
            "level": "INFO",
        },
        "uvicorn.access": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}

# If in production, switch to the JSON formatter for all console output
if settings.app_env == "production":
    LOGGING_CONFIG["handlers"]["console"]["formatter"] = "json"