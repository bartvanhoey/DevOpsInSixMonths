[← Week 19 - OpenTelemetry for .NET](week-19-opentelemetry-for-dotnet.md) | [My notes](week-19-notes.md)

# Week 19 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-19-opentelemetry-for-dotnet.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Context propagation by hand | 1 |
| 2 | Instrument the Blazor app | 2 |
| 3 | Custom span, custom metric, correlated logs | 3 |
| 4 | Collector and Tempo on k3s | 4 |
| 5 | Sampling, overhead and the end-to-end trace | 5 |

## Exercise 1: Context propagation by hand

**Task:**

1. Send a request to your app with a hand-made `traceparent` header and keep the trace id.

   ```bash
   curl -s -o /dev/null -H "traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01" "$APP_URL/"
   ```

2. Write in your notes the four fields of the header (version, trace id, parent span id, flags) and what each is for.
3. After Exercise 2 is done, repeat this and find that trace id in the backend.

**Done when:**

- Your notes explain each field correctly.
- After Exercise 2 you can find a trace with exactly this id and see that its server span has your made-up parent.

**Hints:**

- The trace id is 32 hex characters, the span id 16.
- Flags `01` means sampled.

**Stretch:** call a second service from the app with HttpClient and show that both spans share the trace id.

## Exercise 2: Instrument the Blazor app

**Task:**

1. Look up the current official NuGet package names for the OpenTelemetry SDK, hosting integration, ASP.NET Core, HttpClient and runtime instrumentation, the OTLP exporter, and your database library (Npgsql or EF Core). Add them with pinned versions.
2. Register tracing and metrics in `Program.cs`, with `service.name` and `service.version` on the resource. Start with the console exporter and look at the spans.

   ```csharp
   builder.Services.AddOpenTelemetry()
       .ConfigureResource(r => r.AddService("blazor-app", serviceVersion: "1.0.0"))
       .WithTracing(t => t
           .AddAspNetCoreInstrumentation()
           .AddHttpClientInstrumentation()
           .AddConsoleExporter())
       .WithMetrics(m => m
           .AddAspNetCoreInstrumentation()
           .AddRuntimeInstrumentation());
   ```

3. Add the database instrumentation and make a page that queries the database.
4. Read the exporter endpoint from `OTEL_EXPORTER_OTLP_ENDPOINT` (not hard-coded), so Kubernetes config decides.

**Done when:**

- A page request prints a server span, and a page that uses the database prints a database span as its child.
- The span's resource shows `service.name` as `blazor-app`.
- The ASP.NET Core request duration metric is visible with the console metric exporter or in the next exercise's Prometheus.

**Hints:**

- The extension method names depend on package versions; follow the current OpenTelemetry .NET documentation.
- No database spans: the database instrumentation or its source is not registered.
- Keep the code in one extension method so that `Program.cs` stays readable.

**Stretch:** exclude `/health` and `/metrics` from tracing so probes do not flood Tempo (look up the filter or exclusion option of the ASP.NET Core instrumentation).

## Exercise 3: Custom span, custom metric, correlated logs

**Task:**

1. Add an `ActivitySource` and a `Meter` (see the week file), and create one custom span with an attribute and one counter around a real operation.
2. Register them with `AddSource` and `AddMeter`.
3. Make one operation fail and record the exception and error status on the span.
4. Turn on trace and span ids in the logging scope and log a line inside a request. Show that the log line carries the same trace id as the span.

**Done when:**

- The custom span appears as a child of the request span, with its attribute.
- The counter shows up in Prometheus (after Exercise 4) with a name you have looked up.
- The failed operation is findable by its error status.
- The log line and the span share one trace id (compare in the console output).

**Hints:**

- If the custom span is missing, `StartActivity` returned null: nothing is listening because `AddSource` is missing or the name differs.
- Do not use an id (order id, user id) as a metric dimension.

**Stretch:** add a histogram with explicit bucket boundaries around your latency target (look up how to set a view or bucket advice in the current SDK).

## Exercise 4: Collector and Tempo on k3s

**Task:**

1. Deploy Tempo (single-binary, local storage on the SSD, retention 24-72 h, resource limits) with a Helm chart through Argo CD. Check the chart documentation for current values.
2. Deploy an OpenTelemetry Collector as a Deployment with the config from the week file, a Service for ports 4317 and 4318, and a ServiceMonitor for its Prometheus exporter port.
3. Point the app at it through the environment of its Deployment.

   ```yaml
   env:
     - name: OTEL_SERVICE_NAME
       value: blazor-app
     - name: OTEL_EXPORTER_OTLP_ENDPOINT
       value: <scheme>://otel-collector.monitoring.svc:4317   # the scheme is http inside the cluster
     - name: OTEL_EXPORTER_OTLP_PROTOCOL
       value: grpc
   ```

4. Add Tempo as a Grafana data source (provisioned from Git, like the dashboards in week 18) and find a trace in Explore.

   ```bash
   kubectl top pods -n monitoring
   kubectl logs -n monitoring deploy/otel-collector | tail
   ```

**Done when:**

- The Collector and Tempo pods are Running, and the numbers from `kubectl top` are in your notes.
- A request to the app produces a trace you can open in Grafana.
- The app's request duration metric (from OTel) is in Prometheus.

**Hints:**

- Collector exporter errors in its logs usually mean a wrong Tempo service name or port, or TLS settings.
- If the Collector is OOM-killed, check `memory_limiter` is first and its limit is below the container limit.
- Check the images have arm64 variants before debugging anything else.
- gRPC and HTTP use different ports and protocols; the app's setting must match.

**Stretch:** make the app tolerate a missing Collector (it should start and serve requests even if the endpoint is down).

## Exercise 5: Sampling, overhead and the end-to-end trace

**Task:**

1. Measure the cost: note app, Collector and Tempo memory and CPU with `kubectl top` while you run the same load (a `curl` loop) with telemetry on and with the exporter disabled.
2. Set head sampling with `OTEL_TRACES_SAMPLER=parentbased_traceidratio` and `OTEL_TRACES_SAMPLER_ARG=0.5`, send 100 requests and count the traces in Tempo.
3. Capture one trace from the browser request through the custom span to the database span. Screenshot it and write `observability/tracing.md` explaining each span.
4. Add `service.version` and the Kubernetes pod and namespace attributes, and show them in the trace.

**Done when:**

- Your notes have a before and after table of CPU and memory.
- About half of the 100 requests produced traces.
- `observability/tracing.md` shows the end-to-end trace with an explanation for every span.

**Hints:**

- Kubernetes attributes can come from `OTEL_RESOURCE_ATTRIBUTES` filled with the downward API, or from the Collector's `k8sattributes` processor (needs RBAC).
- Remember Blazor Server: describe honestly what starts the trace.

**Stretch:** configure tail sampling in the Collector that keeps all traces with errors and 10% of the rest, and show an error trace survives.
