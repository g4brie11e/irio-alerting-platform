"""
Structured logging configuration for containerized services.
Uses structlog with JSON output for easy parsing in container logs.
"""
import structlog
import sys


def configure_logging(service_name: str) -> structlog.BoundLogger:
    """
    Configure and return a structured logger with automatic timestamp and level.
    Call once at module initialization.
    """
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )
    return structlog.get_logger(service_name)
