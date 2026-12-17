# Deploy on RHEL with Podman

This recipe follows EnMaaS Mini's **published-image PriceTag gateway profile**. Run installation commands **on a fresh RHEL 9 x86_64 host with sudo**. It runs rootless Podman under `praxis-svc`, managed by systemd/Quadlets, without Kubernetes. Use a separate model server or upstream service for inference; the gateway host does not require a GPU.

The validated test-host profile is RHEL 9.8 with 8 vCPUs, 32 GiB RAM and 150 GiB disk. Treat that as an evaluation starting point, not a capacity or availability guarantee. Have outbound HTTPS, registered package access, persistent disk, working DNS and restricted inbound administrator SSH and client HTTPS/8443 access. RHEL 10 and other architectures need their own qualification for this profile.

## 1. Review the installer

```bash
sudo dnf install -y git python3
git clone https://github.com/redhat-et/enmaas-mini.git
cd enmaas-mini
git checkout --detach ad356416fc127181139854c35070786818f05a4a
GATEWAY_HOST=gateway.example.com

sudo scripts/pricetag/install --hostname "$GATEWAY_HOST" \
  --provider openai --no-sample-users --non-interactive --plan
```

The plan does not read provider credentials, install packages, pull images or start services. Review the exact commit and its immutable image/revision pairs. A real install refuses an existing deployment; this is not an in-place upgrade command.

Helm and Mini now select the same reviewed Praxis, `enmaas-api` and
`pricetag-metering` digests for this profile, but their MaaS identity groups and
management surfaces still differ. Read [compatibility](../operate/compatibility.md)
before issuing credentials and do not substitute chart digests during a normal
installation.

## 2. Provide credentials privately

Use your secret manager to create `/root/openai.key`, owned by root and mode `0600`. Alternatively, create a private empty file and fill it using an approved editor:

```bash
sudo install -m 0600 /dev/null /root/openai.key
sudoedit /root/openai.key
```

The file must contain only the upstream provider credential. Use an ordinary gateway user key later for inference; do not distribute this file to service users.

## 3. Create the internal MaaS TLS bundle

The current published PriceTag revision rejects an unverified private HTTP MaaS
connection, so a real-mode install requires a verified internal bundle. For a
disposable host, generate one with the repository helper:

```bash
sudo scripts/remote-gateway/credentials lab-tls \
  --directory /root/maas-tls --hostname pricetag-maas \
  --alt-hostname localhost --alt-hostname 127.0.0.1
sudo mv /root/maas-tls/server-key.pem /root/maas-tls/server.key
```

The helper prints no key material and writes the bundle under `/root`. For a
shared PKI, supply a pre-issued `server.pem`, `server.key` and `ca.pem` instead.
The installer validates file ownership, permissions, certificate lifetime and
the hostname/CA chain. Do not disable verification to avoid this step.

## 4. Install the published profile

```bash
sudo scripts/pricetag/install --hostname "$GATEWAY_HOST" \
  --provider openai --openai-key-file /root/openai.key \
  --maas-tls-bundle /root/maas-tls \
  --image-mode published --no-sample-users --non-interactive --yes
```

The installer creates the administrator, configures protected secrets and TLS, starts the database/application services, and checks readiness. `--no-sample-users` avoids creating sample Alice/Bob accounts. Keep the private log path printed by the installer and inspect it before retrying a failure; redact it before sharing.

For an external provider, use the documented [provider inputs](providers.md), not a second installer run. For a mock-only evaluation on a different fresh host, use `--mode mock --image-mode published`; mock mode can create a temporary bundle under `/run` with `--maas-tls-self-signed`, and a mock run does not prove real provider connectivity.

## 5. Inspect the rootless services

```bash
sudo bash -c '
  source scripts/common/lib.sh
  as_service systemctl --user status pricetag-gateway.service \
    pricetag-maas.service pricetag-metering.service
  as_service podman ps
'
```

At this pin, Podman can show `pricetag-gateway` as `unhealthy` even while
verified HTTPS and inference work: the bundled image checks `9901/healthy`,
while this Praxis configuration serves health on port 9902. This is a known
image/healthcheck mismatch, not proof of a successful deployment. Run the
[external acceptance checks](validation.md) and track the healthcheck correction
before depending on container-health monitoring.

The local-database profile also has `pricetag-db.service`. External-database mode intentionally omits the managed local database. The source-provided `as_service` helper sets the service account's HOME, working directory and runtime bus. The units live in the systemd **user** manager, not root's ordinary `systemctl` manager. Do not run a second stack with root's separate Podman image/storage context.

## 6. Trust TLS and open the dashboard

