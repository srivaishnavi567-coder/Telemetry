import logging
from typing import Dict, Any
from ..config import TelemetryConfig

logger = logging.getLogger(__name__)


def setup_otel(config: TelemetryConfig) -> Dict[str, Any]:
    """
    Setup OpenTelemetry Traces + Metrics.
    (Logs are handled separately in LogsManager)
    """
    providers = {
        "tracer_provider": None,
        "meter_provider": None,
        "logger_provider": None   # We do NOT configure logs here
    }

    try:
        from opentelemetry.sdk.resources import Resource
        from opentelemetry import trace, metrics

        # Build resource
        resource_attrs = config.resource_attributes or {}
        resource_attrs["service.name"] = config.service_name
        resource = Resource(attributes=resource_attrs)

        # ------------------------------------------------------------------
        # TRACES
        # ------------------------------------------------------------------
        try:
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import (
                BatchSpanProcessor,
                ConsoleSpanExporter,
            )

            tracer_provider = TracerProvider(resource=resource)

            # Exporter selection
            if config.collector_endpoint:
                try:
                    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                        OTLPSpanExporter,
                    )

                    span_exporter = OTLPSpanExporter(
                        endpoint=config.collector_endpoint,
                        insecure=config.insecure,
                        headers=config.headers or {},
                    )
                except Exception as e:
                    logger.warning(
                        "OTLPSpanExporter failed, falling back to console: %s", e
                    )
                    span_exporter = ConsoleSpanExporter()
            else:
                span_exporter = ConsoleSpanExporter()

            tracer_provider.add_span_processor(
                BatchSpanProcessor(span_exporter)
            )

            trace.set_tracer_provider(tracer_provider)
            providers["tracer_provider"] = tracer_provider

        except Exception as e:
            logger.debug("Tracer setup failed: %s", e)

        # ------------------------------------------------------------------
        # METRICS
        # ------------------------------------------------------------------
        try:
            from opentelemetry.sdk.metrics import MeterProvider
            from opentelemetry.sdk.metrics.export import (
                ConsoleMetricExporter,
                PeriodicExportingMetricReader,
            )

            metric_reader = PeriodicExportingMetricReader(
                ConsoleMetricExporter()
            )

            meter_provider = MeterProvider(
                resource=resource,
                metric_readers=[metric_reader],
            )

            metrics.set_meter_provider(meter_provider)
            providers["meter_provider"] = meter_provider

        except Exception as e:
            logger.debug("Metrics setup failed: %s", e)

        # ------------------------------------------------------------------
        # LOGS
        # ------------------------------------------------------------------
        # LogsManager handles logging — OTEL logs API is unstable in v1.19.
        providers["logger_provider"] = None

    except Exception as e:
        logger.exception("Failed setting up OTEL: %s", e)

    return providers
