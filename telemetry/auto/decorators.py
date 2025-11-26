import functools
import time
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Helper: Resolve telemetry instance for class methods OR standalone functions
# ----------------------------------------------------------------------
def _resolve_telemetry(self_or_fn, fn=None):
    """
    Priority:
    1. instance._telemetry  (bound class)
    2. fn._telemetry        (decorator-attached)
    3. wrapper._telemetry   (wrapped function)
    """
    if hasattr(self_or_fn, "_telemetry"):
        return getattr(self_or_fn, "_telemetry")

    if fn and hasattr(fn, "_telemetry"):
        return getattr(fn, "_telemetry")

    if fn and hasattr(fn, "__wrapped__") and hasattr(fn.__wrapped__, "_telemetry"):
        return getattr(fn.__wrapped__, "_telemetry")

    return None


# ----------------------------------------------------------------------
# TRACE DECORATOR
# ----------------------------------------------------------------------
def trace(name: str = None):
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            tele = _resolve_telemetry(args[0] if args else None, fn)
            span_name = name or fn.__name__

            if tele:
                tracer = tele.traces.tracer
                try:
                    with tracer.start_as_current_span(span_name):
                        return fn(*args, **kwargs)
                except Exception:
                    return fn(*args, **kwargs)
            else:
                # fallback global tracer
                try:
                    from opentelemetry import trace as ot_trace
                    tracer = ot_trace.get_tracer(__name__)
                    with tracer.start_as_current_span(span_name):
                        return fn(*args, **kwargs)
                except Exception:
                    return fn(*args, **kwargs)

        # Bind telemetry to wrapper as well
        wrapper._telemetry = getattr(fn, "_telemetry", None)

        return wrapper

    # Bind telemetry to decorator-level
    dec._telemetry = None
    return dec


# ----------------------------------------------------------------------
# CAPTURE EXCEPTIONS DECORATOR
# ----------------------------------------------------------------------
def capture_exceptions():
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                tele = _resolve_telemetry(args[0] if args else None, fn)
                if tele:
                    span = tele.traces.get_current_span()
                    if span:
                        try:
                            span.record_exception(e)
                        except Exception:
                            pass
                raise

        wrapper._telemetry = getattr(fn, "_telemetry", None)
        return wrapper

    dec._telemetry = None
    return dec


# ----------------------------------------------------------------------
# METRIC COUNTER DECORATOR
# ----------------------------------------------------------------------
def metric_counter(name: str, attributes: Dict[str, Any] = None):
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            tele = _resolve_telemetry(args[0] if args else None, fn)
            if tele:
                tele.metrics.increment_counter(name, 1, attributes)
            return fn(*args, **kwargs)

        wrapper._telemetry = getattr(fn, "_telemetry", None)
        return wrapper

    dec._telemetry = None
    return dec


# ----------------------------------------------------------------------
# METRIC HISTOGRAM
# ----------------------------------------------------------------------
def metric_histogram(name: str, attributes: Dict[str, Any] = None):
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            start = time.time()
            result = fn(*args, **kwargs)
            duration = time.time() - start

            tele = _resolve_telemetry(args[0] if args else None, fn)
            if tele:
                tele.metrics.record_histogram(name, duration, attributes)

            return result

        wrapper._telemetry = getattr(fn, "_telemetry", None)
        return wrapper

    dec._telemetry = None
    return dec


# ----------------------------------------------------------------------
# METRIC OBSERVABLE (callback)
# ----------------------------------------------------------------------
def metric_observable(name: str):
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            tele = _resolve_telemetry(args[0] if args else None, fn)
            if tele:
                tele.metrics.register_observable(name, fn)
            return fn(*args, **kwargs)

        wrapper._telemetry = getattr(fn, "_telemetry", None)
        return wrapper

    dec._telemetry = None
    return dec


# ----------------------------------------------------------------------
# LOGGING DECORATORS
# ----------------------------------------------------------------------
def _log(level: str, message: str, attributes: Dict[str, Any]):
    def dec(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            tele = _resolve_telemetry(args[0] if args else None, fn)
            if tele:
                try:
                    getattr(tele.logs, level)(message, attributes)
                except Exception as e:
                    logger.debug("Log decorator failure: %s", e)

            return fn(*args, **kwargs)

        wrapper._telemetry = getattr(fn, "_telemetry", None)
        return wrapper

    dec._telemetry = None
    return dec


def log_info(message: str, attributes: Dict[str, Any] = None):
    return _log("info", message, attributes or {})

def log_debug(message: str, attributes: Dict[str, Any] = None):
    return _log("debug", message, attributes or {})

def log_warning(message: str, attributes: Dict[str, Any] = None):
    return _log("warning", message, attributes or {})

def log_error(message: str, attributes: Dict[str, Any] = None):
    return _log("error", message, attributes or {})

def log_critical(message: str, attributes: Dict[str, Any] = None):
    return _log("critical", message, attributes or {})

def log_with_attributes(attributes: Dict[str, Any]):
    return log_info("function_called", attributes)


# ----------------------------------------------------------------------
# DECORATOR REGISTRY (FINAL FIXED)
# ----------------------------------------------------------------------
def create_decorators(telemetry_instance):
    """
    Registers all decorators and binds telemetry instance at:
    - decorator factory level
    - decorator level
    So they work for standalone functions and class methods.
    """
    decs = {
        "trace": trace,
        "capture_exceptions": capture_exceptions,
        "metric_counter": metric_counter,
        "metric_histogram": metric_histogram,
        "metric_observable": metric_observable,
        "measure": metric_histogram,
        "log_info": log_info,
        "log_debug": log_debug,
        "log_warning": log_warning,
        "log_error": log_error,
        "log_critical": log_critical,
        "log_with_attributes": log_with_attributes,
    }

    for name, dec in decs.items():
        dec._telemetry = telemetry_instance  # bind global telemetry to each decorator

    return decs
