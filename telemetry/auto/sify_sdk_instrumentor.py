# telemetry/auto/sify_sdk_instrumentor.py
import logging
import inspect
import functools
import time
from typing import Optional, Any

logger = logging.getLogger(__name__)

class SifySDKInstrumentor:
    """
    Instruments a class by wrapping its public methods (no leading underscore).
    - Tracing: starts a span named "<Class>.<method>"
    - Metrics: increments a counter "<Class>.<method>.calls" and records duration histogram "<Class>.<method>.duration_ms"
    - Logging: emits an info log with trace_id/span_id if available

    If a `telemetry` object (TelemetryCollector instance) is provided, it will use tele.metrics and tele.logs.
    """

    def __init__(self, telemetry: Optional[Any] = None, tracer_name: str = __name__):
        self._wrapped = {}
        self.telemetry = telemetry
        self.tracer_name = tracer_name

    def _get_tracer(self):
        try:
            if self.telemetry and getattr(self.telemetry, "traces", None):
                try:
                    return self.telemetry.traces.get_tracer(self.tracer_name)
                except Exception:
                    pass
            from opentelemetry import trace
            return trace.get_tracer(self.tracer_name)
        except Exception:
            return None

    def _increment_counter(self, name: str, value: float = 1.0, attributes: dict = None):
        attrs = attributes or {}
        try:
            if self.telemetry and getattr(self.telemetry, "metrics", None):
                self.telemetry.metrics.increment_counter(name, value, attrs)
                return
        except Exception:
            logger.debug("telemetry.metrics.increment_counter failed", exc_info=True)
        try:
            from opentelemetry import metrics
            meter = metrics.get_meter("sify.sdk.instrumentation")
            try:
                c = getattr(meter, "create_counter")(name)
                c.add(value, attrs)
            except Exception:
                inst = meter.create_counter(name)
                if hasattr(inst, "add"):
                    inst.add(value, attrs)
                else:
                    inst(value, attrs)
        except Exception:
            pass

    def _record_histogram(self, name: str, value: float, attributes: dict = None):
        attrs = attributes or {}
        try:
            if self.telemetry and getattr(self.telemetry, "metrics", None):
                self.telemetry.metrics.record_histogram(name, value, attrs)
                return
        except Exception:
            logger.debug("telemetry.metrics.record_histogram failed", exc_info=True)
        try:
            from opentelemetry import metrics
            meter = metrics.get_meter("sify.sdk.instrumentation")
            try:
                h = getattr(meter, "create_histogram")(name)
                if hasattr(h, "record"):
                    h.record(value, attrs)
                else:
                    h(value, attrs)
            except Exception:
                inst = meter.create_histogram(name)
                if hasattr(inst, "record"):
                    inst.record(value, attrs)
                else:
                    inst(value, attrs)
        except Exception:
            pass

    def _emit_log(self, level: str, message: str, attributes: dict = None):
        attrs = attributes or {}
        try:
            if self.telemetry and getattr(self.telemetry, "logs", None):
                if level.lower() == "info":
                    self.telemetry.logs.info(message, attrs)
                elif level.lower() == "error":
                    self.telemetry.logs.error(message, attrs)
                elif level.lower() == "warning":
                    self.telemetry.logs.warning(message, attrs)
                elif level.lower() == "debug":
                    self.telemetry.logs.debug(message, attrs)
                else:
                    self.telemetry.logs.info(message, attrs)
                return
        except Exception:
            logger.debug("telemetry.logs.* failed", exc_info=True)
        try:
            from opentelemetry.trace import get_current_span
            span = get_current_span()
            ctx = {}
            try:
                sc = span.get_span_context()
                if sc and sc.trace_id != 0:
                    ctx["trace_id"] = f"{sc.trace_id:032x}"
                    ctx["span_id"] = f"{sc.span_id:016x}"
            except Exception:
                pass
            merged = {**(attributes or {}), **ctx}
            py = logging.getLogger("sify.sdk")
            log_method = getattr(py, level.lower(), py.info)
            log_method(f"{message} | attrs={merged}")
        except Exception:
            logging.getLogger("sify.sdk").info(f"{message} | attrs={attributes or {}}")

    def instrument_class(self, cls: type, prefix: Optional[str] = None) -> bool:
        for name, member in inspect.getmembers(cls, predicate=inspect.isfunction):
            if name.startswith("_"):
                continue
            original = getattr(cls, name)
            base_name = f"{cls.__name__}.{name}"
            counter_name = f"{base_name}.calls"
            hist_name = f"{base_name}.duration_ms"

            def make_wrapper(orig, mname, c_name, h_name):
                if inspect.iscoroutinefunction(orig):
                    async def async_wrapper(*args, **kwargs):
                        tracer = self._get_tracer()
                        start = time.perf_counter()
                        success = False
                        try:
                            if tracer:
                                with tracer.start_as_current_span(f"{cls.__name__}.{mname}") as span:
                                    span.set_attribute("sify.class", cls.__name__)
                                    span.set_attribute("sify.method", mname)
                                    result = await orig(*args, **kwargs)
                            else:
                                result = await orig(*args, **kwargs)
                            success = True
                            return result
                        except Exception as exc:
                            try:
                                if tracer and 'span' in locals() and span is not None:
                                    span.record_exception(exc)
                            except Exception:
                                pass
                            raise
                        finally:
                            elapsed_ms = (time.perf_counter() - start) * 1000.0
                            try:
                                attrs = {"class": cls.__name__, "method": mname, "success": success}
                                self._increment_counter(c_name, 1, attrs)
                                self._record_histogram(h_name, elapsed_ms, attrs)
                                self._emit_log("info", f"{c_name} called", attrs)
                            except Exception:
                                pass
                    return functools.wraps(orig)(async_wrapper)
                else:
                    def wrapper(*args, **kwargs):
                        tracer = self._get_tracer()
                        start = time.perf_counter()
                        success = False
                        try:
                            if tracer:
                                with tracer.start_as_current_span(f"{cls.__name__}.{mname}") as span:
                                    span.set_attribute("sify.class", cls.__name__)
                                    span.set_attribute("sify.method", mname)
                                    result = orig(*args, **kwargs)
                            else:
                                result = orig(*args, **kwargs)
                            success = True
                            return result
                        except Exception as exc:
                            try:
                                if tracer and 'span' in locals() and span is not None:
                                    span.record_exception(exc)
                            except Exception:
                                pass
                            raise
                        finally:
                            elapsed_ms = (time.perf_counter() - start) * 1000.0
                            try:
                                attrs = {"class": cls.__name__, "method": mname, "success": success}
                                self._increment_counter(c_name, 1, attrs)
                                self._record_histogram(h_name, elapsed_ms, attrs)
                                self._emit_log("info", f"{c_name} called", attrs)
                            except Exception:
                                logger.debug("Instrumentation post-actions failed", exc_info=True)
                    return functools.wraps(orig)(wrapper)

            setattr(cls, name, make_wrapper(original, name, counter_name, hist_name))

        logger.info("Instrumented class %s", cls)
        return True





# import logging, inspect, functools
# logger = logging.getLogger(__name__)

# class SifySDKInstrumentor:
#     def __init__(self):
#         self._wrapped = {}

#     def instrument_class(self, cls, prefix: str = None):
#         for name, member in inspect.getmembers(cls, predicate=inspect.isfunction):
#             if name.startswith("_"): continue
#             original = getattr(cls, name)
#             def make_wrapper(orig, mname):
#                 def wrapper(*args, **kwargs):
#                     try:
#                         from opentelemetry import trace
#                         tracer = trace.get_tracer(__name__)
#                         with tracer.start_as_current_span(f"{cls.__name__}.{mname}"):
#                             return orig(*args, **kwargs)
#                     except Exception:
#                         return orig(*args, **kwargs)
#                 return functools.wraps(orig)(wrapper)
#             setattr(cls, name, make_wrapper(original, name))
#         logger.info("Instrumented class %s", cls)
#         return True
