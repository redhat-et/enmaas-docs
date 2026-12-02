# Compatibility and evidence

**Reviewed: 2026-12-08.** This page separates the supplied hosted service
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

**Live evaluation: 2026-12-02.** The [self-hosted model guide](../deploy/self-hosted-models.md) records a private Ubuntu 24.04 AWS DLAMI GPU backend connected to the RHEL gateway. It does not change the supplied hosted-service profile or qualify an OpenShift registration UI.

| Component | Evaluated source/runtime | Release boundary |
| --- | --- | --- |
| GPU backend | `g5.2xlarge` A10G; vLLM v0.30.0 digest and Qwen INT4 revision pinned in the guide | One text-only model, 32,768 context, one concurrent sequence; no general throughput, multimodal or client-tool certification |
| Local RHEL registry | Mini [`aeda46e`](https://github.com/redhat-et/enmaas-mini/commit/aeda46e3cbd09bac10ab3b3c5d5c0926237148e8), including feature `dc2e5d1`, install readiness, recovery durability guards and failed-candidate cleanup | [Mini PR #88](https://github.com/redhat-et/enmaas-mini/pull/88) source candidate; no claim that the published Mini installer or images contain this feature |
| Registration CLI | CLI [`b68e2eb`](https://github.com/redhat-et/enmaas-cli/commit/b68e2eba53c73402cfcb1ca175f28d8961e252c9), documentation-only follow-up to validated implementation `affb7ec` | [CLI PR #4](https://github.com/redhat-et/enmaas-cli/pull/4); newer than the general CLI baseline; registration is separate from CLI PR #3 bulk-key work |
| Gateway services | Locally built PriceTag PR #172 source [`28cbf2c`](https://github.com/redhat-et/pricetag-metering/commit/28cbf2cdf36d95010e9dadbd00c4bd03f50dcfe2) and MaaS PR #3 source [`36f4b13`](https://github.com/redhat-et/maas-api/commit/36f4b13e1ba230aa66cb8b59e822169333cfe9c7); canonical Praxis image with metrics and authoritative body-model handling | Candidate service images, not proof of repaired published defaults |

Direct GPU and private gateway-to-backend probes returned answers and usage for Chat Completions and Responses; invalid upstream keys returned 401. Real CLI and browser workflows exercised register, update and remove. Gateway checks exercised streaming and Responses, positive GPU inference ledger spend and quota API agreement, plus continued access to baseline mock aliases. Anonymous and invalid keys returned 401, bare upstream-model spoofing was denied, unsupported Anthropic model routing returned 404, and the operator registry remained unavailable at the public gateway (404).

After deploying Mini `aeda46e`, the final gateway acceptance run again passed **20/20 checks**. Normal CLI registration passed on the preceding reviewed revision. An injected activation failure restored all seven managed configuration files byte-for-byte with their prior metadata and pricing, reactivated the gateway and cleaned the failed candidate secret. A separate post-publication commit-marker durability failure preserved the consistent new active configuration and blocked registry construction and mutations; explicit recovery restored all seven files and metadata plus the prior price and cleared the recovery guard. Those activation and commit-publication fault tests passed live on `a5580a4`. On `aeda46e`, a live fault after guard removal blocked a fresh registry constructor and later mutations while directory resync failed, preserving the active files; successful resync then allowed a normal commit, and the final `32768` context / `8192` output limits were restored. The final Mini offline suite passed **27/27 checks**, with **29 registry tests** passing; the CLI source passed its full tests, vet and race checks.

This evidence applies to that candidate stack. Run the [acceptance sequence](../deploy/self-hosted-models.md#6-verify-through-the-gateway-as-an-ordinary-user) again after selecting your exact commits, image digests and configuration. Registry unit/offline tests and a strict documentation build are separate from those runtime checks. GPU boot enable and restart policy were inspected, but a host reboot, production load test, HTTPS registry reverse proxy and OpenShift registry deployment were not evaluated.

Separate OpenShift GPU connectivity and model validation were not performed and are out of scope for this guide. That qualification work was stopped; no OpenShift deployment procedure or completed qualification is claimed here.
