
import json
import time
import uuid
import urllib.request
import urllib.error
import random


# OpenTelemetry Collector OTLP HTTP endpoint
COLLECTOR_URL = "http://localhost:4318/v1/traces"


def create_id():
    """Generate a valid 32-character trace ID or 16-character span ID."""
    return uuid.uuid4().hex


def create_span(operation, trace_id, parent_span_id=None):
    """Create one simulated application span."""

    span_id = create_id()[:16]

    start_time = time.time_ns()
    duration = random.randint(50, 300) * 1_000_000
    end_time = start_time + duration

    span = {
        "traceId": trace_id,
        "spanId": span_id,
        "name": operation,
        "kind": 1,  # INTERNAL span
        "startTimeUnixNano": str(start_time),
        "endTimeUnixNano": str(end_time),
        "attributes": [
            {
                "key": "service.name",
                "value": {"stringValue": "python-order-service"}
            },
            {
                "key": "environment",
                "value": {"stringValue": "k3d-lab"}
            },
            {
                "key": "operation.type",
                "value": {"stringValue": operation}
            },
            {
                "key": "http.status_code",
                "value": {"intValue": 200}
            }
        ]
    }

    if parent_span_id:
        span["parentSpanId"] = parent_span_id

    return span, span_id


def send_trace():
    """Create a trace containing multiple related spans and send it."""

    trace_id = create_id()

    # First span: Main application operation
    main_span, main_span_id = create_span(
        "process-order",
        trace_id
    )

    # Second span: Child operation
    payment_span, payment_span_id = create_span(
        "validate-payment",
        trace_id,
        main_span_id
    )

    # Third span: Another child operation
    inventory_span, inventory_span_id = create_span(
        "check-inventory",
        trace_id,
        main_span_id
    )

    trace_payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {
                                "stringValue": "python-order-service"
                            }
                        },
                        {
                            "key": "deployment.environment",
                            "value": {
                                "stringValue": "k3d-lab"
                            }
                        }
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {
                            "name": "custom-python-tracer",
                            "version": "1.0.0"
                        },
                        "spans": [
                            main_span,
                            payment_span,
                            inventory_span
                        ]
                    }
                ]
            }
        ]
    }

    request_data = json.dumps(trace_payload).encode("utf-8")

    request = urllib.request.Request(
        COLLECTOR_URL,
        data=request_data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            print("\nTrace successfully sent!")
            print("HTTP status:", response.status)
            print("Trace ID:", trace_id)
            print("Spans sent: 3")
            print("Operations:")
            print(" - process-order")
            print(" - validate-payment")
            print(" - check-inventory")

    except urllib.error.HTTPError as error:
        print("Collector returned an HTTP error:", error.code)
        print(error.read().decode("utf-8", errors="replace"))

    except urllib.error.URLError as error:
        print("Could not connect to Collector:", error.reason)

    except TimeoutError:
        print("Request timed out.")


if __name__ == "__main__":
    print("Starting Python trace generator...")

    for count in range(5):
        print(f"\nSending trace {count + 1}/5")
        send_trace()
        time.sleep(2)

    print("\nTrace generation completed.")
