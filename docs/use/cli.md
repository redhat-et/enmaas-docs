# Use the EnMaaS CLI

The `enmaas` CLI inspects service health and model catalogs and provides key, user, usage and quota operations. It is separate from coding clients such as Codex CLI. Its commands speak to different services with different credentials; there is no single administrator token that belongs in every command.

## Install a reviewed build

Run on a **workstation** with Git, Make and a Go toolchain compatible with the repository's `go.mod`:

```bash
git clone https://github.com/redhat-et/enmaas-cli.git
cd enmaas-cli
git checkout --detach 488e3115ef16cda777a805227c2baaa155fec703
make test-all
go vet ./...
mkdir -p "$HOME/.local/bin"
install -m 0755 dist/enmaas "$HOME/.local/bin/enmaas"
export PATH="$HOME/.local/bin:$PATH"
enmaas --version
enmaas --help
```

This is a source build at the reviewed baseline, not a claim of a signed release. The repository also supports locally built Linux AMD64/ARM64 candidates. Review your release/artifact policy before distributing binaries. Do not use a remote `go install` path that disagrees with the repository's module path.

## Choose the endpoint and credential

`--server` is an **origin**, not the `/v1` client base URL used by coding clients. For example, use `https://api.example.com`, not `https://api.example.com/v1`.

| Operation | `--server` target | Authentication |
| --- | --- | --- |
| `health`, `ready` | PriceTag service endpoint where these paths are exposed | No bearer sent |
| `models gateway` | Explicit HTTPS Praxis origin | Recipient inference key in `--key-file` |
| `models public` | Gateway with a public catalog, such as the Mini profile | No credential sent |
| `models list` | PriceTag model-catalog endpoint, if implemented | Dedicated model-catalog service bearer |
| `keys create/list/get/revoke/config` | Approved private MaaS interface | Trusted caller identity headers; not a gateway inference bearer |
| `keys validate` | Approved internal MaaS validation endpoint | Complete key read through `--key-file` and sent in the request body |
| `users create/list/deactivate/reactivate` | PriceTag partner user endpoint | User-management service bearer |
| `users provision` | PriceTag management endpoint where enabled | Management operator bearer |
| `usage user/report`, `policy decide` | Relevant PriceTag partner/internal endpoint | Credential for that specific service API |
| `quota me/get/set` | PriceTag management origin | Complete caller API key exchanged for a browser session; get/set need administrator authorization |

Use only endpoints your administrator has approved. Trusted MaaS identity headers are not suitable as authentication on an otherwise public interface. PriceTag's bearer API, browser session, native user key and provider key are not interchangeable.

## Discover gateway models

Save your ordinary inference key in an owner-only file supplied through the approved onboarding process:

```bash
KEY_FILE="$HOME/.config/enmaas/user.key"
chmod 600 "$KEY_FILE"
enmaas --server https://api.example.com \
  models gateway --key-file "$KEY_FILE" --json
```

This command requires an explicit HTTPS origin and a regular key file, rejects redirects, and sends only the supplied recipient credential. Do not add `--token`. The catalog can omit supported hosted models and does not establish inference entitlement. Follow it with the [connection smoke test](quickstart.md).

For a Mini gateway with a public generated catalog:

```bash
enmaas --server https://gateway.example.com:8443 \
  --ca-file "$HOME/.config/enmaas/ca.pem" models public --json
```

The public catalog describes configuration; it is not a test of key validity. `models list` is a different PriceTag route and can be unavailable in standalone deployments.

## Register a self-hosted backend (source candidate)

