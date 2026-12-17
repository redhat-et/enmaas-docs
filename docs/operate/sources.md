# Documentation sources

The guides are checked against the following reviewed source snapshots. Source revisions anchor command and configuration contracts; they do not replace runtime qualification or imply a release support commitment.

| Source | Reviewed revision / scope | Used for |
| --- | --- | --- |
| [enmaas-helm](https://github.com/redhat-et/enmaas-helm/tree/ddbe7fe367843112201dfb8b638fe84e2aedc089) | `ddbe7fe` | Chart values/schema, OpenShift Routes, secret names, health checks, security defaults and image inventory |
| [enmaas-mini](https://github.com/redhat-et/enmaas-mini/tree/ad35641) | `ad35641` | Published single-server installer, private CA, rootless units, provider inputs and management helpers |
| [enmaas-cli](https://github.com/redhat-et/enmaas-cli/tree/e7168bf3fc48f2e7e8740528acf9a715b48d871e) | `e7168bf` | Commands, authentication, caller identity, custom CA, gateway discovery and validation discipline |
| Supplied hosted-service profile | Reviewed 2026-12-02 | Three hosted model IDs, dialects, authentication, request/context limits and known response behavior |
| Supplied client configuration snapshot | Reviewed 2026-12-02 | Six client recipes and sanitized JSON/TOML downloads; version scope is stated on each page |

## Self-hosted model workflow sources

The 2026-12-02 [GPU registration evaluation](compatibility.md#self-hosted-gpu-registration) adds these sources without changing the earlier baselines:

| Source | Revision / scope | Used for |
| --- | --- | --- |
| [Mini operator registry](https://github.com/redhat-et/enmaas-mini/tree/aeda46e3cbd09bac10ab3b3c5d5c0926237148e8) | `aeda46e`, [Mini PR #88](https://github.com/redhat-et/enmaas-mini/pull/88), feature `dc2e5d1` plus readiness and reviewed durability/cleanup repairs | Root install, UI/API fields, private backend allowlist, credentials, active config patching, flat input/cache rates, pending/guarded transaction recovery, startup/mutation directory-resync barriers and candidate-secret cleanup |
| [PriceTag PR #172](https://github.com/redhat-et/pricetag-metering/pull/172), [MaaS PR #3](https://github.com/redhat-et/maas-api/pull/3) | Evaluation sources [`28cbf2c`](https://github.com/redhat-et/pricetag-metering/commit/28cbf2cdf36d95010e9dadbd00c4bd03f50dcfe2) and [`36f4b13`](https://github.com/redhat-et/maas-api/commit/36f4b13e1ba230aa66cb8b59e822169333cfe9c7) | Locally built gateway service candidates; existing image-release gates still apply |
| Private deployment journal and probes | Live evaluation 2026-12-02; raw evidence retained privately | GPU runtime and network/authentication observations, API usage, real UI and gateway accounting checks, activation and commit-marker fault/recovery tests on `a5580a4`, plus guard-removal resync fault testing and final gateway acceptance on `aeda46e` |

The public guide uses a placeholder private backend address and excludes cloud account/resource IDs, actual addresses, hostnames, credentials and the backend launch recipe. The additional 2026-12-14 evaluation below preserves that boundary. Neither source commits nor successful runtime checks imply a released or supported product combination.

## Additional Qwen3-8B qualification

The [2026-12-14 evaluation](compatibility.md#qwen3-8b-with-published-service-pins) used Mini gateway baseline [`6bd24a6`](https://github.com/redhat-et/single-server-ai-gw/tree/6bd24a6f4852f393cd07e19d49ef79ac30f66fb2), registry implementation `aeda46e`, the published image digests recorded in compatibility, vLLM v0.30.0 and the exact Qwen3-8B revision recorded there. Real gateway API and Playwright MCP UI evidence covers registration and removal through both paths, restored inference and exact quota accounting. Raw state, credentials and infrastructure identifiers are retained privately.

The [security audit report](https://github.com/redhat-et/single-server-ai-gw/blob/09bc81e6beaf31c57a73733958446418706314d5/docs/development/model-registry-security-audit.md) records the original findings on the evaluated HTTP revision. The follow-up registry implementation and companion CLI now require verified HTTPS and add absolute read deadlines; the guide also documents recovery and provider-refresh repairs. Historical raw deployment evidence is retained separately from isolated remediation tests. Source pins and successful functional checks do not imply security approval or a release.

## How to interpret examples

Deployment endpoints and user addresses use reserved example domains. Source-control and public official documentation links retain their real public hosts. Internal onboarding portals, actual service/cluster names, instance addresses, provider credentials and user keys are omitted.

Hosted limits are not universal self-hosted defaults. A downloadable configuration is an example you must adapt to your endpoint, model access and client version. Syntax/build checks do not establish live client, model, tool or deployment compatibility. The [compatibility page](compatibility.md) identifies pending source/image work.

## Updating a guide

Check changed flags/routes against implementation and schema, refresh structured examples and source anchors, build with strict internal-link checks, and inspect desktop/mobile pages. Record live tests only when actually executed on the exact source/image/platform combination. Keep unredacted evidence and credentials out of this public repository.

The current operator install and certificate-trust instructions target registry source [`893ab56`](https://github.com/redhat-et/single-server-ai-gw/tree/893ab56c3481a34c483dae8ad79846704df943d2), merged through [Mini #88](https://github.com/redhat-et/single-server-ai-gw/pull/88) in main commit [`6b18345`](https://github.com/redhat-et/single-server-ai-gw/commit/6b18345ff3b093e0d28d58af403c206c7cf9f027) on 2026-12-17, and companion registry CLI [`5c18414`](https://github.com/redhat-et/enmaas-cli/commit/5c1841496d2d1d00cee9400d7ea3f8b0e125c024). The merged registry/renderer code matches the reviewed feature revision. Its staged installation, explicit TLS renewal, durable recovery, retryable candidate cleanup and management transport are described in the [pinned operations/audit record](https://github.com/redhat-et/single-server-ai-gw/blob/893ab56c3481a34c483dae8ad79846704df943d2/docs/development/model-registry-security-audit.md). Historical source pins above remain evidence for their original evaluations; they are not the active installation target.

This coordination does not implement principal-aware model-catalog enforcement. Mini's pinned public catalog is deployment-wide; CLI discovery and root registry inventory do not establish per-recipient model entitlement. No live AWS/RHEL upgrade or production certificate renewal was repeated for this documentation alignment.
