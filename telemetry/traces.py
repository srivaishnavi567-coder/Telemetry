from typing import Dict,Any
from contextlib import contextmanager
try:
    from opentelemetry import trace
    from opentelemetry.trace import SpanKind, Status, StatusCode
except Exception:
    trace = None
    SpanKind = None
    Status = None
    StatusCode = None

class TracesManager:
    def __init__(self, tracer_provider=None):
        self.tracer = None
        try:
            if trace:
                self.tracer = trace.get_tracer(__name__, tracer_provider=tracer_provider)
        except Exception:
            self.tracer = None

    @contextmanager
    def start_span(self, name:str, attributes: Dict[str,Any]=None, kind=None):
        if self.tracer:
            with self.tracer.start_as_current_span(name, attributes=attributes, kind=kind) as span:
                yield span
        else:
            class DummySpan:
                def set_attribute(self,k,v): pass
                def add_event(self,*a,**k): pass
                def set_status(self,*a,**k): pass
                def record_exception(self,*a,**k): pass
                def end(self): pass
            yield DummySpan()

    def start_span_as_current(self, name:str, attributes: Dict[str,Any]=None, kind=None):
        if self.tracer:
            return self.tracer.start_as_current_span(name, attributes=attributes, kind=kind)
        class DummyCM:
            def __enter__(self): return None
            def __exit__(self,*a): return False
        return DummyCM()

    def create_span(self, name:str, attributes: Dict[str,Any]=None, kind=None):
        if self.tracer:
            return self.tracer.start_span(name, attributes=attributes, kind=kind)
        return None

    def get_current_span(self):
        try:
            if trace:
                return trace.get_current_span()
        except Exception:
            return None
        return None
