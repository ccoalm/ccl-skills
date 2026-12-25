# Metrics Conventions

## Baseline labels (attached automatically by the framework metrics client)

| Label | Source | Notes |
|---|---|---|
| `service` (or `psm`) | env var | Service identity — PSM-style `<owner>.<class>.<env>` or `service.name` OTel attribute. |
| `lane` / `env` | env var | Deployment environment label (`prod`, `test`, `pre`, or named lane). When the mesh routes traffic per lane, a lane label lets you isolate per-lane regressions. |
| `idc` / `region` | env var | Data center / cloud region. |
| `cluster` | env var | Kubernetes cluster name (or equivalent orchestrator unit). |

The framework metrics client appends these to **every** metric automatically. Service code calls `cli.Counter(ctx, name, value, kvs...)` with only domain-specific labels; the baseline labels are invisible to the caller.

**Instance identity (`pod_name`/`pod_ip`/`node_ip`/`instance`) is NOT a baseline metric label.** Pods churn under autoscaling/rollouts, so as a label they create unbounded series over the retention window (each labelset = a separate time series). Emit instance identity as **OTel resource attributes** and **log fields**. Do not label every metric with it: to reach a specific instance, use **exemplars** or a low-churn `*_info` target-metadata metric joined at query time.

## Per-metric labels — cardinality discipline

Allowed:
- API path (templated, e.g. `/v1/users/:id`, never raw URL).
- Endpoint / handler name.
- Method (GET/POST/...).
- Error code class (`server_panic`, `validation_error`, `upstream_timeout` — bounded enum).
- Status code class (`2xx`, `4xx`, `5xx`).

Refuse:
- User-id, tenant-id, account-id.
- Raw URL with query string.
- Free-text error message.
- Log-id, trace-id, request-id (these are exemplar attachments, not labels).
- Timestamps as labels.

Cardinality test: `count_distinct(label_value) × count_distinct(other_labels) × series_count`. If projected > 10^6, refuse the label and route the data to exemplar traces or to a different signal type.

## Instrument selection

| Use case | Instrument | Notes |
|---|---|---|
| Request rate, error count | Counter (monotonic) | Increment-only OTel `Counter` — required for request/error totals so backend `rate()`/`increase()` semantics work. **Do not use `UpDownCounter`** here: it is not monotonic and is meant for active counts such as open connections or queue depth. |
| Latency | Histogram | Bucket boundaries must be sensible for the SLI (e.g. 1ms, 5ms, 10ms, 50ms, 100ms, 500ms, 1s, 5s). |
| Saturation (queue depth, connection pool) | Gauge (Observable, async) | Read-on-collect, not write-on-event. |
| Cumulative resource | Sum | E.g. bytes transferred. |
| One-shot probe | Histogram with single value | When you need percentile semantics. |

Async observable gauges via the OTel SDK reduce noise compared with synchronous sets. Pattern: register one callback per metric; reduce buffered samples (avg/max/last) at collection time.

## Industry methods mapped to these instruments (Golden Signals / RED / USE)

Industry frameworks use different names. This table maps them to the instruments this page already requires:

