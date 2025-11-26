from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
import os

@dataclass
class TelemetryConfig:
    service_name: str = "sify-service"
    collector_endpoint: Optional[str] = None
    protocol: str = "grpc"

    enable_traces: bool = True
    enable_metrics: bool = True
    enable_logs: bool = True

    auto_instrument: bool = False
    instrument_libraries: List[str] = field(default_factory=lambda: ["requests","urllib3","httpx"])
    framework_app: Any = None  # set by user for flask/fastapi
    instrument_frameworks: bool = True

    instrument_sify_sdk: bool = False

    sampling_rate: float = 1.0
    export_interval_ms: int = 5000
    max_queue_size: int = 2048
    max_export_batch_size: int = 512

    headers: Dict[str,str] = field(default_factory=dict)
    resource_attributes: Dict[str,str] = field(default_factory=dict)
    insecure: bool = True

    capture_headers: bool = False
    capture_query_params: bool = True
    capture_request_body: bool = False
    capture_response_body: bool = False
    capture_sql_queries: bool = True
    mask_sensitive_data: bool = True
    sensitive_fields: List[str] = field(default_factory=lambda: ["password","api_key","token"])
    exclude_urls: List[str] = field(default_factory=lambda: ["/health","/metrics"])
    max_span_attributes: int = 100

    def to_dict(self) -> Dict[str,Any]:
        return asdict(self)

    @staticmethod
    def from_env() -> "TelemetryConfig":
        def get_bool(name, default=False):
            v = os.environ.get(name)
            if v is None:
                return default
            return v.lower() in ("1","true","yes","on")
        cfg = TelemetryConfig(
            service_name=os.environ.get("OTEL_SERVICE_NAME", "sify-service"),
            collector_endpoint=os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"),
            protocol=os.environ.get("OTEL_EXPORTER_OTLP_PROTOCOL","grpc"),
            enable_traces=get_bool("SIFY_ENABLE_TRACES", True),
            enable_metrics=get_bool("SIFY_ENABLE_METRICS", True),
            enable_logs=get_bool("SIFY_ENABLE_LOGS", True),
            auto_instrument=get_bool("SIFY_AUTO_INSTRUMENT", False),
            instrument_libraries=(os.environ.get("SIFY_INSTRUMENT_LIBRARIES") or "").split(",") if os.environ.get("SIFY_INSTRUMENT_LIBRARIES") else ["requests","urllib3","httpx"],
            instrument_frameworks=get_bool("SIFY_INSTRUMENT_FRAMEWORKS", False),
            instrument_sify_sdk=get_bool("SIFY_INSTRUMENT_SDK", False),
            sampling_rate=float(os.environ.get("SIFY_SAMPLING_RATE", "1.0")),
            export_interval_ms=int(os.environ.get("SIFY_EXPORT_INTERVAL_MS", "5000")),
        )
        return cfg
