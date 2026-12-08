# Manage users, keys and budgets

Use an ordinary user's key for inference and a separate administrator credential for management. Provider keys stay on the server. PriceTag users, partner UUIDs, login subjects and MaaS key owners are related by backend contracts; do not assume their strings are interchangeable.

[EnMaaS CLI operations](../use/cli.md) cover service reads and partner-user lifecycle commands. The workflows below cover managed issuance and per-user budgets, which differ from direct MaaS administration and the CLI's global quota policy.

## Recommended onboarding

Give each user a short-lived **onboarding key** and let them create their own long-lived key. The administrator never handles the key the user works with every day.

```mermaid
sequenceDiagram
  participant A as Administrator
  participant U as User
  participant D as Dashboard
  A->>U: Onboarding key (about 7 days) and dashboard URL, through a secure channel
  U->>D: Sign in with the onboarding key
  U->>D: My usage → API keys: create a key named "inference"
  U->>D: Revoke the onboarding key
  A->>D: Later: check the user's active keys
```

1. Create the user and set a budget (**Administration → Users** and **User quota**, or the helper below).
2. Issue an onboarding key with a short lifetime, about a week: **Administration → User keys → Issue onboarding key**, or the helper's `--key-lifetime 7d`. Send it and the dashboard URL through an approved secure channel.
3. The user signs in, creates a key named `inference` under **My usage → API keys**, stores it in a secret manager, and revokes the onboarding key on the same page. [Keys and access](../use/keys.md#get-your-first-key) gives users these steps.
4. Later, **Check active keys** for the user. If the onboarding key is still active, either let its short lifetime expire it or revoke that one key on the host with `scripts/pricetag/maas-key revoke --subject USER --key-id ID`. **Revoke all keys** also revokes the user's new key.

The short lifetime is the safety net: an onboarding key that leaks or is never revoked stops working on its own. A dashboard session opened with it can last up to seven days; see [offboarding](#offboarding-and-scope).

## RHEL published profile

Run from the reviewed Mini checkout **on the RHEL host**:

```bash
sudo python3 scripts/pricetag/user --subject carol --name Carol \
  --monthly-usd 5 --key-lifetime 30d --output /root/pricetag-admin/carol.key
```

The helper creates/updates the login, applies the requested allowance and saves a one-time key in a private file. Use a new output path. Deliver the key through an approved protected channel; do not print it into terminal recordings or paste it into tickets. Ordinary users can then follow [key handling](../use/keys.md) and [client setup](../clients/index.md).

To change only a user's allowance:

```bash
sudo python3 scripts/pricetag/user --subject carol --monthly-usd 10 --no-key
```

Existing keys and usage are preserved by this budget-only workflow. Effective admission can lag policy changes because of caching and in-flight requests. Never test budget enforcement with the quota-exempt administrator.

### Rotation

Save a replacement before withdrawing the old credential:

```bash
sudo python3 scripts/pricetag/user --subject carol --rotate \
  --key-lifetime 30d --output /root/pricetag-admin/carol-next.key
```

Transfer the new key securely, reload client environments and restart background client servers. Confirm the replacement works and the old key is rejected. If issuance or revocation is interrupted, inspect the saved response/key state before retrying: a failed client call does not establish that the server did nothing.

### Inspect metadata

```bash
sudo python3 scripts/pricetag/maas-key list --subject carol
```

The dashboard can also show users, budgets and key status. At Mini `ad35641` the published image gives users **My usage → API keys** (`/account?tab=keys`) and managers **My team**; installations from earlier published images show only **My keys** and are not upgraded in place. A revoked key record is not the same as a deleted record; see [offboarding](#offboarding-and-scope) for what revocation does and doesn't end.

## OpenShift management API

First complete the [image compatibility gate](compatibility.md). These examples require a PriceTag build that implements the management routes. A healthy default pod does not prove those routes exist. For a deployment using another control plane or onboarding integration, use that approved interface instead.

In an **administrator workstation shell**, obtain the configured management credential through the secret-management process. For the chart's default generated Secret:

```bash
NAMESPACE=enmaas
MGMT_TOKEN=$(oc -n "$NAMESPACE" get secret enmaas-management-api \
  -o jsonpath='{.data.token}' | base64 -d)
DASHBOARD_ORIGIN=https://dashboard.example.com
umask 077
RESULTS=$(mktemp -d)
```

Custom `existingSecret` names and key mappings replace that default. Keep tracing disabled. Upsert an identity, set its USD allowance, and issue its key into protected response files:

```bash
curl --fail-with-body --silent --show-error -X PUT \
  "$DASHBOARD_ORIGIN/api/v1/management/users" \
  -H "Authorization: Bearer $MGMT_TOKEN" -H 'Content-Type: application/json' \
  -d '{"subject":"carol","name":"Carol"}' \
  -o "$RESULTS/carol-user.json"

curl --fail-with-body --silent --show-error -X PUT \
  "$DASHBOARD_ORIGIN/api/v1/management/budgets" \
  -H "Authorization: Bearer $MGMT_TOKEN" -H 'Content-Type: application/json' \
  -d '{"subject":"carol","monthly_usd":5}' \
  -o "$RESULTS/carol-budget.json"

curl --fail-with-body --silent --show-error -X POST \
  "$DASHBOARD_ORIGIN/api/v1/management/keys" \
  -H "Authorization: Bearer $MGMT_TOKEN" -H 'Content-Type: application/json' \
  -d '{"subject":"carol","name":"onboarding","expiresIn":"30d"}' \
  -o "$RESULTS/carol-key.json"
```

The last file contains a one-time credential. Distribute it securely, then retain or destroy it under your secret policy. Do not commit any response directory. Stop on failed HTTP status; reconcile before retrying a mutation. Clear `MGMT_TOKEN` when the task is finished.

## Offboarding and scope

Revoking keys and deactivating the account do different things. Do both when someone leaves:

```mermaid
flowchart TB
  S[Active user] -->|Revoke all keys| R[Keys revoked]
  S -->|Deactivate account| D[Account inactive]
  R --> R1[Old keys: 401 on inference and sign-in]
  R --> R3[Open dashboard session continues, up to 7 days]
  D --> D1[Inference and dashboard sessions denied]
  R1 & R3 & D1 --> H[Usage history stays with the identity]
```

The behavior above was observed on Mini's PriceTag profile (December 2026). Reactivating a user and issuing a new key brings back the same usage history, because usage belongs to the identity, not to a key.

For a partner-managed UUID, [CLI deactivation](../use/cli.md#partner-user-administration) requires the dedicated user-management service credential. Verify inactive state and successful revocation of every tracked key. Do not interpret a partially applied response or pending revocation as completed offboarding.

Direct `enmaas keys create` calls bypass managed tracking and need explicit key-ID revocation. At the reviewed CLI baseline `e7168bf`, optional bulk-created keys use the
partner user-key route, which records ownership for deactivation; the legacy
`--maas-*` bulk flags are deprecated and ignored. This does not enable partner
APIs on Mini's default published profile; see the [CLI endpoint matrix](../use/cli.md#minis-standalone-endpoints). Bulk revocation additionally depends on the selected MaaS implementation. Test account, key, session and team/manager scope separately before relying on the workflow for access removal.
