# Use the EnMaaS CLI

The `enmaas` CLI inspects service health and model catalogs and provides key,
usage and quota operations. It is separate from coding clients such as Codex
CLI. Its commands speak to different services with different credentials; there
is no single administrator token that belongs in every command.

## Install a reviewed build

Run on a **workstation** with Git, Make and a Go toolchain compatible with the
repository's `go.mod`:

```bash
git clone https://github.com/redhat-et/enmaas-cli.git
cd enmaas-cli
git checkout --detach e7168bf3fc48f2e7e8740528acf9a715b48d871e
make test-all
go vet ./...
mkdir -p "$HOME/.local/bin"
install -m 0755 dist/enmaas "$HOME/.local/bin/enmaas"
export PATH="$HOME/.local/bin:$PATH"
enmaas --version
enmaas --help
```

This is a source build at the reviewed baseline, not a claim of a signed
release. The repository also supports locally built Linux AMD64/ARM64
candidates. Review your release/artifact policy before distributing binaries. Do
not use a remote `go install` path that disagrees with the repository's module
path. The full flag contract is the
[upstream CLI reference](https://github.com/redhat-et/enmaas-cli/blob/e7168bf3fc48f2e7e8740528acf9a715b48d871e/docs/cli-reference.md).

## Choose the endpoint and credential

`--server` is an **origin or base path**, not the `/v1` client base URL used by
coding clients. For example, use `https://api.example.com`, not
`https://api.example.com/v1`. User information, query strings and fragments are
rejected.

| Operation | `--server` target | Authentication |
| --- | --- | --- |
| `health`, `ready` | PriceTag metering endpoint that serves these paths | No bearer sent |
| `models gateway` | Explicit HTTPS Praxis origin | Recipient inference key in `--key-file` |
| `models public` | Gateway with a public catalog, such as the Mini profile | No credential sent |
| `models list` | PriceTag model-catalog endpoint, where enabled | Dedicated model-catalog bearer |
| `keys create/list/get/revoke/config` | Approved private MaaS interface | Trusted caller identity headers; not a gateway inference bearer |
| `keys validate` | Approved internal MaaS validation endpoint | Complete key read through `--key-file`, sent in the request body |
| `users create/list/bulk-create/deactivate/reactivate` | PriceTag partner user endpoint | Partner user-management bearer |
| `users provision` | PriceTag management endpoint where enabled | Management operator bearer |
| `usage user/report` | PriceTag partner usage endpoint | Partner or service bearer accepted by that deployment |
| `policy decide` | PriceTag policy endpoint | Policy-service bearer; the decision can write an audit record |
| `quota me/get/set` | PriceTag management origin | Complete caller API key exchanged for a browser session; get/set need administrator authorization |

Use only endpoints your administrator has approved. Trusted MaaS identity
headers are not suitable as authentication on an otherwise public interface.
PriceTag's bearer API, browser session, native user key and provider key are not
interchangeable.

`users bulk-create --create-keys` now mints each key through the partner
user-key route (`/api/v1/users/{user_id}/keys`) so the server records ownership,
groups and expiry for later deactivation. The legacy `--maas-*` flags are
deprecated and ignored. Generated key values are still one-time secrets: deliver
them through a protected channel, never through logs or tickets.

## Mini's standalone endpoints

The published Mini profile does not expose every service on the public gateway
port. On the validated profile:

| Service | Address | Notes |
| --- | --- | --- |
| Praxis gateway and dashboard | `https://gateway.example.com:8443` | Public listener; uses the deployment CA |
| MaaS key service | `127.0.0.1:18086` on the host | HTTPS only, with `/etc/praxis-pricetag/maas-ca/ca.pem` |
| PriceTag metering | `127.0.0.1:18087` on the host | HTTP; health/ready and partner routes |

In a workstation Bash shell, set the administrator login and SSH identity.
If continuing the AWS launch shell, keep its `RHEL_HOST` and `SSH_KEY`. Otherwise:

```bash
read -r -p 'RHEL administrator login (user@host): ' RHEL_HOST
read -r -p 'SSH private-key path (Enter for SSH defaults): ' SSH_KEY
```

Create options used for both transfer and tunneling:

```bash
SSH_OPTS=(-o ForwardAgent=no)
if [[ -n "$SSH_KEY" ]]; then SSH_OPTS+=(-i "$SSH_KEY" -o IdentitiesOnly=yes); fi
```

Copy the public MaaS CA first. This pattern supports password-required sudo:
an interactive SSH session stages only the public certificate, then SCP retrieves
it without mixing a sudo prompt into the PEM. For the gateway CA instead, change
`CA_SOURCE` to `/etc/praxis-pricetag/ca.pem` and choose its local destination.

```bash
(
  set -e
  umask 077
  CLIENT_DIR="$HOME/.config/enmaas"
  mkdir -p "$CLIENT_DIR"
  CA_SOURCE=/etc/praxis-pricetag/maas-ca/ca.pem
  CA_TMP=$(mktemp "$CLIENT_DIR/.maas-ca.XXXXXX")
  trap 'rm -f -- "$CA_TMP"' EXIT
  ssh -t "${SSH_OPTS[@]}" "$RHEL_HOST" \
    "sudo install -m 0644 '$CA_SOURCE' \"\$HOME/enmaas-public-ca.pem\""
  scp "${SSH_OPTS[@]}" "$RHEL_HOST:enmaas-public-ca.pem" "$CA_TMP"
  openssl x509 -in "$CA_TMP" -noout
  mv -- "$CA_TMP" "$CLIENT_DIR/maas-ca.pem"
  ssh "${SSH_OPTS[@]}" "$RHEL_HOST" 'rm -f -- "$HOME/enmaas-public-ca.pem"'
)
```

Stop on any transfer or certificate error. Only a successfully parsed CA replaces
the destination. In a **second workstation terminal**, restore the same login/key
and options, then keep this tunnel running while using loopback service commands:

```bash
ssh "${SSH_OPTS[@]}" -N -L 18086:127.0.0.1:18086 \
  -L 18087:127.0.0.1:18087 "$RHEL_HOST"
```

The validated standalone MaaS context is
`--tenant models-as-a-service --groups system:authenticated`. A plain-HTTP
request to the HTTPS service fails with
`400 Client sent an HTTP request to an HTTPS server`; use `https://` and the MaaS
CA.

!!! warning "Not every command is enabled on every profile"

    On the validated Mini published profile, `users`, `usage user`,
    `usage report` and `models list` return
    `503 partner API authentication is not configured`. `policy decide` returns
    `401 unauthorized` with the management secret because the profile does not
    expose a policy-service bearer. Treat those as configuration gaps to resolve
    with the deployment owner, not as transient errors to retry.

## Discover gateway models

Save your ordinary inference key in an owner-only file supplied through the
approved onboarding process:

```bash
KEY_FILE="$HOME/.config/enmaas/user.key"
chmod 600 "$KEY_FILE"
enmaas --server https://api.example.com \
  models gateway --key-file "$KEY_FILE" --json
```

This command requires an explicit HTTPS origin and a regular key file, rejects
redirects, and sends only the supplied recipient credential. Do not add
`--token`. The catalog can omit supported hosted models and does not establish
inference entitlement. Follow it with the [connection smoke test](quickstart.md).

For a Mini gateway with a public generated catalog:

```bash
enmaas --server https://gateway.example.com:8443 \
  --ca-file "$HOME/.config/enmaas/ca.pem" models public --json
```

The public catalog describes configuration; it is not a test of key validity.
`models list` is a different PriceTag route and was unavailable in the validated
standalone profile.

## Register a self-hosted backend (source candidate)

The new `models register`, `models registered` and `models unregister` commands target the RHEL local operator registry, using its dedicated root operator bearer through an SSH tunnel. They require a newer reviewed build than the baseline above. Follow the [self-hosted model guide](../deploy/self-hosted-models.md#cli) for flags, protected token loading, accounting rates and reconciliation after an unconfirmed mutation. These commands register an already serving backend; they do not download weights or provision GPUs. See [source qualification](../operate/compatibility.md#self-hosted-gpu-registration) before selecting a build.

## Use a private CA and management origin

`--ca-file` supplements system trust; it does not disable certificate
verification. The corresponding environment variable is `ENMAAS_CA_FILE`.

```bash
export ENMAAS_CA_FILE="$HOME/.config/enmaas/ca.pem"
export ENMAAS_SERVER='https://gateway.example.com:8443'
```

Quota session requests default to the server origin. When a tunnel or reverse
proxy requires a different approved browser origin, supply
`--origin https://dashboard.example.com` or `ENMAAS_ORIGIN`. Do not put paths or
credentials in that origin. On the Mini profile the dashboard origin is the
gateway origin, including `:8443`.

## Read your quota

With an ordinary-user key already loaded privately as `ENMAAS_KEY`:

```bash
ENMAAS_TOKEN="$ENMAAS_KEY" enmaas --server https://dashboard.example.com \
  --ca-file "$ENMAAS_CA_FILE" --origin https://dashboard.example.com \
  quota me --json
```

An administrator can use `quota get`. `quota set --monthly-usd …` changes the
**global default policy**, not one person's override. Use
[per-user budget management](../operate/users-budgets.md) for individual
allowances. Optional token-quota fields and writes depend on the backend
revision; missing confirmation is an error, not proof that a write was rolled
back.

The validated profile returns per-user fields including `limit_usd`,
`spent_usd`, `token_limit`, `over_limit_models`, `month` and
`denials_this_month`. Treat model IDs in `over_limit_models` as catalog
references, not as proof that those models are enabled.

The `admin` key on the standalone profile reported `exempt:false,
enforced:true` from `quota me`. Do not assume the quota view mirrors any
admission-time exemption.

## Partner user administration

In an **operator shell**, load the dedicated partner user-management bearer into
`ENMAAS_TOKEN` through protected storage. It is not the ordinary `ENMAAS_KEY`:

```bash
export ENMAAS_SERVER='https://dashboard.example.com'
enmaas users list --limit 50 --offset 0 --json
enmaas users create --email carol@example.com \
  --first-name Carol --last-name Example --json
```

Record the returned UUID before lifecycle operations. After approval to disable
that account:

```bash
USER_ID='replace-with-the-returned-user-uuid'
enmaas users deactivate "$USER_ID" --json
```

A successful deactivation response must confirm the requested user and inactive
state without pending key revocation. If the CLI reports an unconfirmed or
partially applied change, inspect both account state and tracked keys before
retrying. Re-enabling an account does not revive revoked keys. See
[offboarding validation](../deploy/validation.md).

Bulk creation with `--create-keys` is now per-user tracked, but revocation and
offboarding still depend on the backend revision. Confirm that a deactivation
revokes the recipient's tracked keys before treating the workflow as complete.

## Direct MaaS key operations

These are **trusted operator actions**. For the Mini profile, use the tunnel,
HTTPS and MaaS CA from above, with the identity/group the backend accepts:

```bash
M=(--server https://127.0.0.1:18086 --ca-file "$HOME/.config/enmaas/maas-ca.pem"
   --username carol --groups system:authenticated --tenant models-as-a-service)

enmaas "${M[@]}" keys config --json
enmaas "${M[@]}" keys list --filter-username carol --json
```

The validated profile reported a 90-day maximum expiration and a one-hour
maximum for `--ephemeral`. `keys get KEY_ID` reads metadata; `keys revoke KEY_ID`
revokes the exact ID. They require the same identity/tenant context and reject
redirects. Directly created keys bypass PriceTag's managed tracking: retain the
ID and explicitly plan revocation. Use the
[managed user/key workflow](../operate/users-budgets.md) for normal onboarding.

If direct issuance is required, save the JSON containing its one-time secret
into a new private directory:

```bash
umask 077
KEY_RESULTS=$(mktemp -d)
enmaas "${M[@]}" keys create --name short-lived-evaluation --expires-in 1h --json \
  > "$KEY_RESULTS/key-result.json"
```

Keep this file out of logs and Git. A lost connection or output failure can
leave a key created but undelivered. Reconcile its name and ID, revoke an
unrecoverable key, and only then issue a replacement.

The CLI can report `key creation outcome could not be confirmed` for a
deterministic server-side `400`, including an expiry above the maximum. Always
list keys before retrying; the validated rejected write did not create a key.

To verify a key without using it for inference:

```bash
enmaas --server https://127.0.0.1:18086 \
  --ca-file "$HOME/.config/enmaas/maas-ca.pem" \
  keys validate --key-file "$KEY_FILE" --json
```

## Automation and help

Use `--json` for machine-readable stdout and check exit status before parsing it.
Warnings and reconciliation errors belong on stderr. Avoid `set -x` and Go
HTTP/2 diagnostic tracing in credentialed processes. Inspect help for the
installed revision:

```bash
enmaas users --help
enmaas keys create --help
enmaas models gateway --help
enmaas completion bash
```

Persistent settings also support `ENMAAS_SERVER`, `ENMAAS_TOKEN`,
`ENMAAS_USERNAME`, `ENMAAS_GROUPS`, `ENMAAS_TENANT`, `ENMAAS_TIMEOUT`,
`ENMAAS_ORIGIN` and `ENMAAS_CA_FILE`. Explicit flags override environment
values. Invalid, zero or negative environment durations are rejected before any
request. Clear administrative credentials before switching back to an ordinary
inference task.

`--color` is accepted and validated, but human color output is not yet
implemented; parse `--json` instead of scraping output.

Live OpenShift CLI tests require explicit target verification and mutation
approval; ordinary `make test-all` does not deploy or run them. The repository
also contains an opt-in kind-based integration smoke test described in its
testing guide.
