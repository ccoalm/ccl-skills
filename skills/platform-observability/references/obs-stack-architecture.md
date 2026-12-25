# Observability Stack Architecture

Reference topology and component-level rules. Stack-agnostic; specific vendors named only as recurring examples.

## Topology

```
          ┌──────────────────────────────────────────────────────────────┐
          │                      Service Pod                              │
          │  ┌─────────────┐  ┌─────────────────┐  ┌──────────────────┐ │
          │  │ App + OTel  │  │ Mesh sidecar    │  │ Log writer       │ │
          │  │ SDK         │  │ (if mesh used)  │  │ (zap → stdout    │ │
          │  └────┬────────┘  └────┬────────────┘  │  + host file)    │ │
          │       │ OTLP/gRPC      │ (mesh telem)  └────────┬─────────┘ │
          └───────┼────────────────┼─────────────────────────┼───────────┘
                  │                │                         │
                  ▼                ▼                         ▼
          ┌──────────────┐  ┌──────────────────┐    ┌──────────────────┐
          │ OTel         │  │ Mesh control     │    │ File-collector   │
          │ Collector    │  │ plane telemetry  │    │ DaemonSet        │
          │ (Deployment, │  │  (Envoy stats)   │    │ (hostPath access)│
          │  N replicas, │  └────────┬─────────┘    └─────────┬────────┘
          │  NOT in mesh)│           │                        │
          └──┬─────────┬─┘           │                        ▼
             │ metrics │ traces      │              ┌──────────────────┐
             ▼         ▼             ▼              │ Log pipeline     │
        ┌─────────┐ ┌────────┐  ┌──────────┐        │ (logstash/vector,│
        │ Scraper │ │ Trace  │  │ Mesh     │        │ JSON parse,      │
        │ (Prom,  │ │ backend│  │ metrics  │        │ field promotion) │
        │ remote_ │ │ (Jaeger│  │ scrape   │        └─────────┬────────┘
        │ write)  │ │ /Tempo)│  └────┬─────┘                  │
        └────┬────┘ └────┬───┘       │                        ▼
             │           │           │              ┌──────────────────┐
             ▼           │           │              │ Search index     │
       ┌──────────┐      │           │              │ (ES/OpenSearch)  │
       │ Long-term│◄─────┘           │              └─────────┬────────┘
       │ metric   │                  │                        │
       │ store    │◄─────────────────┘                        │
       │ (VM/Mimir│                                           │
       │ /Cortex) │                                           │
       └────┬─────┘                                           │
            │                                                 │
            └────────────────┬────────────────────────────────┘
                             ▼
                  ┌──────────────────────┐
                  │  Dashboard tool      │
                  │  (Grafana/equivalent)│
                  └──────────────────────┘
```

## Component Rules

### OTel Collector
- Deploy as Deployment with ≥ 3 replicas (not DaemonSet — DaemonSet wastes resources for OTLP, and you cannot tail-sample across nodes).
- Pipelines: separate traces, metrics, logs pipelines in the collector config. Shared receivers, separate processors and exporters.
- Processor minimum set: `batch` (always), `memory_limiter` (always), `tail_sampling` (if backend supports it), `resource` (to inject k8s.pod.name etc. when not on SDK).
- Annotate the collector pods to **exclude from mesh** (e.g. `sidecar.istio.io/inject: "false"`). Telemetry must not depend on mesh data plane.
- Resource limits: start at 250m CPU / 512Mi mem requests; 4 CPU / 8Gi limits. Tune from real load.
- Listen on OTLP gRPC (4317) and OTLP HTTP (4318) at minimum.

### Metrics path
- App SDK exports via OTLP → collector → Prometheus exporter scrape OR direct remote_write to long-term store. A process picks ONE egress (OTLP push, or a Prom scrape endpoint), per the SKILL `Decision Points`; collector/scrape/remote_write is a platform back-stage choice.
- Long-term store (VictoriaMetrics, Mimir, Cortex, or managed) MUST receive its samples from the collect/scrape layer (`remote_write` from a scraper, or collector `remote_write`/OTLP) and stay separate from it.
- Dashboards and alerting query the long-term store, NOT the scraper. The scraper is fungible.
- AlertManager is OPTIONAL — see `alerting-and-on-call.md` for the grafana-only pattern.

