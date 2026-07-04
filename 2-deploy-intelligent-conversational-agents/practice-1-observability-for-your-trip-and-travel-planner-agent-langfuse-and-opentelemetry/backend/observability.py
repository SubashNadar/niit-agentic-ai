"""
Observability setup using Langfuse @observe decorator and OpenTelemetry.
"""
from langfuse import observe, get_client
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

# Task 1: Setup OpenTelemetry Tracer Provider and add ConsoleSpanExporter
_tracer_provider = TracerProvider()
_tracer_provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(_tracer_provider)


def flush_langfuse() -> None:
    """Flush pending Langfuse traces (call on shutdown or after streaming)."""
    get_client().flush()


def shutdown_tracer() -> None:
    """Flush and shut down the OpenTelemetry tracer provider."""
    _tracer_provider.force_flush()
    _tracer_provider.shutdown()