The default installer generates a private CA and a server certificate. Copy `/etc/praxis-pricetag/ca.pem` to each approved client through a trusted channel. The CA certificate is public trust material; the server private key must stay on the host. Verify its origin before trusting it.

From a **workstation Bash shell** with approved SSH/sudo access, select the
administrator login and identity. Enter the appropriate key path (the generated `SSH_KEY` path on AWS), or
leave it blank for SSH defaults:

```bash
RHEL_HOST=ec2-user@gateway.example.com
read -r -p 'SSH private-key path (Enter for SSH defaults): ' SSH_KEY
SSH_OPTS=(-o ForwardAgent=no)
if [[ -n "$SSH_KEY" ]]; then SSH_OPTS+=(-i "$SSH_KEY" -o IdentitiesOnly=yes); fi
CLIENT_DIR="$HOME/.config/enmaas"
(
  set -e
  umask 077
  mkdir -p "$CLIENT_DIR"
  CA_TMP=$(mktemp "$CLIENT_DIR/.ca.XXXXXX")
  trap 'rm -f -- "$CA_TMP"' EXIT
  ssh -t "${SSH_OPTS[@]}" "$RHEL_HOST" \
    'sudo install -m 0644 /etc/praxis-pricetag/ca.pem "$HOME/enmaas-public-ca.pem"'
  scp "${SSH_OPTS[@]}" "$RHEL_HOST:enmaas-public-ca.pem" "$CA_TMP"
  openssl x509 -in "$CA_TMP" -noout
  mv -- "$CA_TMP" "$CLIENT_DIR/ca.pem"
  ssh "${SSH_OPTS[@]}" "$RHEL_HOST" 'rm -f -- "$HOME/enmaas-public-ca.pem"'
  curl --fail --silent --show-error --cacert "$CLIENT_DIR/ca.pem" \
    https://gateway.example.com:8443/login -o /dev/null
)
```

The interactive SSH command supports password-required sudo and stages only a
public certificate. Stop on any transfer, certificate or HTTPS error.

Open `https://gateway.example.com:8443/login` after installing the CA into the browser's trust store. Do not disable certificate verification.

### Sign in as administrator

The administrator signs in with one credential, not a username and password.
The installer writes it to `/root/pricetag-admin/admin.key` on the host: root
owned, mode `0600`, value prefixed `sk-oai-`.

1. In the same workstation shell, copy the key next to the CA:

   ```bash
   (
     set -e
     ssh "${SSH_OPTS[@]}" "$RHEL_HOST" \
       'sudo cat /root/pricetag-admin/admin.key' > "$CLIENT_DIR/admin.key"
     test -s "$CLIENT_DIR/admin.key"
   )
   chmod 600 "$CLIENT_DIR/admin.key"
   ```

2. Open `https://gateway.example.com:8443/login`. The page has a single form:
   a password field labelled **API Key**. Paste the key and choose **Sign In**.
   There is no username field and no default password.

3. Confirm the browser lands on `/dashboard`. `/admin` opens the MaaS Admin
   Console with partner users, budgets, prices and policies. The session is tied
   to the pasted key, so clearing the site's cookies signs the administrator out.

The key can also be read directly on the host with
`sudo cat /root/pricetag-admin/admin.key`. Do not use it as an inference
credential: the inference route accepts it and books the spend to `admin`, so
the gateway does not block accidental use, and only an ordinary user key from
the next step belongs in model clients. For scripted management, use
`scripts/pricetag/api`, which performs the browser login for you; a hand-written
`curl` POST to `/login` fails with `same-origin request required` unless it sets
`Origin` and `Referer` to the gateway origin.

For supplied certificates and SAN requirements, read [TLS and networking](tls-networking.md). The installer does not acquire public certificates.

## 7. Create an ordinary user and verify

Back **on the RHEL host**, from the reviewed checkout:

```bash
sudo python3 scripts/pricetag/user --subject carol --name Carol \
  --monthly-usd 5 --key-lifetime 30d --output /root/pricetag-admin/carol.key
```

Transfer the one-time key to Carol through an approved protected channel. Continue with [user operations](../operate/users-budgets.md), [client setup](../clients/index.md) and [deployment validation](validation.md). Use the HTTPS origin including `:8443` and configure the private CA in clients that need it.

For [external databases](../quickstarts/remote-gateway-pricetag/external-database.md),
prepare the additional database/TLS inputs before a fresh installation.
[OIDC has no qualified installation path at this baseline](../quickstarts/remote-gateway-pricetag/external-auth.md#browser-sign-in-with-oidc);
retain API-key browser login.