### Trace path
- SDK → collector (with batch + tail-sampling processor) → trace backend (Jaeger v2, Tempo, Zipkin, or a vendor).
- Sampling: head-sample 1–10% in SDK; tail-sample errors + slow + named-route at 100% in collector.
- Span attributes mandatory: `service.name`, `deployment.environment`, `k8s.pod.name`, baseline labels matching metrics.
- Trace retention: hot 7 days, warm 30 days, cold optional. Most queries are < 24h old.

### Log path
- App writes JSON to **stdout** (preferred) OR to a known host file path (rotated).
- File-collector DaemonSet reads from hostPath (e.g. `/opt/<org>/app/log` or `/var/log/containers`) → ships to log pipeline.
- Log pipeline (logstash, vector, fluentbit) parses JSON, promotes nested fields to root, adds metadata (k8s namespace, pod, node).
- Index by log-id and trace-id at minimum. Time-based index rollover (daily or larger).
- Daemonset and collector pods MUST be excluded from mesh.

### Dashboard tool
- One tool joins metrics + traces + logs. Grafana is the de facto baseline.
- Service overview dashboard template includes: QPS, latency p50/p90/p99, error rate, saturation (CPU/mem/queue depth), top-N hot endpoints, error budget burn.
- Per-team dashboards inherit from the template; do not let teams rebuild the basics.

## Anti-patterns to refuse

- SDK → backend direct, no collector: loses batching, central sampling, retry buffer.
- DaemonSet collector for OTLP: wastes resources, breaks tail sampling.
- Mesh-injected collector: telemetry depends on the thing it observes.
- Prometheus as long-term store: loses data on restart, hard to scale.
- AlertManager + chat webhook + grafana alerting all running in parallel without ownership: alert duplication.
- Per-pod log volume PVC: high cost, IO contention, fragility.

## Cardinality: bounded metrics for alerting, high-cardinality events for investigation

The core insight of high-cardinality observability (Honeycomb and others; Majors / Fong-Jones / Miranda, *Observability Engineering*, 2022) is that **metrics and events do different jobs; do not mix them**. This stack divides them like this:

- **Metrics (bounded label set) for alerting and overview dashboards.** Label cardinality is strictly controlled (see `metrics-conventions.md`), so metrics can be aggregated and compared and are cheap to keep for a long time. They answer: **"Is the system healthy, now or over the last N periods?"**
- **Traces and structured log events (high cardinality) for investigation.** They may carry user_id, request_id, tenant_id and any business attribute, are not pre-aggregated, and are joined by trace_id. They answer: **"Why was this request slow or wrong? Why did this user's workflow fail?"**
- **Exemplars connect the two.** A metric data point carries a representative trace_id, so from an unusual latency histogram bucket you can jump straight to a matching trace. Exemplar support is stable in the OTel metrics SDK specification, but it works only when the SDK, the exporter and the backend all enable it. Confirm that the whole path in your stack does before you rely on it.

**Rules:**
- **Refuse high-cardinality dimensions** (user_id, tenant_id, request_id, order_id and so on) in metric labels by default; they usually blow up cardinality. Check against the cardinality budget threshold in `metrics-conventions.md`. Only a bounded, enumerated dimension, such as a fixed set of ≤ N tenant tiers, is allowed after a budget review. Everything else goes into a trace span attribute or a structured log field.
- Alert on metrics (bounded labels, aggregated). After an alert, on-call drills down with traces and events.
- Do not pre-aggregate every business dimension on a metric in case someone asks. That is what traces and logs are for.

With SLI/SLO (`sli-slo-design.md`): SLIs, SLOs and error budgets all live in the metric layer (bounded). Event-first investigation is the step after an SLI alert fires.
