# Compatibility and evidence

**Baseline reviewed: 2026-12-08; Qwen3-8B registration and security audit: 2026-12-14.** This page separates the supplied hosted service
profile, the current repository contracts and the boundaries observed in the
most recent validation. It records one executed deployment and does not
generalize that result to every later image or configuration.

## Deployment profiles are not interchangeable

| Profile | What the guide describes | Boundary |
| --- | --- | --- |
| Hosted EnMaaS | Supplied model IDs, authentication, API dialects, body limit and client configuration snapshot | The docs do not claim a fresh hosted inference or client test. Your endpoint, key and access come from your service administrator. |
| OpenShift / Helm | Chart `ddbe7fe`; `helm lint` and `helm template` with the guide's example values | Rendering proves the chart contract, not onboarding, accounting or offboarding in a live cluster. Run the acceptance sequence on the target. |
| RHEL / Podman | Mini `ad35641`, published-image PriceTag profile, executed 2026-12-08 on RHEL 9.8 | One real-provider deployment with the digests below. A later image set or configuration needs its own validation. |
| CLI | `e7168bf`, including the gateway-catalog, bulk key-ownership and integration-smoke merges | The offline suite and this deployment's command matrix passed; hosted and every self-hosted configuration still need their own checks. |

## Image alignment at this review

Helm `ddbe7fe` and Mini `ad35641` select the same digests for the gateway
profile:

| Component | Digest |
| --- | --- |
| Praxis | `sha256:240bcdaa73f4ca81a670dc0451db3072aa5190eca71f2af13c5ddfb75e49abdc` |
| MaaS (`enmaas-api`, revision `b169f5a`) | `sha256:cadfb155250de3db167888f82eb532122aa7b4e0ad55f9c22a849b61eb295878` |
| PriceTag metering (revision `20fa704`) | `sha256:2b158902213be0350049643d228fe7ca22ad54a9fe85b4aa306b48f642d0dce0` |
| PostgreSQL (`hi/postgresql`) | `sha256:52e9435300b2fe89f8534e03e86d54179b86a1a4ca29a9c4bd426b000958a4b9` |

Identical images are a prerequisite, not proof of identical behavior. The
published MaaS image is now the upstream Go API; the installer's verified
revision list is the gate for private MaaS HTTPS. Helm's chart sets a different
partner key group (`enmaas`) than Mini's standalone metering
(`system:authenticated`), so identity and authorization checks must be repeated
per profile.

## Observed standalone boundaries

These were reproduced against Mini's published profile on 2026-12-08. They are
configuration boundaries of this profile, not universal PriceTag behavior:

| Area | Observation |
| --- | --- |
| MaaS access | The standalone MaaS service listens on loopback over HTTPS with its own CA. Clients need an SSH tunnel, `https://`, and that CA; a plain-HTTP request returns `400 Client sent an HTTP request to an HTTPS server`. |
| Partner API | `users`, `usage user`, `usage report` and `models list` return `503 partner API authentication is not configured`. Do not plan onboarding through those CLI commands on this profile. |
| Policy API | `policy decide` returns `401 unauthorized` with the management secret; it needs a policy-service bearer that this profile does not expose by default. |
| Container health | The published Praxis image probes `127.0.0.1:9901/healthy`, while the Mini configuration puts health/metrics on 9902. The AWS mock run showed `unhealthy` / HTTP 404 despite working verified inference. Treat the image/Quadlet healthcheck correction as an open runtime follow-up. |
| Post-budget defaults | The published mock run returned preconfigured exception IDs in `quota me`; those IDs were not enabled models. Inspect the active Safety Net policy before asserting the exception list is empty. |
| Gateway health | The gateway does not serve `/healthz` or `/readyz`. Use the metering service for `enmaas health` and `enmaas ready`. |
| Admin quota view | `quota me` for the `admin` key reports `exempt:false, enforced:true`. Admin exemption should not be described as applying to the quota view without checking the deployed revision. |
| Key creation errors | The CLI can report an unconfirmed mutation for a deterministic `400` (for example an expiry above the 90-day maximum). Always list keys before retrying; the server rejected the write in the validated case. |

