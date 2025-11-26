import functools, logging
logger = logging.getLogger(__name__)

def instrument_function(func, name=None):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            from opentelemetry import trace
            tracer = trace.get_tracer(__name__)
            span_name = name or func.__name__
            with tracer.start_as_current_span(span_name):
                return func(*args, **kwargs)
        except Exception:
            return func(*args, **kwargs)
    return wrapper

class FunctionInstrumentor:
    def instrument(self, func, name=None):
        return instrument_function(func, name)
