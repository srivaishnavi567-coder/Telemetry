from setuptools import setup, find_packages

setup(
    name="sify-telemetry-sdk",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "opentelemetry-api>=1.20.0",
        "opentelemetry-sdk>=1.20.0",
    ],
    extras_require={
        "exporters": [
            "opentelemetry-exporter-otlp-proto-grpc>=1.20.0",
            "opentelemetry-exporter-otlp-proto-http>=1.20.0"
        ],
        "auto": [
            "opentelemetry-instrumentation>=0.41b0",
            "opentelemetry-instrumentation-requests>=0.41b0",
            "opentelemetry-instrumentation-urllib3>=0.41b0",
            "opentelemetry-instrumentation-httpx>=0.41b0",
            "opentelemetry-instrumentation-aiohttp-client>=0.41b0",
            "opentelemetry-instrumentation-flask>=0.41b0",
            "opentelemetry-instrumentation-fastapi>=0.41b0",
            "opentelemetry-instrumentation-django>=0.41b0",
            "opentelemetry-instrumentation-sqlalchemy>=0.41b0",
            "opentelemetry-instrumentation-logging>=0.41b0",
            "opentelemetry-instrumentation-redis>=0.41b0",
        ]
    }
)