The user-facing fixes and exact commands are in [Use the EnMaaS CLI](../use/cli.md)
and [Deploy on RHEL with Podman](../deploy/rhel.md).

## Qualification boundaries

Record source commits, image digests, platform version, backend modes, TLS and
provider configuration for each target. Verify users, budgets, usage, key
ownership and revocation, not just container health.
[Deployment validation](../deploy/validation.md) gives the acceptance sequence.

## Self-hosted GPU registration

**Live evaluation: 2026-12-02.** The [self-hosted model guide](../deploy/self-hosted-models.md) registers an already serving private GPU backend with the RHEL gateway through the operator UI. It does not change the supplied hosted-service profile or qualify an OpenShift registration UI.

| Component | Evaluated source/runtime | Release boundary |
| --- | --- | --- |
| GPU backend | `g5.2xlarge` A10G; vLLM v0.30.0 and Qwen INT4 revisions pinned in the private evaluation journal | One text-only model, 32,768 context, one concurrent sequence; no general throughput, multimodal or client-tool certification |
| Local RHEL registry | Mini [`aeda46e`](https://github.com/redhat-et/enmaas-mini/commit/aeda46e3cbd09bac10ab3b3c5d5c0926237148e8), including feature `dc2e5d1`, install readiness, recovery durability guards and failed-candidate cleanup | [Mini PR #88](https://github.com/redhat-et/enmaas-mini/pull/88) source candidate; no claim that the published Mini installer or images contain this feature |
| Gateway services | Locally built PriceTag PR #172 source [`28cbf2c`](https://github.com/redhat-et/pricetag-metering/commit/28cbf2cdf36d95010e9dadbd00c4bd03f50dcfe2) and MaaS PR #3 source [`36f4b13`](https://github.com/redhat-et/maas-api/commit/36f4b13e1ba230aa66cb8b59e822169333cfe9c7); canonical Praxis image with metrics and authoritative body-model handling | Candidate service images, not proof of repaired published defaults |

Direct GPU and private gateway-to-backend probes returned answers and usage for Chat Completions and Responses; invalid upstream keys returned 401. Real browser workflows exercised register, update and remove. Gateway checks exercised streaming and Responses, positive GPU inference ledger spend and quota API agreement, plus continued access to baseline mock aliases. Anonymous and invalid keys returned 401, bare upstream-model spoofing was denied, unsupported Anthropic model routing returned 404, and the operator registry remained unavailable at the public gateway (404).

After deploying Mini `aeda46e`, the final gateway acceptance run again passed **20/20 checks**. Normal registration passed on the preceding reviewed revision. An injected activation failure restored all seven managed configuration files byte-for-byte with their prior metadata and pricing, reactivated the gateway and cleaned the failed candidate secret. A separate post-publication commit-marker durability failure preserved the consistent new active configuration and blocked registry construction and mutations; explicit recovery restored all seven files and metadata plus the prior price and cleared the recovery guard. Those activation and commit-publication fault tests passed live on `a5580a4`. On `aeda46e`, a live fault after guard removal blocked a fresh registry constructor and later mutations while directory resync failed, preserving the active files; successful resync then allowed a normal commit, and the final `32768` context / `8192` output limits were restored. The final Mini offline suite passed **27/27 checks**, with **29 registry tests** passing.

This evidence applies to that candidate stack. Run the [acceptance sequence](../deploy/self-hosted-models.md#3-verify-through-the-gateway-as-an-ordinary-user) again after selecting your exact commits, image digests and configuration. Registry unit/offline tests and a strict documentation build are separate from those runtime checks. Production load tests, an HTTPS registry reverse proxy and an OpenShift registry deployment were not evaluated.

Separate OpenShift GPU connectivity and model validation were not performed and are out of scope for this guide. That qualification work was stopped; no OpenShift deployment procedure or completed qualification is claimed here.


### Qwen3-8B with published service pins

**Live evaluation: 2026-12-14.** A separate AWS deployment used the same registry implementation at Mini `aeda46e`, a RHEL gateway baseline of [`6bd24a6`](https://github.com/redhat-et/single-server-ai-gw/commit/6bd24a6f4852f393cd07e19d49ef79ac30f66fb2), and the published Praxis, MaaS, PriceTag and PostgreSQL digests in [image alignment](#image-alignment-at-this-review). No service image was replaced with one of the historical repair candidates. The gateway healthcheck override used port 9902 and survived registry mutations; this does not fix the published image's inherited healthcheck.

| Component | Exact evaluated configuration |
| --- | --- |
| Model | [`Qwen/Qwen3-8B`](https://huggingface.co/Qwen/Qwen3-8B), revision `b968826d9c46dd6066d109eabc6255188de91218`, BF16, served as `qwen3-8b` |
| Backend | Ubuntu 24.04 on `g5.4xlarge`, one A10G GPU; vLLM v0.30.0, linux/amd64 image `docker.io/vllm/vllm-openai@sha256:5f5e535216848d0c52159c8c13a0af04be5f6fe1a84e79914300610796f76d40` |
| Limits | Backend context 8,192 tokens, one concurrent sequence; gateway alias `local/qwen3-8b`, catalog output metadata 2,048 |
| Network | Private-interface HTTP backend; inference ingress restricted to the gateway security group; operator API on gateway loopback reached through SSH |
| Accounting | Explicit example rates $0.10 per million input tokens and $0.30 per million output tokens, with cached input at the input rate; these are not AWS cost recovery rates |

Direct backend discovery, Chat Completions, streaming Chat and Responses passed; anonymous and invalid keys returned 401 on discovery/chat/Responses. The final gateway acceptance run passed **24/24 checks**, including exact catalog limits, ordinary-user chat/streaming/Responses, authenticated-user ledger attribution and quota reconciliation, identity-spoof rejection, bare upstream-model rejection, unsupported Anthropic routing 404, public operator-route 404, and continued real OpenAI inference. Three Qwen requests with 17 input and two output tokens each increased quota spend by exactly $0.0000069.

The system API exercised update, removal, re-registration and persistence after a registry restart. A separate **Playwright MCP 0.0.87** run drove the actual UI through Connect, all eight form fields, Register model, Remove and its confirmation, restoration, and Disconnect. Removing through the original system API was independently reconfirmed. Each removed state disappeared from the UI and public catalog and returned 404 for authenticated inference; each restored state served real output and usage. All eight API/UI lifecycle transactions committed, and the model was left registered. Historical pricing and rollback secrets remained by design.

An intermediate post-lifecycle client run encountered a TLS handshake timeout; fresh health/login and the subsequent complete acceptance run passed without configuration changes. No cause was established. Current-host fault injection, production load, all clients, multimodal/tools, other GPU sizes, backend TLS/DNS and OpenShift were not qualified by this evaluation.

### Operator registry security audit

The [2026-12-14 source/deployment audit](https://github.com/redhat-et/single-server-ai-gw/blob/09bc81e6beaf31c57a73733958446418706314d5/docs/development/model-registry-security-audit.md) covers registry implementation `aeda46e`. **The original implementation had two findings; the follow-up HTTPS revision remediates both in source:**

- **Medium — local service impersonation:** an unprivileged process that owns the loopback port before the service starts can receive the readiness client's operator bearer and return an accepted response. A controlled reproduction used an unprivileged listener, the deployed root readiness function and a synthetic bearer on an ephemeral port. The production listener and token were not used. The remediation uses a separate root-private registry certificate and verified HTTPS for readiness, browser and CLI access; clients must obtain the public certificate through trusted SSH.
- **Low — slow-header management denial of service:** 16 unauthenticated trickled-header connections occupied all request slots beyond the 30-second idle timeout in an isolated instance. A legitimate request succeeded after those connections closed. The remediation enforces an absolute read deadline in addition to idle timeout and connection limits, including TLS negotiation and body reads.

The audit passed 42 non-destructive live API probes, 14 isolated browser injection/storage checks and 29 existing registry tests. Active configuration hashes were unchanged; final registration and health checks passed. No remote authentication bypass, backend allowlist bypass, cross-origin mutation, DOM injection or improper secret-file access was reproduced in that scope. Root-process hardening, per-operator credentials and sanitized audit events remain follow-ups; package/container CVE scans and a full gateway or AWS security audit were not performed. The original HTTP deployment was not upgraded by the source-fix work. Its historical functionality checks do not qualify the new HTTPS transport or make the draft registry released.


### Security and recovery remediation qualification

The earlier follow-up registry revision [`09bc81e`](https://github.com/redhat-et/single-server-ai-gw/commit/09bc81e6beaf31c57a73733958446418706314d5) addressed the two original security findings and two subsequent contract findings. Both automatic first-registration rollback and explicit recovery skip deleted files during relabeling. Provider refresh removes/verifies the managed overlay, regenerates native routes with the prepared MaaS transport, and replays private models; it shares the registry lock and recovery guards. Coverage includes external and legacy providers, HTTP and private HTTPS MaaS, multiple registered models, and refresh when private models are the only remaining OpenAI routes.

The updated implementation passed 38 registry tests and 47 provider tests. Targeted runs also passed on RHEL/Python 3.9. In a separate RHEL instance of the server with the actual 30-second/16-slot settings, 16 trickled TLS connections no longer excluded an authenticated request after 32 seconds. An unprivileged plaintext impersonator received a TLS ClientHello but no synthetic bearer and was not accepted by readiness. The production listener and token were not used in these adverse probes.

An isolated Chrome fixture trusted only the test registry certificate's public key, rejected a different certificate, and passed HTTPS Connect, registration, confirmed removal, re-registration, storage/cookie checks and Disconnect. It used synthetic credentials and in-memory registrations, not a new end-to-end deployment of the GPU gateway. The companion CLI requires HTTPS even for loopback and uses its existing `--ca-file` option; its unit/compiled suite and `go vet` passed. Certificate trust must be configured before entering an operator bearer. Root-process sandboxing, per-operator audit events and broader production qualification remain follow-ups.

### Current operator registry source

The installation guide now pins [Mini `893ab56`](https://github.com/redhat-et/single-server-ai-gw/tree/893ab56c3481a34c483dae8ad79846704df943d2), merged through [Mini #88](https://github.com/redhat-et/single-server-ai-gw/pull/88) on 2026-12-17. It adds first-private-model handling on Anthropic-only gateways, complete managed-cluster drift checks, a total upstream probe deadline, exact request-body framing, durable rollback unlinks, retryable candidate cleanup, failed-price ownership compensation, a root-staged runtime, authenticated Podman management transport and explicit TLS renewal/recovery. Registry API routes, eight-field model definitions, public-certificate paths and HTTPS trust remain compatible with the coordinated [CLI `5c18414`](https://github.com/redhat-et/enmaas-cli/commit/5c1841496d2d1d00cee9400d7ea3f8b0e125c024); its documentation aligns these limits without changing the client behavior.

The [2026-12-17 review](https://github.com/redhat-et/single-server-ai-gw/pull/88#pullrequestreview-6345335102) reports 137 local tests at that revision: 54 registry, 48 provider, 12 management-client, 19 container-demo and four external management-client tests. The earlier [Actions run on `893ab56`](https://github.com/redhat-et/single-server-ai-gw/actions/runs/49371937645) passed real disposable container bootstrap and 17 API/browser/quota checks. These results do not repeat the live AWS/RHEL GPU upgrade or production certificate renewal. Historical live results above retain their original revisions and transport scope.

Principal-aware model-catalog enforcement remains incomplete. At this revision, public `/v1/models` is a static deployment-wide inventory; a recipient key on that request is neither validated nor used for filtering. Root registry inventory and the global upstream allowlist are separate from per-user model entitlements. The companion CLI displays the returned inventory and cannot enforce server policy. Recipient-specific catalog filtering remains separate implementation work; independently qualify server-side inference policy. This registration workflow does not establish those per-user guarantees.