The new `models register`, `models registered` and `models unregister` commands target the RHEL local operator registry, using its dedicated root operator bearer through an SSH tunnel. They require a newer reviewed build than the baseline above. Follow the [self-hosted model guide](../deploy/self-hosted-models.md#cli) for flags, protected token loading, accounting rates and reconciliation after an unconfirmed mutation. These commands register an already serving backend; they do not download weights or provision GPUs. See [source qualification](../operate/compatibility.md#self-hosted-gpu-registration) before selecting a build.

## Use a private CA and management origin

`--ca-file` supplements system trust; it does not disable certificate verification. The corresponding environment variable is `ENMAAS_CA_FILE`.

```bash
export ENMAAS_CA_FILE="$HOME/.config/enmaas/ca.pem"
export ENMAAS_SERVER='https://gateway.example.com:8443'
```

Quota session requests default to the server origin. When a tunnel or reverse proxy requires a different approved browser origin, supply `--origin https://dashboard.example.com` or `ENMAAS_ORIGIN`. Do not put paths or credentials in that origin.

## Read your quota

With an ordinary-user key already loaded privately as `ENMAAS_KEY`:

```bash
ENMAAS_TOKEN="$ENMAAS_KEY" enmaas --server https://dashboard.example.com \
  quota me --json
```

An administrator can use `quota get`. `quota set --monthly-usd …` changes the **global default policy**, not one person's override. Use [per-user budget management](../operate/users-budgets.md) for individual allowances. Optional token-quota fields and writes depend on the backend revision; missing confirmation is an error, not proof that a write was rolled back.

## Partner user administration

In an **operator shell**, load the dedicated partner user-management bearer into `ENMAAS_TOKEN` through protected storage. It is not the ordinary `ENMAAS_KEY`:

```bash
export ENMAAS_SERVER='https://dashboard.example.com'
enmaas users list --limit 50 --offset 0 --json
enmaas users create --email carol@example.com \
  --first-name Carol --last-name Example --json
```

Record the returned UUID before lifecycle operations. After approval to disable that account:

```bash
USER_ID='replace-with-the-returned-user-uuid'
enmaas users deactivate "$USER_ID" --json
```

A successful deactivation response must confirm the requested user and inactive state without pending key revocation. If the CLI reports an unconfirmed or partially applied change, inspect both account state and tracked keys before retrying. Re-enabling an account does not revive revoked keys. See [offboarding validation](../deploy/validation.md).

!!! warning "Bulk-key behavior depends on the CLI revision"

    At the documented `488e311` baseline, `users bulk-create --create-keys` mints keys under the direct MaaS operator identity, not under each new user. Do not use that path for recipient onboarding. [CLI PR #3](https://github.com/redhat-et/enmaas-cli/pull/3) changes it to the tracked per-user partner key endpoint; that fix is still a PR at this documentation review. Confirm the merged revision and backend revocation behavior before relying on it. User-only bulk creation is a separate operation; generated one-time key values are not a credential-delivery mechanism.

## Direct MaaS key operations

These are **trusted operator actions**. For the RHEL profile, run on the host against its loopback key service, using an identity/group approved for that backend:

```bash
enmaas --server http://127.0.0.1:18086 \
  --username carol --groups system:authenticated \
  keys list --filter-username carol --json
```

`keys get KEY_ID` reads metadata; `keys revoke KEY_ID` revokes the exact ID. They require the same approved identity/tenant context and reject redirects. Directly created keys bypass PriceTag's managed tracking: retain the ID and explicitly plan revocation. Use the [managed user/key workflow](../operate/users-budgets.md) for normal onboarding.

If direct issuance is required, save the JSON containing its one-time secret into a new private directory:

```bash
umask 077
KEY_RESULTS=$(mktemp -d)
enmaas --server http://127.0.0.1:18086 \
  --username carol --groups system:authenticated \
  keys create --name short-lived-evaluation --expires-in 1h --json \
  > "$KEY_RESULTS/key-result.json"
```

Keep this file out of logs and Git. A lost connection or output failure can leave a key created but undelivered. Reconcile its name and ID, revoke an unrecoverable key, and only then issue a replacement. Do not blindly repeat issuance.

## Automation and help

Use `--json` for machine-readable stdout and check exit status before parsing it. Warnings and reconciliation errors belong on stderr. Avoid `set -x` and Go HTTP/2 diagnostic tracing in credentialed processes. Inspect help for the installed revision:

```bash
enmaas users --help
enmaas keys create --help
enmaas models gateway --help
enmaas completion bash
```

Persistent settings also support `ENMAAS_SERVER`, `ENMAAS_TOKEN`, `ENMAAS_USERNAME`, `ENMAAS_GROUPS`, `ENMAAS_TENANT`, `ENMAAS_TIMEOUT`, `ENMAAS_ORIGIN` and `ENMAAS_CA_FILE`. Explicit flags override environment values. Clear administrative credentials before switching back to an ordinary inference task.

The [upstream CLI reference](https://github.com/redhat-et/enmaas-cli/blob/488e3115ef16cda777a805227c2baaa155fec703/docs/cli-reference.md) documents the complete command/flag contract at this baseline. Live OpenShift CLI tests require explicit target verification and mutation approval; ordinary `make test-all` does not deploy or run them.
