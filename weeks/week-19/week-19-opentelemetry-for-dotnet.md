[← Week 18](../week-18/week-18-grafana-and-the-golden-signals.md) | [Overview](../../README.md) | [My notes](week-19-notes.md) | [Exercises](week-19-exercises.md) | [Week 20 →](../week-20/week-20-logs-with-loki.md)

# Week 19 - OpenTelemetry for .NET

*Phase 4: Observability (Weeks 17-21)*

- [ ] **Done**

**Goal:** Instrument the Blazor app with OpenTelemetry, send telemetry through a Collector to Tempo (traces) and Prometheus (metrics), and follow one request end to end.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-19-exercises.md](week-19-exercises.md); your results and write-ups go in [week-19-notes.md](week-19-notes.md).

**Reading:**

- The OpenTelemetry documentation: [Concepts](https://opentelemetry.io/docs/concepts/) (signals, context propagation, resources, semantic conventions), the [.NET](https://opentelemetry.io/docs/languages/dotnet/) getting started and instrumentation pages, and the [Collector configuration](https://opentelemetry.io/docs/collector/configuration/) pages.
- Microsoft Learn: the [.NET observability with OpenTelemetry](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/observability-with-otel) article, and the pages on [distributed tracing (`System.Diagnostics.Activity`)](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/distributed-tracing) and [metrics (`System.Diagnostics.Metrics`)](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/metrics).
- The [W3C Trace Context specification](https://www.w3.org/TR/trace-context/) (short; read the `traceparent` header section).
- The [Grafana Tempo documentation](https://grafana.com/docs/tempo/latest/): overview and the Helm deployment guide.
- *[Observability Engineering](https://www.oreilly.com/library/view/observability-engineering/9781492076438/)* (Majors, Fong-Jones, Miranda): the chapters on tracing and on instrumentation.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | The OTel model: signals, SDK vs API, resources, propagation | 1 h | 1 |
| 2 | Instrument the Blazor app (traces and metrics) | 2 h | 2 |
| 3 | Custom spans and metrics, log correlation | 1.5 h | 3 |
| 4 | Collector and Tempo on k3s | 1.5-2 h | 4 |
| 5 (weekend) | Sampling, overhead, one trace end to end | 1.5-2 h | 5 + deliverable |

## Session 1: The OpenTelemetry model (Exercise 1)

- **Signals:** traces, metrics, logs. One vendor-neutral standard for producing them and a wire protocol (OTLP) for sending them.
- **API vs SDK:** the API is what instrumented code calls; the SDK implements it (sampling, batching, exporting). Libraries depend on the API only; the application chooses the SDK. In .NET the tracing API is built into the runtime: `ActivitySource` and `Activity`, and metrics use `Meter` from `System.Diagnostics.Metrics`. The OpenTelemetry .NET SDK listens to them.
- **Resource:** attributes that describe who produces the telemetry: `service.name`, `service.version`, `deployment.environment`, and on Kubernetes the pod, namespace and node. Without `service.name` everything shows up as `unknown_service`.
- **Semantic conventions:** standard attribute and metric names (for example `http.server.request.duration` for ASP.NET Core server request time), so that dashboards work across languages. Names can change between versions; check the version your SDK emits.
- **Context propagation:** the trace id travels between services in the W3C `traceparent` header (version, trace id, parent span id, flags). HttpClient instrumentation adds it on outgoing calls, ASP.NET Core instrumentation reads it on incoming calls.
- **Span anatomy:** a trace is a tree of spans; each has a name, start, duration, attributes, events, status and a parent.
- **OTLP:** over gRPC (port 4317 by convention) or HTTP/protobuf (port 4318).
- **Configuration by environment variables** is standard across SDKs: `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`. This fits the Kubernetes way of setting config on the Deployment.

**Write down:** a `traceparent` header you captured, split into its four parts.

## Session 2: Instrument the Blazor app (Exercise 2)

- **Packages:** the OpenTelemetry .NET SDK ships as NuGet packages: the core SDK, a hosting extension, instrumentation packages (ASP.NET Core, HttpClient, runtime metrics, and for the database Npgsql or EF Core) and the OTLP exporter. Look up the current official package names and versions on NuGet and in the OpenTelemetry .NET documentation, and note that some instrumentation packages are still in pre-release. Pin versions.
- **Registration pattern in `Program.cs`:** `builder.Services.AddOpenTelemetry()`, then `.ConfigureResource(...)`, `.WithTracing(...)` and `.WithMetrics(...)`, adding instrumentations and an OTLP exporter in each. The exact method names depend on the package versions; follow the current documentation.
- **What you get for free:** one server span per request, client spans for outgoing HTTP, database spans, and metrics such as request duration, active requests and runtime (GC, thread pool, memory). ASP.NET Core 8 and later also emit built-in metrics (meter `Microsoft.AspNetCore.Hosting` and others) that the SDK subscribes to by name.
- **Blazor Server specifics:** the browser talks to the server over a SignalR circuit (WebSocket). The first page load is an HTTP request and gets a trace; later UI events travel through the circuit and may not form neat request traces. Be honest about this in your write-up. Browser-side tracing (JavaScript SDK) is possible but out of scope this week.
- **Prometheus names:** when the metric `http.server.request.duration` reaches Prometheus, the name depends on the exporter's naming and unit translation (typically dots become underscores and the unit becomes a suffix). Find the real name in the Prometheus UI before you write a query.
- **Console first:** while developing, add the console exporter to see spans in the terminal, then switch to OTLP.

**Write down:** the packages and versions you added, and the first span you saw.

## Session 3: Custom telemetry and log correlation (Exercise 3)

- **Custom span:**

```csharp
public static class Telemetry
{
    public const string Name = "BlazorApp";
    public static readonly ActivitySource Source = new(Name);
    public static readonly Meter Meter = new(Name);
    public static readonly Counter<long> OrdersPlaced =
        Meter.CreateCounter<long>("app.orders.placed");
}

using var activity = Telemetry.Source.StartActivity("PlaceOrder");
activity?.SetTag("order.items", items.Count);
Telemetry.OrdersPlaced.Add(1);
```

- **Register the sources:** the SDK only listens to what you add: `AddSource("BlazorApp")` for tracing and `AddMeter("BlazorApp")` for metrics. Forgetting this is the number one reason custom telemetry is missing.
- **Attributes:** keep them low-cardinality for metrics (the same rule as Prometheus labels in week 17). A trace may carry high-cardinality values such as an order id; a metric label must not.
- **Errors on spans:** set the status and record the exception, so failed requests are findable in Tempo.
- **Log correlation:** make logs carry the trace id so Loki (week 20) can link to Tempo. With Microsoft.Extensions.Logging you can include trace and span ids in the logging scope through `ActivityTrackingOptions` (SpanId, TraceId, ParentId), and the OpenTelemetry logging provider includes them in OTLP logs automatically. Verify by logging inside a request and checking the output.
- **Pitfall:** do not put personal data or secrets in span attributes or log messages.

**Write down:** one custom span and one custom metric you added, and where they appear.

## Session 4: The Collector and Tempo on k3s (Exercise 4)

- **Why a Collector:** the app sends OTLP to one nearby endpoint; the Collector then batches, enriches and routes. Changing the backend means changing the Collector, not redeploying the app.
- **Parts:** receivers (otlp), processors (`memory_limiter`, `batch`, `resource`, `k8sattributes`, and `tail_sampling` in the contrib distribution), exporters (otlp to Tempo, `prometheus` or remote write for metrics), and `service.pipelines` that wire them together.
- **Deployment mode:** a Deployment with a Service is enough for app telemetry on a one-node cluster. A DaemonSet is for per-node collection (host metrics, logs) and is the usual agent pattern on bigger clusters.
- **Pi warning:** use the contrib image only if you need its components (it is larger), confirm it has an arm64 variant, and always put `memory_limiter` first in each pipeline and set container limits. Measure with `kubectl top`.
- **Metrics to Prometheus:** the simplest path is the Collector's `prometheus` exporter on a port, scraped by a ServiceMonitor (exactly like week 17). Remote write to Prometheus is an alternative that needs the remote write receiver enabled on Prometheus.
- **Tempo:** a single-binary deployment with local storage on the SSD is right for a lab. Set a retention (for example 24-72 h) and limits. Check the chart documentation for current values.
- **Grafana:** add Tempo as a data source and use Explore, Search, then open a trace.

A minimal Collector configuration, to adapt (check component names and settings in the Collector documentation for your version):

```yaml
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 200
  batch: {}
exporters:
  otlp/tempo:
    endpoint: tempo.monitoring.svc:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:8889
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
```

**Write down:** the Collector's memory use under load, and the Service name the app sends to.

## Session 5 (weekend): Sampling, overhead and the end-to-end trace (Exercise 5)

- **Head sampling:** decide at the start of a trace (for example keep 10%). Cheap and simple, but you may drop the interesting traces. Set it with `OTEL_TRACES_SAMPLER=parentbased_traceidratio` and `OTEL_TRACES_SAMPLER_ARG`. Use "parent based" so that all services agree.
- **Tail sampling:** decide after the whole trace is seen (keep all errors and slow traces, sample the rest). Done in the Collector with the tail sampling processor; needs memory and all spans of a trace on the same Collector.
- **For this lab:** sample 100% while learning; at real traffic move to head sampling, and consider tail sampling when you have a gateway Collector.
- **Overhead:** instrumentation adds a few percent CPU and memory in the app plus the Collector and Tempo. On the Pi measure before and after (`kubectl top`, request latency) and write the cost down.
- **Resource attributes:** make sure `service.name`, `service.version` and the Kubernetes pod and namespace attributes (via the `k8sattributes` processor or env vars from the downward API) are present.
- **The end-to-end trace:** one browser request produces a server span, child spans for outgoing calls and a database span; screenshot it from Tempo in Grafana and annotate which span is which.
- **Service graph and span metrics** (overview): Tempo and the Collector can derive RED metrics from traces. Know it exists; it is not required.

## Deliverable

The Blazor app emitting traces and metrics through a Collector to Tempo and Prometheus (all managed by Argo CD), with one trace shown end to end from browser request to database call, saved as a screenshot and description in `observability/tracing.md`.

## What you should be able to explain at the end of the week

- Signals, API vs SDK, resources and semantic conventions, and what OTLP is.
- How a trace id crosses services (`traceparent`).
- What a Collector does and why you put one between app and backend.
- Head vs tail sampling and what each costs.
- What the telemetry costs on a Pi and how you measured it.

---

[← Week 18](../week-18/week-18-grafana-and-the-golden-signals.md) | [Overview](../../README.md) | [My notes](week-19-notes.md) | [Exercises](week-19-exercises.md) | [Week 20 →](../week-20/week-20-logs-with-loki.md)
