# Register a self-hosted model through the operator UI

This guide registers an **already serving private backend** — for example a vLLM container on a GPU host — with a **RHEL / Podman EnMaaS gateway** through the local operator UI. The registry manages routing, credentials and accounting; the UI never uploads weights, downloads models or manages GPUs. Deploying and launching the backend is out of scope: bring it up through your approved process, confirm it answers its own routes and authenticated checks, and register the result here.

!!! warning "Opt-in source installation"

    [Mini PR #88](https://github.com/redhat-et/single-server-ai-gw/pull/88) merged on 2026-12-17. Install the registry separately on the gateway from the pinned source below; merging the source does not qualify a published installer or image combination. A 2026-12-02 evaluation used locally built service candidates; a 2026-12-14 Qwen3-8B evaluation also passed with the exact published service pins recorded in [compatibility and evidence](../operate/compatibility.md#qwen3-8b-with-published-service-pins). Those results qualify the recorded combinations, not every published version. This root operator registry is RHEL-only; OpenShift registration and chart UI deployment are unchanged.

!!! warning "Use the HTTPS registry revision and verify its identity"

    The original HTTP candidate had local service-impersonation and slow-header findings. The updated registry requires HTTPS with a separate installation-specific identity and enforces an absolute request-read deadline. Follow the certificate steps below before entering the operator bearer. The historical deployed HTTP evaluation does not qualify this upgraded transport; see [security and remediation evidence](../operate/compatibility.md#operator-registry-security-audit).

!!! note "Deployment-wide inventory"

    At the pinned Mini revision, public `GET /v1/models` returns a static deployment-wide catalog without validating a recipient key. Registration updates that shared inventory; the root operator's registry list and the global upstream-model allowlist do not implement per-user model entitlements. Sending an inference key with a catalog request does not make discovery principal-aware. Recipient-specific catalog filtering remains separate implementation work. Independently qualify server-side inference policy; this registration workflow establishes neither per-user guarantee.

All domains below are examples. **`10.0.0.4` is an explicit placeholder private backend IP**: replace it consistently in the backend allowlist and the registration. Keep actual infrastructure identifiers and credentials outside this repository.

Before registering, confirm from the backend's own network path:

- Authenticated `GET /v1/models` returns the backend's served model ID.
- Chat Completions and Responses return an answer and nonzero usage.
- An invalid upstream bearer gets HTTP 401 on all three routes, and the listener is not publicly reachable.

Use a protected key file in your probe client, never a literal bearer in a command. These direct checks passed in the recorded deployment; gateway acceptance is a separate step below.

## 1. Install the local operator registry on RHEL

Start with a working [RHEL gateway](rhel.md) containing the qualified service changes. Use a root-owned checkout of the [reviewed Mini registry source `893ab56`](https://github.com/redhat-et/single-server-ai-gw/tree/893ab56c3481a34c483dae8ad79846704df943d2), retaining its helper modules and web assets together. The installer stages the runtime, imported helpers, required configuration and UI under root-controlled `/usr/local/lib/praxis-model-registry/release-*` directories. The generated system unit runs the staged code with Python isolated mode. Protect the installation source and its parent directories; rerun the install command from an approved revision to refresh the staged runtime on upgrade.

On the **gateway host**, prepare the registry secret directory:

```bash
sudo install -d -o root -g root -m 0700 /etc/praxis-pricetag/registry
```

Securely place the backend's upstream key at `/etc/praxis-pricetag/registry/qwen-upstream.key`, root-owned `0600`, through your approved secret channel. All parent directories must be root-owned, not writable by other users and free of symlink traversal. The UI receives the alias `qwen`, never this key or its file contents.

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

Installation creates a separate root operator bearer at `/etc/praxis-pricetag/registry/operator-token` and an independent TLS identity at `registry/tls.pem` and `registry/tls-key.pem` (all root-owned `0600`). The private key is not shared with the rootless gateway. The **system** `model-registry.service` serves **HTTPS** on `127.0.0.1:18088`. Readiness trusts only that registry certificate, verifying the service before sending the bearer. Reinstallation preserves the token, identity and registry state; an incomplete certificate/key pair fails closed.

The operator token, upstream key and ordinary gateway inference key are **three distinct credentials**. This service can change routing and pricing; keep its token in approved operator storage. It has no public gateway route. Do not publish port 18088 or deploy it as a chart UI. The gateway itself remains managed through the existing rootless service helpers; `sudo systemctl` here refers to the registry, not a rootless gateway unit.

## 2. Connect through SSH and register

Before opening the tunnel or retrieving the registry certificate, obtain the gateway's SSH host-key SHA256 fingerprint through a trusted channel, such as its cloud/serial console or an administrator who has independently verified it. Compare that fingerprint with the key offered by SSH, and record it in your workstation's `known_hosts` only after it matches. If a key is already saved, verify its fingerprint against the same trusted source; an unverified first-contact key saved during installation is not trusted. Stop and investigate any mismatch.

On your **workstation**, use that verified host key and keep this tunnel open:

```bash
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes \
  -L 127.0.0.1:18088:127.0.0.1:18088 ec2-user@gateway.example.com
```

### Trust the registry certificate

In a separate **workstation Bash terminal**, retrieve **only the public registry certificate** through that trusted connection. As in the [RHEL certificate procedure](rhel.md), the interactive SSH step lets `sudo` prompt for a password and stages the public certificate in the gateway login user's home directory before copying it locally:

```bash
GATEWAY_HOST=ec2-user@gateway.example.com
SSH_OPTS=(-o StrictHostKeyChecking=yes -o ForwardAgent=no)
(
  set -e
  umask 077
  CERT_TMP=$(mktemp ./registry.pem.XXXXXX)
  trap 'rm -f -- "$CERT_TMP"' EXIT
  ssh -t "${SSH_OPTS[@]}" "$GATEWAY_HOST" \
    'sudo install -m 0644 /etc/praxis-pricetag/registry/tls.pem "$HOME/enmaas-registry-public.pem"'
  scp "${SSH_OPTS[@]}" "$GATEWAY_HOST:enmaas-registry-public.pem" "$CERT_TMP"
  openssl x509 -in "$CERT_TMP" -noout -subject -dates -fingerprint -sha256
  mv -- "$CERT_TMP" registry.pem
  ssh "${SSH_OPTS[@]}" "$GATEWAY_HOST" \
    'rm -f -- "$HOME/enmaas-registry-public.pem"'
)
```

Stop if any command fails. Trust this certificate using your approved browser/OS certificate procedure, then open **`https://127.0.0.1:18088/`**. API clients must use the same certificate as their trust anchor. Do not click through certificate warnings or use an insecure TLS override: an SSH tunnel authenticates the host but does not prove which process owns a local port. The registry has no HTTP fallback. Never copy `tls-key.pem` to the workstation.

The certificate is valid for 365 days. Inspect expiry before maintenance and follow the pinned source's [explicit TLS renewal and recovery procedure](https://github.com/redhat-et/single-server-ai-gw/blob/893ab56c3481a34c483dae8ad79846704df943d2/docs/development/model-registry-security-audit.md#renew-the-registry-tls-identity) before it expires. Distribute only the new public certificate through trusted SSH, retain both identities in browser trust and the CLI `--ca-file` PEM bundle during activation or rollback, and keep protected backups. Reinstallation does not silently rotate identities. No production certificate renewal is claimed by the recorded evaluations. If a previous plaintext deployment may have exposed its operator bearer, rotate that credential and restart the registry as part of the upgrade.

The initial backend contract accepts only an allowlisted **RFC1918 IPv4 literal HTTP origin**, with an explicit `/32` in the root config. Backend DNS and TLS origins are not supported by this implementation. The private network and security-group boundary are therefore required.

### Operator UI

After the certificate verifies at `https://127.0.0.1:18088/`, enter the operator bearer through the token input and select **Connect**. The token input clears and the UI retains the credential in memory only; reconnect after reload. Retrieve the token through your approved private channel without placing it in screenshots, URLs or logs.

Fill the eight fields:

| Field | Value |
| --- | --- |
| ID | `local/qwen3-8b` |
| Upstream model | `qwen3-8b` |
| Endpoint | `http://10.0.0.4:8000` |
| Context | `8192` |
| Output | `2048` |
| Credential alias | `qwen` |
| Input USD per million | `0.10` |
| Output USD per million | `0.30` |

These example model IDs and limits match the 2026-12-14 Qwen3-8B evaluation. Use the exact served ID and supported context of your own backend. The output field is catalog metadata; it does not establish enforcement of a per-request output cap.

The endpoint must have **no `/v1`, trailing slash, query or credentials**. Register, inspect the returned row, and verify the gateway as described below. Update the same ID to change its definition; remove it only when you intend to withdraw that route. UI registration, update and removal were exercised against the real deployment.

The two rates are explicit **example accounting rates**, not infrastructure costs. Zero is allowed; otherwise use at most four decimal places and no more than `999999.9999`. All input categories, including cached input, use the input rate; there is no automatic cache discount. Discovery does not set pricing independently of registration.

The registry authenticates its `/v1/models` probe and confirms the upstream ID and sufficient `max_model_len`. It validates the candidate Praxis config before activation, preserves existing filters, authentication, static catalog entries and pricing, and adds the managed model's routing, credential and accounting configuration. Changes restart the gateway and can briefly interrupt requests. A successful registration is not a substitute for inference and ledger validation.

## 3. Verify through the gateway as an ordinary user

Clear the operator token and use a separately issued ordinary inference key with the gateway's approved CA. Send the **gateway alias** `local/qwen3-8b`, not the bare upstream model name. Follow [deployment validation](validation.md) and verify:

1. The deployment-wide catalog advertises the alias with the configured limits; Chat Completions and Responses return model output and usage. Exercise streaming separately. This catalog check does not establish recipient-specific visibility or entitlement enforcement.
2. PriceTag records positive spend at the configured nonzero rates, attributed to the ordinary user; the quota API agrees with ledger usage.
3. Anonymous and invalid-key inference return 401. A bare upstream-model spoof is denied. The unsupported Anthropic model request returns 404, and the registry API is unavailable through the public gateway (404).
4. Previously configured mock or provider aliases still work; registration must not silently replace existing routes or authentication.

The 2026-12-14 Qwen3-8B evaluation passed 24 gateway checks. Playwright MCP exercised UI registration, confirmed removal and restoration; removal through the same system API used for initial registration was also verified. Both removed states disappeared from discovery and returned 404 for authenticated inference. These results establish the recorded workflow, not production readiness or live qualification of the later HTTPS security revision. See the exact [qualification boundaries](../operate/compatibility.md#qwen3-8b-with-published-service-pins).

## Update, removal and recovery

To update, register the same ID with the full eight-field definition and verify again. For deliberate removal, remove that ID in the UI and confirm the returned list no longer contains the route. Removal was exercised against the real deployment.

Removal withdraws the route, not the backend. Historical ledger/pricing rows remain. Previously committed Podman secrets are retained while saved configurations need them for rollback; re-adding the same managed ID is supported. The registry rejects ownership conflicts with unmanaged historical prices and shared upstream mappings rather than taking them over.

If a mutation times out or reports **unconfirmed**, reconcile with the authenticated registry list, gateway discovery and accounting before retrying. Do not add automatic retries. A failed client confirmation does not prove the server rolled back.

Live fault tests on Mini `a5580a4` restored all seven managed configuration files, their metadata and prior pricing after an activation failure, reactivated the gateway and cleaned the failed candidate secret. A separate commit-marker durability failure left the consistent new configuration active, blocked registry startup and mutations, and was explicitly recovered to the saved configuration and price. Normal registration passed on that revision; all 20 gateway acceptance checks passed again after deploying the final Mini `aeda46e` revision.

External-provider catalog refresh preserves registry-owned models, routes and credential references while rejecting unrelated native-chain edits and ownership conflicts. Provider replacement and registry mutations share a gateway lock; a pending registry recovery guard also blocks provider replacement. Verify the private aliases again after refreshing a provider.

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

`change-EXACT` is a placeholder for that transaction, not a glob. Recovery accepts a pending journal or a guarded terminal journal, restores saved configuration and the prior owned price, reactivates the gateway, and clears the guard after recording durable completion. Both restoration paths sync parent directories after removing newly created files; a sync failure keeps recovery required. Failed first registrations release their new price ownership claim while retaining rates for recorded usage, allowing a later registration under another alias. Successfully registered and subsequently removed models retain their historical price ownership.

A failed preflight creates no candidate secret. After a confirmed rollback or explicit recovery, candidate-secret cleanup is tracked separately from file recovery. It removes a failed candidate only when no transaction needs recovery and neither managed unit references it. If Podman inspection or removal fails, the candidate can remain; retain the journal and retry the same `recover --transaction` command after correcting the runtime problem, including when the journal already says `rolled_back`. This retry rechecks references without replaying files or prices. If the runtime cannot be recovered, manual cleanup requires verification of active and pending references. This cleanup does not remove previously committed keys that saved configurations may still require. Retain backups and those keys until authenticated registry, gateway, existing aliases and accounting checks pass and the rollback copies are deliberately retired. See also [upgrades and recovery](../operate/upgrades.md).

## Withdraw the registration before retiring the backend

Stopping or retiring the backend breaks its registered model route but does not stop the RHEL gateway. Remove the model registration before withdrawing service so clients do not discover an unavailable model. Backend decommissioning itself is out of scope for this guide; handle it through your approved infrastructure process and check for retained credentials.
