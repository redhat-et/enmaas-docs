# Serve and register a self-hosted model

This guide connects a private GPU backend to a **RHEL / Podman EnMaaS gateway**, then registers its alias through the local operator UI or CLI. The GPU host runs vLLM and loads the weights. The registry registers an **already serving backend**; neither the browser nor CLI uploads weights, downloads models or manages GPUs.

!!! warning "Source candidate, not the published installer baseline"

    This workflow was exercised on 2026-12-02 with locally built service candidates. It requires [Mini PR #88](https://github.com/redhat-et/enmaas-mini/pull/88) and [CLI PR #4](https://github.com/redhat-et/enmaas-cli/pull/4), with the service requirements described in [compatibility and evidence](../operate/compatibility.md#self-hosted-gpu-registration). Existing published default images are not proven to contain the required service repairs. This root operator registry is RHEL-only; OpenShift registration and chart UI deployment are unchanged.

All domains below are examples. **`10.0.0.4` is an explicit placeholder private GPU IP**: replace it consistently in the unit, backend allowlist and registration. Keep actual infrastructure identifiers and credentials outside this repository.

## 1. Provision a private GPU host

The evaluated AWS host used the following configuration; reproduce its security boundaries through your approved provisioning process. Recheck availability, AMI provenance and pricing in your chosen region before launch.

| Setting | Evaluated configuration |
| --- | --- |
| OS image | Official AWS Deep Learning OSS NVIDIA Driver AMI GPU PyTorch 2.12, Ubuntu 24.04, dated 2026-11-21 |
| Hardware | `g5.2xlarge`, one NVIDIA A10G with 24 GB nominal GPU memory, 32 GiB host RAM |
| Storage | Encrypted 200 GiB gp3 root volume, including persistent model cache |
| Metadata | IMDSv2 required |
| Placement | Same VPC as the RHEL gateway, with working private routing |
| Inbound inference | TCP 8000 from the **gateway security group only** |
| Inbound administration | SSH from the current administrator's `/32` only |

The first choice, `g6.2xlarge`, failed for capacity in all attempted availability zones; `g5.2xlarge` was the working fallback. The recorded on-demand compute quote was **USD 1.212/hour**, plus EBS and public IPv4 charges. This is historical evaluation pricing, not a current quote or a PriceTag token rate.

The DLAMI already supplied the NVIDIA driver, Docker and NVIDIA container toolkit. Do not substitute a plain Ubuntu image without separately installing and validating those components. Minimal bootstrap on the **GPU host**:

```bash
sudo apt-get update
sudo apt-get install -y curl jq git python3-venv
sudo systemctl enable --now docker
sudo install -d -o root -g root -m 0700 /etc/enmaas-vllm
sudo install -d -o root -g root -m 0755 /var/cache/enmaas-vllm/huggingface
nvidia-smi
sudo docker run --rm --gpus all --entrypoint nvidia-smi \
  docker.io/vllm/vllm-openai@sha256:5f5e535216848d0c52159c8c13a0af04be5f6fe1a84e79914300610796f76d40
```

The pinned image was vLLM **v0.30.0**. Consult the [upstream Docker guide](https://docs.vllm.ai/en/latest/deployment/docker/) for runtime prerequisites; this recipe uses the tested digest and restrictions below.

## 2. Download the pinned weights and create an upstream key

Run on the **GPU host**, outside any browser session:

```bash
sudo python3 -m venv /opt/enmaas-hf
sudo /opt/enmaas-hf/bin/pip install huggingface_hub
sudo env HF_HOME=/var/cache/enmaas-vllm/huggingface \
  /opt/enmaas-hf/bin/python - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    'RedHatAI/Qwen3.8-27B-INT4',
    revision='91bd022d5b49442a868bc35008f6c21e1860edfa',
    max_workers=4,
)
PY
```

Check the model's license and access requirements before downloading. The helper runs in an isolated environment; model revision and serving image are pinned independently.

Generate a strong upstream bearer without printing it or putting it in argv, user data or shell history. These exclusive creates deliberately fail if files already exist:

```bash
sudo python3 - <<'PY'
import os
import secrets
from pathlib import Path
os.umask(0o077)
key = secrets.token_urlsafe(48)
base = Path('/etc/enmaas-vllm')
with (base / 'upstream.key').open('x') as stream:
    stream.write(key + '\n')
with (base / 'service.env').open('x') as stream:
    stream.write('VLLM_API_KEY=' + key + '\n')
PY
```

Both files must remain root-owned `0600`, inside the root-owned `0700` directory. Transfer **the same upstream key** to the gateway through your approved secret channel, directly into the protected destination in step 4. Never copy private SSH keys onto the GPU guest.

## 3. Start vLLM with systemd

Save the following as `/etc/systemd/system/enmaas-vllm.service` on the GPU host (root-owned `0644`). Replace only the placeholder private bind address as needed:

```ini
[Unit]
Description=Private Qwen3.8 INT4 vLLM inference
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
Type=simple
Restart=always
RestartSec=15
TimeoutStartSec=0
TimeoutStopSec=120
ExecStartPre=-/usr/bin/docker rm -f enmaas-vllm
ExecStart=/usr/bin/docker run --rm --name enmaas-vllm --network host --gpus all --shm-size 4g --security-opt no-new-privileges --cap-drop ALL --env-file /etc/enmaas-vllm/service.env -e HF_HOME=/root/.cache/huggingface -v /var/cache/enmaas-vllm/huggingface:/root/.cache/huggingface docker.io/vllm/vllm-openai@sha256:5f5e535216848d0c52159c8c13a0af04be5f6fe1a84e79914300610796f76d40 RedHatAI/Qwen3.8-27B-INT4 --revision 91bd022d5b49442a868bc35008f6c21e1860edfa --host 10.0.0.4 --port 8000 --served-model-name qwen3.8-27b-int4 --dtype bfloat16 --tensor-parallel-size 1 --max-model-len 32768 --max-num-seqs 1 --enforce-eager --enable-auto-tool-choice --tool-call-parser qwen3_xml --reasoning-parser qwen3 --default-chat-template-kwargs '{"enable_thinking":true}' --language-model-only --max-num-batched-tokens 2048 --gpu-memory-utilization 0.90
ExecStop=/usr/bin/docker stop -t 100 enmaas-vllm

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemd-analyze verify /etc/systemd/system/enmaas-vllm.service
sudo systemctl daemon-reload
sudo systemctl enable --now enmaas-vllm.service
sudo systemctl status enmaas-vllm.service --no-pager
sudo journalctl -u enmaas-vllm.service -n 60 --no-pager
```

Wait for model loading and authenticated readiness, rather than treating `active` as readiness. The evaluated weight load took about 85 seconds and occupied about 16.84 GiB; GPU memory after inference was about 20.1 GiB. These are observations, not latency or capacity guarantees. Boot enable and restart policy were checked; a host reboot was not part of qualification.

This is a **text-only** deployment (`--language-model-only`), serving `qwen3.8-27b-int4`, with a **32,768-token context** and one concurrent sequence. Registry output metadata will be **8,192 tokens**; it does not add a vLLM server-wide output cap. The model's native 262,144-token context is not the configured deployment limit. Tool/reasoning parser flags do not establish compatibility with every tool client.

Before registration, verify from both the GPU host and the gateway's private network path:

- Authenticated `GET /v1/models` returns `qwen3.8-27b-int4` and `max_model_len: 32768`.
- Chat Completions and Responses return an answer and nonzero usage.
- An invalid upstream bearer gets HTTP 401 on all three routes.
- The listener binds the private address only; TCP 8000 is not publicly reachable.

Use a protected key file in your probe client, never a literal bearer in a command. The same direct checks passed in the recorded deployment; gateway acceptance is a separate step below.

## 4. Install the local operator registry on RHEL

Start with a working [RHEL gateway](rhel.md) containing the qualified service changes. Use a root-owned checkout of the [reviewed Mini registry source](https://github.com/redhat-et/enmaas-mini/tree/aeda46e3cbd09bac10ab3b3c5d5c0926237148e8), retaining its helper modules and web assets together. The system service runs code from that checkout: protect it and its parent directories against unprivileged writes, and retain it after installation.

On the **gateway host**, prepare the registry secret directory:

```bash
sudo install -d -o root -g root -m 0700 /etc/praxis-pricetag/registry
```

Securely place the GPU's upstream key at `/etc/praxis-pricetag/registry/qwen-upstream.key`, root-owned `0600`. All parent directories must be root-owned, not writable by other users and free of symlink traversal. The UI receives the alias `qwen`, never this key or its file contents.

Create `/root/model-registry-config.json`, root-owned `0600`, containing exactly:

```json
{
  "allowed_backends": ["10.0.0.4/32"],
  "credentials": {
    "qwen": "/etc/praxis-pricetag/registry/qwen-upstream.key"
  }
}
```

From the reviewed checkout, run:

```bash
sudo scripts/pricetag/model-registry install \
  --config /root/model-registry-config.json
sudo systemctl status model-registry.service --no-pager
```

Installation creates a separate root operator bearer at `/etc/praxis-pricetag/registry/operator-token` (`0600`) and starts the **system** `model-registry.service` on `127.0.0.1:18088`. It waits up to 30 seconds for an authenticated registry list response before reporting success. Reinstallation preserves existing operator token and registry state.

The operator token, upstream key and ordinary gateway inference key are **three distinct credentials**. This service can change routing and pricing; keep its token in approved operator storage. It has no public gateway route. Do not publish port 18088 or deploy it as a chart UI. The gateway itself remains managed through the existing rootless service helpers; `sudo systemctl` here refers to the registry, not a rootless gateway unit.

## 5. Connect through SSH and register

On your **workstation**, keep this tunnel open:

```bash
ssh -N -L 127.0.0.1:18088:127.0.0.1:18088 ec2-user@gateway.example.com
```

Choose either the UI or CLI; they write the same registration. The initial backend contract accepts only an allowlisted **RFC1918 IPv4 literal HTTP origin**, with an explicit `/32` in the root config. Backend DNS and TLS origins are not supported by this implementation. The private network and security-group boundary are therefore required.

### Operator UI

Open `http://127.0.0.1:18088/`, enter the operator bearer through the token input and select **Connect**. The token input clears and the UI retains the credential in memory only; reconnect after reload. Retrieve the token through your approved private channel without placing it in screenshots, URLs or logs.

Fill the eight fields:

| Field | Value |
| --- | --- |
| ID | `local/qwen3.8-27b-int4` |
| Upstream model | `qwen3.8-27b-int4` |
| Endpoint | `http://10.0.0.4:8000` |
| Context | `32768` |
| Output | `8192` |
| Credential alias | `qwen` |
| Input USD per million | `0.10` |
| Output USD per million | `0.30` |

The endpoint must have **no `/v1`, trailing slash, query or credentials**. Register, inspect the returned row, and verify the gateway as described below. Update the same ID to change its definition; remove it only when you intend to withdraw that route. UI registration, update and removal were exercised against the real deployment.

### CLI

This path requires repository access to `redhat-et/enmaas-cli` and authenticated
Git on your workstation. The CLI repository is internal and cannot be cloned
anonymously. Before using the HTTPS clone command below, configure your Git
credential helper for a GitHub account with repository access, including any
required organization SSO authorization. Keep tokens out of clone URLs and
commands. If you do not have this access, use the **Operator UI** above; it does
not require a CLI checkout or build.

Build the [reviewed CLI registration revision](https://github.com/redhat-et/enmaas-cli/tree/b68e2eba53c73402cfcb1ca175f28d8961e252c9) on a workstation with Git, Make and a Go toolchain matching its `go.mod`. Use a separate checkout from any older CLI build:

```bash
git clone https://github.com/redhat-et/enmaas-cli.git enmaas-cli-registry
cd enmaas-cli-registry
git checkout --detach b68e2eba53c73402cfcb1ca175f28d8961e252c9
make test-all
go vet ./...
mkdir -p "$HOME/.local/bin"
install -m 0755 dist/enmaas "$HOME/.local/bin/enmaas"
export PATH="$HOME/.local/bin:$PATH"
enmaas models register --help
```

The checkout above adds a documentation-only evidence update to the validated implementation `affb7ec`; it does not change the tested CLI code. The older baseline on the [CLI page](../use/cli.md) does not contain registration commands. In an operator shell, load the operator token from a privately delivered owner-only file:

```bash
set +x
export ENMAAS_TOKEN="$(cat "$HOME/.config/enmaas/registry-operator-token")"
enmaas --server http://127.0.0.1:18088 --timeout 3m \
  models registered --json
enmaas --server http://127.0.0.1:18088 --timeout 3m \
  models register local/qwen3.8-27b-int4 \
  --upstream-model qwen3.8-27b-int4 \
  --endpoint http://10.0.0.4:8000 --credential qwen \
  --context 32768 --output 8192 \
  --input-usd-per-million 0.10 --output-usd-per-million 0.30 --json
unset ENMAAS_TOKEN
```

Protect the local token file as `0600`. Do not use `--token` to put the secret in argv. CLI plaintext registry transport requires literal `127.0.0.1` through the SSH tunnel. The client also supports HTTPS transport, but an HTTPS reverse-proxy deployment of this registry was not validated.

The two rates are explicit **example accounting rates**, not AWS costs. Zero is allowed; otherwise use at most four decimal places and no more than `999999.9999`. All input categories, including cached input, use the input rate; there is no automatic cache discount. Discovery does not set pricing independently of registration.

The registry authenticates its `/v1/models` probe and confirms the upstream ID and sufficient `max_model_len`. It validates the candidate Praxis config before activation, preserves existing filters, authentication, static catalog entries and pricing, and adds the managed model's routing, credential and accounting configuration. Changes restart the gateway and can briefly interrupt requests. A successful registration is not a substitute for inference and ledger validation.

## 6. Verify through the gateway as an ordinary user

Clear the operator token and use a separately issued ordinary inference key with the gateway's approved CA. Send the **gateway alias** `local/qwen3.8-27b-int4`, not the bare upstream model name. Follow [deployment validation](validation.md) and verify:

1. The catalog advertises the alias with the configured limits; Chat Completions and Responses return model output and usage. Exercise streaming separately.
2. PriceTag records positive spend at the configured nonzero rates, attributed to the ordinary user; the quota API agrees with ledger usage.
3. Anonymous and invalid-key inference return 401. A bare upstream-model spoof is denied. The unsupported Anthropic model request returns 404, and the registry API is unavailable through the public gateway (404).
4. Previously configured mock or provider aliases still work; registration must not silently replace existing routes or authentication.

The final acceptance run passed 20/20 checks in the evaluated candidate stack. They establish the recorded workflow, not production readiness for every image/client/backend combination. See the exact [qualification boundaries](../operate/compatibility.md#self-hosted-gpu-registration).

## Update, removal and recovery

To update, register the same ID with the full eight-field definition and verify again. For deliberate removal, load the operator token as above, then run:

```bash
enmaas --server http://127.0.0.1:18088 --timeout 3m \
  models unregister local/qwen3.8-27b-int4 --json
enmaas --server http://127.0.0.1:18088 --timeout 3m \
  models registered --json
unset ENMAAS_TOKEN
```

Removal withdraws the route, not the GPU deployment. Historical ledger/pricing rows remain. Previously committed Podman secrets are retained while saved configurations need them for rollback; re-adding the same managed ID is supported. The registry rejects ownership conflicts with unmanaged historical prices and shared upstream mappings rather than taking them over.

If a mutation times out or the CLI reports **unconfirmed**, reconcile with `models registered`, gateway discovery and accounting before retrying. Do not add automatic shell retries. A failed client confirmation does not prove the server rolled back.

Live fault tests on Mini `a5580a4` restored all seven managed configuration files, their metadata and prior pricing after an activation failure, reactivated the gateway and cleaned the failed candidate secret. A separate commit-marker durability failure left the consistent new configuration active, blocked registry startup and mutations, and was explicitly recovered to the saved configuration and price. Normal CLI registration passed on that revision; all 20 gateway acceptance checks passed again after deploying the final Mini `aeda46e` revision.

Durable root-private backups and transaction manifests live under `/etc/praxis-pricetag/registry/transactions/`. A pending journal **or a `recovery-required` guard** blocks startup and mutations until an operator resolves it. If publishing the committed marker fails its durability check, the new configuration stays active; the registry does not start an unsafe automatic rollback. A manifest can therefore say `committed` while its adjacent recovery guard still requires intervention. Before startup or another mutation, the registry also resyncs every transaction directory: if guard removal was visible but its directory sync failed, an absent guard alone does not establish durability. A failed resync blocks startup and mutations without changing the active files; a successful resync permits normal operation when no pending or guarded journal remains.

### Retry a failed directory resync

If resync fails with no pending journal or visible recovery guard, inspect the private registry service and host storage logs and check access to the transaction directories. Correct the underlying filesystem, storage or permission problem preventing directory sync, retaining the transaction manifests and backups. Then on the gateway retry startup, clearing any systemd start-limit failure first:

```bash
sudo journalctl -u model-registry.service -n 60 --no-pager
sudo systemctl reset-failed model-registry.service
sudo systemctl restart model-registry.service
sudo systemctl status model-registry.service --no-pager
```

Startup retries the transaction-directory resync. Once it succeeds and no pending or guarded journal remains, normal operation resumes with the active configuration intact. This case needs no `recover --transaction` target; an unguarded `committed` manifest is not eligible for explicit recovery. If resync still fails, preserve the transaction state and resolve that error before retrying. After startup, verify the authenticated registry list, gateway aliases and accounting again.

### Recover a pending or guarded transaction

If a pending journal or recovery guard is present, inspect the transaction and identify its exact manifest, then on the gateway run:

```bash
sudo scripts/pricetag/model-registry recover \
  --transaction /etc/praxis-pricetag/registry/transactions/change-EXACT/manifest.json
sudo systemctl restart model-registry.service
```

`change-EXACT` is a placeholder for that transaction, not a glob. Recovery accepts a pending journal or a guarded terminal journal, restores saved configuration and the prior owned price, reactivates the gateway, and clears the guard after recording durable completion. Newly created historical price rows may remain. A failed preflight creates no candidate secret. After a confirmed rollback or explicit recovery, the registry removes the failed candidate secret only when no transaction needs recovery and neither managed unit references it; if cleanup cannot be confirmed, retain the transaction metadata for reconciliation. This cleanup does not remove previously committed keys that saved configurations may still require. Retain backups and those keys until authenticated registry, gateway, existing aliases and accounting checks pass and the rollback copies are deliberately retired. See also [upgrades and recovery](../operate/upgrades.md).

## Stop or retire the evaluation

Stopping the GPU host breaks its registered model route but does not stop the RHEL gateway. EBS storage charges continue while stopped; review associated IPv4 charges separately. Remove the model registration when withdrawing service so clients do not discover an unavailable model.

After an explicit decision to retire the environment, remove its registration, verify remaining aliases, then clean up the GPU instance, unneeded volumes, addresses, security groups and other dedicated provisioning resources through the approved infrastructure process. Check for retained storage and credentials. Keep the separate RHEL gateway unless its retirement is also authorized.
