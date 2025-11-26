# import importlib, logging
# from typing import List
# logger = logging.getLogger(__name__)

# class LibraryInstrumentor:
#     def __init__(self):
#         self.instrumented = set()

#     def instrument(self, libraries: List[str] = None):
#         for lib in libraries or []:
#             if lib in self.instrumented:
#                 continue
#             try:
#                 pkg = f"opentelemetry.instrumentation.{lib}"
#                 module = importlib.import_module(pkg)
#                 if hasattr(module, "instrument"):
#                     module.instrument()
#                     logger.info("Instrumented %s via %s.instrument()", lib, pkg)
#                     self.instrumented.add(lib)
#                 else:
#                     logger.debug("Module %s imported but no instrument function", pkg)
#             except ModuleNotFoundError:
#                 logger.debug("Instrumentation package for %s not installed", lib)
#             except Exception as e:
#                 logger.warning("Failed to instrument %s: %s", lib, e)
#     def uninstrument(self, lib):
#         try:
#             pkg = f"opentelemetry.instrumentation.{lib}"
#             module = importlib.import_module(pkg)
#             if hasattr(module, "uninstrument"):
#                 module.uninstrument()
#                 self.instrumented.discard(lib)
#                 return True
#         except Exception:
#             pass
#         return False
# telemetry/auto/library_instrumentor.py
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class LibraryInstrumentor:
    """
    Central helper to instrument/uninstrument common libraries (requests, logging, etc).
    - instrument(libs): attempts to instrument each named library
    - uninstrument(lib): attempts to undo instrumentation when supported
    """

    # map logical name -> (module_path, class_name, supports_kwargs)
    _INSTRUMENTOR_MAP = {
        "requests": ("opentelemetry.instrumentation.requests", "RequestsInstrumentor", False),
        "logging": ("opentelemetry.instrumentation.logging", "LoggingInstrumentor", True),
        # add more mappings here as needed
        # "flask": ("opentelemetry.instrumentation.flask", "FlaskInstrumentor", False),
        # "sqlalchemy": ("opentelemetry.instrumentation.sqlalchemy", "SQLAlchemyInstrumentor", False),
    }

    def __init__(self):
        # track instrumentation state: lib -> bool/str ("instrumented"/"failed"/"missing")
        self._status: Dict[str, str] = {}

    def instrument(self, libs: List[str]) -> Dict[str, bool]:
        """
        Attempt to instrument every library in libs. Returns dict lib->success(bool).
        """
        results: Dict[str, bool] = {}
        for lib in libs:
            lib = lib.lower()
            if lib in self._status and self._status[lib] == "instrumented":
                results[lib] = True
                logger.debug("Library %s already instrumented (skipping).", lib)
                continue

            info = self._INSTRUMENTOR_MAP.get(lib)
            if not info:
                logger.debug("No instrumentor mapping for %s; skipping.", lib)
                self._status[lib] = "missing"
                results[lib] = False
                continue

            module_path, class_name, supports_kwargs = info
            try:
                mod = __import__(module_path, fromlist=[class_name])
                InstrumentorClass = getattr(mod, class_name)
            except Exception as e:
                logger.debug("Import failed for instrumentor %s: %s", module_path, e)
                self._status[lib] = "missing"
                results[lib] = False
                continue

            try:
                inst = InstrumentorClass()
                # call instrument flexibly; some accept kwargs (e.g. LoggingInstrumentor)
                if supports_kwargs:
                    try:
                        inst.instrument(set_logging_format=False)
                    except TypeError:
                        inst.instrument()
                else:
                    inst.instrument()
                logger.info("Instrumented library: %s", lib)
                self._status[lib] = "instrumented"
                results[lib] = True
            except Exception as e:
                logger.debug("Failed to instrument %s: %s", lib, e, exc_info=True)
                self._status[lib] = "failed"
                results[lib] = False
        return results

    def uninstrument(self, lib: str) -> bool:
        """
        Attempt to uninstrument a library. Returns True if uninstrument succeeded (or not needed).
        """
        lib = lib.lower()
        info = self._INSTRUMENTOR_MAP.get(lib)
        if not info:
            return False
        module_path, class_name, _ = info
        try:
            mod = __import__(module_path, fromlist=[class_name])
            InstrumentorClass = getattr(mod, class_name)
        except Exception:
            # nothing to uninstrument
            self._status[lib] = "missing"
            return False

        try:
            inst = InstrumentorClass()
            # many instrumentors provide uninstrument()
            if hasattr(inst, "uninstrument"):
                inst.uninstrument()
            elif hasattr(inst, "uninstrument_app"):
                inst.uninstrument_app()
            # mark as removed
            self._status[lib] = "uninstrumented"
            logger.info("Uninstrumented library: %s", lib)
            return True
        except Exception as e:
            logger.debug("Failed to uninstrument %s: %s", lib, e, exc_info=True)
            self._status[lib] = "failed_uninstrument"
            return False

    def status(self) -> Dict[str, str]:
        """Return a copy of instrumentation status."""
        return dict(self._status)