| Framework | What it watches | Applies to | Instruments on this page |
|---|---|---|---|
| **Google 4 Golden Signals** (SRE Book) | Latency / Traffic / Errors / Saturation | Service level (user-facing service) | Latency → Histogram; Traffic → Counter (request rate); Errors → Counter (error count); Saturation → Gauge (queue / pool / cpu / mem) |
| **RED** (Tom Wilkie; the original Weaveworks post went offline when the company closed, and the best source left is Grafana's own post "The RED Method") | Rate / Errors / Duration | Request-driven service / RPC endpoint | Rate → Counter; Errors → Counter; Duration → Histogram (roughly the request side of the Golden Signals without Saturation; an informal derivation) |
| **USE** (Brendan Gregg) | Utilization / Saturation / Errors | Resource (CPU / memory / disk / NIC / connection pool) | Utilization → Gauge (%); Saturation → Gauge (queue depth); Errors → Counter (driven by the resource, not by requests) |

Which one to use:
- **At the service level, start from Golden Signals or RED.** They are the first choice for watching the health of an API endpoint.
- **At the resource level, start from USE.** It is the first choice for watching the health of a database connection pool, CPU or NIC. It also works for software resources such as a thread pool or goroutine queue.
- Real dashboards often **combine RED and USE**, which Wilkie recommends too. A framework is scaffolding, not doctrine.
- None of the three replaces SLI/SLO design (`sli-slo-design.md`). They are a shared baseline vocabulary for daily dashboards and alerts.

## Naming

`<domain>_<noun>_<unit>_<aggregation_hint>`

Examples:
- `http_server_request_total` — request count, counter.
- `http_server_request_duration_seconds` — latency, histogram (base-unit seconds in the name, per R3; matches the OTel-translated name and the SLI query in `sli-slo-design.md`).
- `rpc_client_call_total` — outbound RPC count.
- `service_panic_total` — recovery counter.
- `queue_pending_messages` — gauge.

Avoid:
- Generic names like `count`, `latency`, `total` without domain.
- Mixed-case names.
- Domain leakage (e.g. `school_login_total` for a non-public service skill; use `auth_login_total` instead).

## SDK initialization

```
MeterProvider:
  - Resource attrs (semconv): service.name, deployment.environment, k8s.pod.name, host.id
  - Reader: PeriodicReader, interval 15s, OTLP gRPC exporter
  - Exporter: insecure inside cluster (TLS at network layer)
View overrides (optional):
  - Custom histogram buckets per metric name.
```

The 15s reader interval matches Prometheus scrape conventions and keeps OTLP push volume sane.

## Prometheus 3.x

**What changes in Prometheus 3.x**

- **Prometheus 3.0 (released 2024-11-14, per `prometheus.io/blog/2024/11/14/prometheus-3-0/`) lifts the UTF-8 normalization requirement.** Metric and label names can contain dots, slashes, colons, and other UTF-8 characters by default. This is the bridge for OpenTelemetry metrics: the dots-to-underscores translation on ingest is no longer mandatory, so `http.server.request.duration` reaches Prometheus and PromQL queries unchanged.
- **OTLP receiver is native.** Prometheus exposes `/api/v1/otlp/v1/metrics` for direct OTel push. Projects that want the legacy underscore shape can opt in to `otlp.translation_strategy = UnderscoreEscapingWithSuffixes` per the migration guide.
- **3.0 has first-class wire support for native histograms.** A native histogram sample is one time series that carries sparse exponential (or custom) buckets. It replaces the Classic histogram shape with its multiple `_bucket` series, and is far more efficient on cardinality and quantile accuracy. You opt in per metric via the SDK; the PromQL `histogram_*` functions handle both representations transparently.
  - Native histograms are stable from 3.8, where scraping them is turned on with the `scrape_native_histograms` setting. Before 3.8 they are experimental and use the feature flag `--enable-feature=native-histograms`. An older server may reject the new setting, and no metric should be native-histogram-only there.
- **Remote-Write 2.0** carries native histograms + metadata + exemplars + created-timestamp in the wire protocol.

**Turning on native scraping can silence alerts.** When a target exposes both forms, the classic `_bucket`, `_sum` and `_count` series stop being scraped by default, so existing queries on them go empty without an error. Set `always_scrape_classic_histograms: true` first, and remove it only after every dashboard, recording rule and alert that uses any of the three has moved. Scraping native histograms also does not forward them. On 3.x, also set `send_native_histograms` in the remote-write config, and query the remote backend for one before making any metric native-only.

**Breaking-change audit before flipping:**

- The feature flags `remote-write-receiver` / `promql-at-modifier` / `promql-negative-offset` are removed. Apps that depend on `--enable-feature=...` for those will fail to start.
- The Remote-Write `enable_http2` default changed to `false`.
- PromQL syntax is tighter for `@` and negative-offset edge cases.

Pin the Prometheus version in platform manifests, rehearse the upgrade on a non-critical scrape target, and verify that dashboards / recording rules / alerts still parse before flipping production.

**Migration discipline for the UTF-8 names flip on existing deployments.** Switching translation off on a running platform silently breaks every PromQL expression that references the translated underscore names: `http_server_request_duration_seconds_bucket` no longer exists if the OTel name `http.server.request.duration` now arrives un-normalized. Underestimating this is the typical "silent dashboard outage on Tuesday morning after a platform upgrade" failure. Required pre-flip steps:

- (a) Inventory every PromQL expression that references OTel-translated metric names, across dashboards / recording rules / alert rules.
- (b) Dual-publish both forms during a bake window (the Collector emits both transformed and untransformed series via a duplicating processor), or migrate the query references first against a staging Prometheus before flipping production.
- (c) Run `promtool check rules` plus a query-result dry-run on critical alerts.
- (d) Flip the translation strategy only after the inventory shows zero unmigrated references.

## OpenTelemetry GenAI Semantic Conventions (Development → opt-in)

**OTel GenAI conventions** standardize LLM observability across providers. They now live in their own repository, [semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai); the old page on `opentelemetry.io` is no longer maintained.

- **Check the status at the top of its docs first: while it says Development, names can change in any release.** So pin the instrumentation version, record which convention version it emits, and read the changelog before upgrading, because a rename breaks dashboards and alerts without an error.
- **Attributes and metrics.** Span attributes include `gen_ai.provider.name` (older instrumentation emits `gen_ai.system`), `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.request.temperature`, `gen_ai.usage.input_tokens` (includes cached tokens per spec), and `gen_ai.usage.output_tokens`. There is also a client duration metric for end-to-end latency: `gen_ai.client.operation.duration` in the older conventions, `gen_ai.client.inference.duration` in the new repository.
- **Which names a library emits.** Some instrumentations keep emitting the v1.36.0-or-earlier names unless `OTEL_SEMCONV_STABILITY_OPT_IN` includes `gen_ai_latest_experimental`. The new repository has dropped that transition guidance, so do not assume a library honors the variable. Inspect the emitted spans.
- **Prompt content.** The OTel GenAI spec says that instrumentations SHOULD NOT capture prompt/tool-argument content by default, only metadata (model names, token counts, durations). However, **individual instrumentation libraries vary**: some community SDK middleware (LangChain instrumentations, vendor-specific tracing wrappers, OTel-contrib LLM packages) have historically defaulted to capturing prompt text in spans, contrary to the spec's spirit.
  - The platform side must **audit each instrumentation's prompt/event capture default before enabling GenAI telemetry on a service**. Run a smoke test on a sandbox model call, inspect the emitted span attributes, and confirm that prompts are absent unless explicitly opted in via the library's content-capture flag.
  - Opting in to content capture is a deliberate per-service decision with PII / compliance review. When it is enabled, record content on span attributes, or store it externally and record only a reference (what the conventions recommend for production). Do NOT put it in metric labels: that would explode cardinality and likely violate the platform's label allowlist.
- **Allowlists.** When platform-observability standardizes label / attribute allowlists across services, include the GenAI attributes in the bounded set alongside the HTTP / RPC conventions. Route LLM-specific span events (prompt content, tool-call payloads) through the trace backend, not metric labels, to keep metric cardinality bounded.

## Common mistakes

- Treating per-request fields as labels → cardinality explosion → metric backend OOMs.
- Forgetting to add baseline labels manually because the metrics client wasn't used.
- Using gauge for monotonic counters (loses rate semantics on restart).
- Histogram with too few buckets (loses percentile precision) or too many (storage cost).
- Recording metrics inside a tight loop without rate-limiting (collector receives bursts).

## Observation Discipline (queries, dashboards and new signals)

- Cross-layer evidence boundary: a client-side event does not prove backend success, and a backend metric does not prove that the user saw success. Any conclusion that crosses the client/backend (or service/service) boundary requires identifiers or time windows aligned across the layers, never counts that merely have the same shape on each side.
- Observation code never intrudes on the observed path. **Diagnostic telemetry** (metrics, traces, debug logs) is best-effort and must not add retries, blocking waits, or business-logic branches to the monitored path. Observability that changes the behavior it measures is its own defect class. This best-effort license covers diagnostics only. Mandatory records (security audit, billing/ledger, deletion/erasure evidence, release-gate records) are business writes with their own durable-delivery and failure semantics: their loss is a failure, never shrugged off as telemetry.
- Discover before creating. Before you propose a new event, metric, label, panel, or query, enumerate what already exists for that surface and extend/reuse it. Parallel near-duplicate signals fragment dashboards and split history.
- Environment-name resolution: a user's explicit component/branch/URL/datasource always wins. Never silently substitute a different physical environment for a colloquial environment word. Resolve an unqualified name to the recorded default, and say which one was used.
