import logging
import os
import sys
import traceback
import functools
import inspect
from logging.handlers import RotatingFileHandler
from pathlib import Path


def _project_root() -> Path:
    return Path(__file__).parent.parent


def get_system_logger():
    logger = logging.getLogger("jervis_system")
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)

        project_root = _project_root()
        log_dir = project_root / "log"
        os.makedirs(log_dir, exist_ok=True)

        log_file = log_dir / "jervis_activity.log"

        handler = RotatingFileHandler(
            log_file,
            maxBytes=50 * 1024 * 1024,
            backupCount=5,
            encoding='utf-8',
        )

        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def trace_call(func):
    """Decorator to log function calls with traceback."""
    @functools.wraps(func)
    def sync_wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        stack = traceback.extract_stack()[:-1]  # Exclude the wrapper itself
        stack_str = "".join(traceback.format_list(stack))
        logger.debug("CALL: %s.%s\nTraceback:\n%s", func.__module__, func.__qualname__, stack_str)
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.exception("EXCEPTION in %s.%s: %s", func.__module__, func.__qualname__, e)
            raise

    @functools.wraps(func)
    async def async_wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        stack = traceback.extract_stack()[:-1]
        stack_str = "".join(traceback.format_list(stack))
        logger.debug("CALL: %s.%s\nTraceback:\n%s", func.__module__, func.__qualname__, stack_str)
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.exception("EXCEPTION in %s.%s: %s", func.__module__, func.__qualname__, e)
            raise

    if inspect.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper


def trace_class(cls):
    """Class decorator to apply trace_call to all public methods."""
    for attr_name, attr_value in cls.__dict__.items():
        if attr_name.startswith('_'):
            continue
        if isinstance(attr_value, staticmethod):
            wrapped = trace_call(attr_value.__func__)
            setattr(cls, attr_name, staticmethod(wrapped))
        elif isinstance(attr_value, classmethod):
            wrapped = trace_call(attr_value.__func__)
            setattr(cls, attr_name, classmethod(wrapped))
        elif callable(attr_value):
            setattr(cls, attr_name, trace_call(attr_value))
    return cls


class ConsoleNoiseFilter(logging.Filter):
    """Filters out background loop logs from the console so they don't corrupt CLI input."""
    def filter(self, record: logging.LogRecord) -> bool:
        # We only filter out INFO and lower level telemetry messages
        if record.levelno < logging.WARNING:
            noisy_loggers = {
                "jarvis_ai.life_context",
                "jarvis_ai.wellness",
                "jarvis_ai.relationship",
                "jarvis_ai.guardian",
                "jarvis_ai.autonomy.ambient",
                "jarvis_ai.background_tasks",
                "jarvis_ai.autonomy.manager",
            }
            if record.name in noisy_loggers or any(record.name.startswith(n + ".") for n in noisy_loggers):
                return False
            # Fallback string patterns
            msg = record.getMessage()
            if "LifeContext:" in msg or "Wellness:" in msg or "Relationship:" in msg:
                return False
        return True


def setup_logging(level: int = logging.DEBUG) -> None:
    """
    Configure the root logger once so every module's ``logging.getLogger(__name__)``
    call automatically writes to both the console and the rotating file with
    full traceback support.
    """
    root = logging.getLogger()
    if root.handlers:
        return  # already configured

    root.setLevel(level)

    project_root = _project_root()
    log_dir = project_root / "log"
    os.makedirs(log_dir, exist_ok=True)
    log_file = log_dir / "jervis_activity.log"

    # --- File handler (DEBUG + above, with traceback detail) ---
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=50 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8',
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    ))
    root.addHandler(file_handler)

    # --- Console handler (INFO + above, cleaner) ---
    console = logging.StreamHandler()
    console_level_name = os.getenv("JARVIS_CONSOLE_LOG_LEVEL", "INFO").upper()
    console_level = getattr(logging, console_level_name, logging.INFO)
    console.setLevel(console_level)
    console.addFilter(ConsoleNoiseFilter())
    console.setFormatter(logging.Formatter(
        '%(levelname)s: %(message)s'
    ))
    root.addHandler(console)

    logging.info("Traceback logging initialised -> %s", log_file)


def format_traceback(limit: int | None = None) -> str:
    """Return the current exception traceback as a formatted string."""
    return traceback.format_exc(limit=limit) if traceback else ""

