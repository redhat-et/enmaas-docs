# Documentation sources

The guides are checked against the following reviewed source snapshots. Source revisions anchor command and configuration contracts; they do not replace runtime qualification or imply a release support commitment.

| Source | Reviewed revision / scope | Used for |
| --- | --- | --- |
| [enmaas-helm](https://github.com/redhat-et/enmaas-helm/tree/24759932ddb4ef99e0b5cbb58e87ec59333c69d4) | `2475993` | Chart values/schema, OpenShift Routes, secret names, health checks, security defaults and image inventory |
| [enmaas-mini](https://github.com/redhat-et/enmaas-mini/tree/ef48c9b83dce8ab82357ed85de532b86788aeab3) | `ef48c9b` | Published single-server installer, private CA, rootless units, provider inputs and management helpers |
| [enmaas-cli](https://github.com/redhat-et/enmaas-cli/tree/488e3115ef16cda777a805227c2baaa155fec703) | `488e311` | Commands, authentication, caller identity, custom CA, gateway discovery and validation discipline |
| Supplied hosted-service profile | Reviewed 2026-12-02 | Three hosted model IDs, dialects, authentication, request/context limits and known response behavior |
| Supplied client configuration snapshot | Reviewed 2026-12-02 | Six client recipes and sanitized JSON/TOML downloads; version scope is stated on each page |

## Self-hosted model workflow sources

The 2026-12-02 [GPU registration evaluation](compatibility.md#self-hosted-gpu-registration) adds these sources without changing the earlier baselines:

| Source | Revision / scope | Used for |
| --- | --- | --- |
| [Mini operator registry](https://github.com/redhat-et/enmaas-mini/tree/aeda46e3cbd09bac10ab3b3c5d5c0926237148e8) | `aeda46e`, [Mini PR #88](https://github.com/redhat-et/enmaas-mini/pull/88), feature `dc2e5d1` plus readiness and reviewed durability/cleanup repairs | Root install, UI/API fields, private backend allowlist, credentials, active config patching, flat input/cache rates, pending/guarded transaction recovery, startup/mutation directory-resync barriers and candidate-secret cleanup |
| [CLI registration](https://github.com/redhat-et/enmaas-cli/tree/b68e2eba53c73402cfcb1ca175f28d8961e252c9) | `b68e2eb`, [CLI PR #4](https://github.com/redhat-et/enmaas-cli/pull/4); documentation-only follow-up to validated implementation `affb7ec` | Register/list/remove commands, loopback-only plaintext, receipt validation and reconciliation |
| [PriceTag PR #172](https://github.com/redhat-et/pricetag-metering/pull/172), [MaaS PR #3](https://github.com/redhat-et/maas-api/pull/3) | Evaluation sources [`28cbf2c`](https://github.com/redhat-et/pricetag-metering/commit/28cbf2cdf36d95010e9dadbd00c4bd03f50dcfe2) and [`36f4b13`](https://github.com/redhat-et/maas-api/commit/36f4b13e1ba230aa66cb8b59e822169333cfe9c7) | Locally built gateway service candidates; existing image-release gates still apply |
| Private deployment journal and probes | Live evaluation 2026-12-02; raw evidence retained privately | GPU hardware/runtime, exact hardened systemd unit, pinned weight/image revisions, API usage, network/authentication, real UI/CLI and gateway accounting checks, activation and commit-marker fault/recovery tests on `a5580a4`, plus guard-removal resync fault testing and final gateway acceptance on `aeda46e` |
| [vLLM Docker documentation](https://docs.vllm.ai/en/latest/deployment/docker/) | Primary upstream reference, checked 2026-12-02 | Container/runtime background; the guide's tested digest remains the reproducible runtime pin |

The public guide transcribes the unit with a placeholder bind address and excludes cloud account/resource IDs, actual addresses, hostnames and credentials. The dated compute price is an evaluation observation, not a current pricing recommendation. Neither source commits nor successful runtime checks imply a released or supported product combination.

## How to interpret examples

Deployment endpoints and user addresses use reserved example domains. Source-control and public official documentation links retain their real public hosts. Internal onboarding portals, actual service/cluster names, instance addresses, provider credentials and user keys are omitted.

Hosted limits are not universal self-hosted defaults. A downloadable configuration is an example you must adapt to your endpoint, model access and client version. Syntax/build checks do not establish live client, model, tool or deployment compatibility. The [compatibility page](compatibility.md) identifies pending source/image work.

## Updating a guide

Check changed flags/routes against implementation and schema, refresh structured examples and source anchors, build with strict internal-link checks, and inspect desktop/mobile pages. Record live tests only when actually executed on the exact source/image/platform combination. Keep unredacted evidence and credentials out of this public repository.
