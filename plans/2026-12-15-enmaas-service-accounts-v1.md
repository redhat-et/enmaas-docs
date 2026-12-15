# EnMaaS Service Accounts — v1 Design

**Status:** Draft for review  
**Scope:** Service-account support on the current EnMaaS v1 architecture  
**Audience:** EnMaaS, PriceTag, key service, Praxis, deployment owners  
**Date:** 2026-12-15

## 1. Summary

EnMaaS needs non-human principals for automation, CI/CD systems, agents, and applications. These principals need their own identity, owners, budget, model policy, cost-center attribution, keys, and usage reporting.

This design intentionally covers **v1 only**:

- API keys only.
- Autonomous service accounts only.
- Existing EnMaaS/PriceTag v1 policy, budget, and usage model.
- Stable identifiers designed so they can move to the v2 metering service later.

It deliberately does **not** include:

- Workload Identity Federation.
- OIDC login for service accounts.
- RFC 8693 token exchange.
- On-behalf-of access.
- User-owned scoped agent keys.
- Migration to the v2 metering service.
- Changes to the external model-provider credential path.

The v2 metering service is expected to be adopted later. This design avoids locking service accounts into human-only assumptions so those principals and their usage can be migrated later with minimal change.

## 2. Design principles

1. **Service accounts are first-class principals.** They are not human users and are not rows in the human directory.
2. **The key service remains the credential store.** It mints and validates keys; it does not become the policy or budget system.
3. **The metering/policy layer remains the authorization and accounting plane.** It decides which models may be used and which budget pays.
4. **Praxis remains a pass-through for identity.** It authenticates the key, forwards the identity, enforces the model policy result, and reports usage. It does not contain service-account budget logic.
5. **No human fallback.** A service account without an explicit budget or policy is denied, never treated as an ordinary human user.
6. **Reserved identity namespace.** `sa:<slug>` is reserved for service accounts and cannot be registered as a human login.
7. **Additive changes only.** Existing human keys, usage rows, and dashboards remain backward compatible.

## 3. What exists today and the gaps

### Existing v1 building blocks

The v1 policy model already has typed subjects:

- `partner_user` — human partner/SSO users.
- `group` — groups.
- `service_identity` — service identities.
- `tenant` — tenant.
- `unlinked_legacy` — legacy behavior.

These are represented in `policy_subjects` in the v1 schema. Service identities can be created with `EnsureServiceIdentity`, but that path is not yet used by the production key-to-metering flow.

The current request path is:

```text
client
  -> Praxis
  -> API-key validation
  -> entitlement/policy preflight
  -> model request
  -> usage event
  -> PriceTag
```

### Gaps blocking service accounts

| Gap | Consequence |
|---|---|
| API keys are minted and validated against a human-oriented username model | A key can resolve to a stable SA username, but the policy layer must resolve it as `service_identity`. |
| Quota and policy resolution assumes human logins and linked human logins | An `sa:*` identity must not resolve to the human default or to a person’s budget. |
| Usage has no principal metadata | Reporting cannot distinguish human and service-account traffic except by username. |
| No service-account lifecycle API | Creation, ownership, disabling, key rotation, and audit are missing. |
| No fail-closed policy for non-human identities | If the metering service is unavailable, autonomous traffic may continue when it should not. |
| No service-account dashboard/reporting views | SA spend and usage cannot be managed or attributed clearly. |
| No reserved `sa:` namespace enforcement | Human and service identities could collide. |

## 4. Goals and non-goals

### Goals

- Create, list, inspect, update, and disable service accounts.
- Assign a stable `sa:<slug>` identity and display name.
- Assign owners and a cost center.
- Bind an explicit model policy and budget to each service account.
- Mint, list, rotate, and revoke multiple API keys per service account.
- Meter usage against the service account’s policy and budget.
- Show SA usage separately from human usage.
- Exclude SAs from headcount, manager hierarchy, onboarding, and country views.
- Fail closed for service accounts when policy or budget enforcement is unavailable.
- Keep the design compatible with a later v2 migration.

### Non-goals

- WIF, OIDC, JWT validation, or federation.
- Any change to how EnMaaS authenticates humans.
- Any change to how EnMaaS authenticates to external model providers.
- Delegated access on behalf of a human.
- User-owned scoped agent keys.
- Removing or deprecating long-term API keys.
- Migrating historical usage to a new ledger.
- Rewriting the dashboard.

## 5. User-facing behavior

### 5.1 Create a service account

An administrator creates a service account with:

```text
Name:            Chai Bot
Identifier:      sa:chai-bot
Description:     Support triage automation
Owning group:    Support Engineering
Optional owners: alice@example.com, bob@example.com
Cost center:     CC-1234
Budget:          2,000 USD / month
Models:          approved support models
Status:          active
```

Rules:

- The identifier is immutable.
- The display name can change.
- At least one owner group is required.
- If explicit human owners are provided, only those users and administrators can manage the SA. If none are provided, active members of the owning group can manage it.
- The SA is disabled by an administrator. Disabling revokes its managed keys.
- The SA must resolve to an explicit budget and model policy. If either is missing, the SA is denied.

### 5.2 Mint and rotate keys

An SA owner or administrator mints multiple named keys:

```text
Key name:        ci-prod
Class:           ci
Expires:         90 days
```

```text
Key name:        nightly-batch
Class:           batch
Expires:         30 days
```

Keys are separate named credentials. Rotation is:

1. Mint `ci-prod-2`.
2. Deploy it.
3. Confirm last-used.
4. Revoke `ci-prod`.

Service-account keys remain hash-only at rest and the plaintext key is shown once.

### 5.3 Use a service account

A workload uses a normal EnMaaS API key:

```bash
curl https://api.example.com/v1/chat/completions \
  -H "Authorization: Bearer $ENMAAS_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "example-model",
    "messages": [
      {"role": "user", "content": "Summarize this support ticket."}
    ]
  }'
```

The request is treated as autonomous SA traffic. It is charged to the service account’s budget, not to a person.

### 5.4 Dashboard and reporting

- SA owners see the SAs they manage.
- Administrators see all SAs.
- SA usage is listed separately from human usage.
- Usage shows the SA display name, owning group, cost center, model, tokens, and spend.
- SA spend is excluded from headcount, manager hierarchy, country maps, and onboarding views.
- SA keys are listed separately from personal keys.

### 5.5 Leave / rotate

When a human owner leaves:

- The SA remains owned by its owner group and any remaining human owners.
- Administrators can manage it.
- If the SA has no remaining owner and no owning-group administrator, it is disabled with an audit event and alert.

## 6. Identity model

### 6.1 Stable service identity

Each service account has:

```text
principal_type: service_identity
subject_id:     <UUID>
external_id:    sa:<slug>
display_name:   Chai Bot
status:         active | disabled
tenant_id:      <tenant UUID>
```

The `external_id` is also the username used by API keys. This keeps compatibility with the existing credential path:

```text
API key validate -> username: sa:chai-bot
```

The `sa:` prefix is reserved. Human login registration and SSO provisioning must reject it.

### 6.2 Service-account metadata

A small metadata table records what the typed subject cannot express cleanly:

```sql
CREATE TABLE service_accounts (
    subject_id             UUID PRIMARY KEY REFERENCES policy_subjects(subject_id),
    tenant_id              UUID NOT NULL,
    slug                   TEXT NOT NULL,
    display_name           TEXT NOT NULL,
    description            TEXT,
    owner_group_subject_id UUID NOT NULL REFERENCES policy_subjects(subject_id),
    default_cost_center    TEXT NOT NULL,
    status                 TEXT NOT NULL DEFAULT 'active'
                           CHECK (status IN ('active', 'disabled')),
    created_by             TEXT NOT NULL,
    updated_by             TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    disabled_at            TIMESTAMPTZ,
    UNIQUE (tenant_id, slug),
    UNIQUE (tenant_id, display_name)
);

CREATE TABLE service_account_owners (
    subject_id             UUID NOT NULL REFERENCES policy_subjects(subject_id),
    user_subject_id        UUID NOT NULL REFERENCES policy_subjects(subject_id),
    added_by               TEXT NOT NULL,
    added_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subject_id, user_subject_id)
);

CREATE TABLE service_account_keys (
    subject_id             UUID NOT NULL REFERENCES policy_subjects(subject_id),
    key_id                 TEXT NOT NULL,
    key_class              TEXT NOT NULL DEFAULT 'general',
    created_by             TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at             TIMESTAMPTZ,
    PRIMARY KEY (subject_id, key_id)
);

CREATE TABLE service_account_audit (
    id                     BIGSERIAL PRIMARY KEY,
    tenant_id              UUID NOT NULL,
    subject_id             UUID,
    actor                  TEXT NOT NULL,
    action                 TEXT NOT NULL,
    detail                 JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Key material remains only in the key service. `service_account_keys` stores key IDs and classes so an administrator can rotate and revoke managed keys without relying on a username-only search.

## 7. Authorization, budget, and model policy

### 7.1 Who can manage a service account

| Action | Administrator | Explicit SA owner | Owning-group member with no explicit owners | Any group member when explicit owners exist |
|---|---|---|---|---|
| View SA | yes | yes | yes | no, scoped to owner visibility rules |
| Mint/revoke SA keys | yes | yes | yes | no |
| Change owner group | yes | no | no | no |
| Change explicit owners | yes | yes | yes | no |
| Change budget/model policy | yes | no | no | no |
| Disable SA | yes | no | no | no |

An SA cannot approve its own model policy or budget.

### 7.2 Model policy

Each service account receives a managed policy role with:

- selected exact models, and
- no inherited human defaults unless an administrator explicitly assigns more access.

The implementation can reuse the existing typed role/grant machinery rather than inventing a second model-policy engine.

If the service account has no model grants, it is denied.

### 7.3 Budget

The service account’s managed role carries its monthly budget.

Budget resolution:

```text
service_identity role budget
  -> deny if absent
```

It must not fall back to:

- a human partner role,
- the global human default,
- an owning person’s personal budget.

The owning group is the accounting and ownership boundary. A cost center is required at creation and can be changed only by an administrator.

### 7.4 Spend aggregation

Service-account usage is recorded with the SA’s username and stable subject identity. The quota path uses the service subject directly and does not aggregate across a person’s linked logins.

Until the ledger is widened, `sa:<slug>` remains a compatible username for usage records. The design should not rely on parsing the display name; it resolves the typed subject from `external_id = sa:<slug>`.

## 8. Key lifecycle

### 8.1 Key creation

Service-account key creation goes through the administrator/owner API, not the human self-service key page.

Requests are sent to the key service with:

```text
X-MaaS-Username: sa:<slug>
X-MaaS-Group:    ["service-account:<slug>"]
```

The key service stores the group as ordinary key metadata. The key service does not need to understand ownership.

The response returns the plaintext key once. PriceTag records the returned key ID in `service_account_keys`.

### 8.2 Key validation

The existing validation contract remains sufficient for the v1 MVP:

```json
{
  "valid": true,
  "username": "sa:chai-bot",
  "groups": ["service-account:chai-bot"]
}
```

The policy layer branches on the reserved `sa:` prefix and resolves:

```text
username = sa:<slug>
  -> policy_subjects.principal_type = service_identity
  -> external_id = sa:<slug>
```

No change to key cryptography is required.

### 8.3 Rotation

Rotation:

1. Mint a new named key.
2. Verify last-used on the new key.
3. Revoke the old key.
4. Keep an audit record of key and class.

The service account can have multiple concurrent keys so rotation does not require downtime.

### 8.4 Disable

Disabling a service account:

1. sets `policy_subjects.status` and `service_accounts.status` to `disabled`,
2. revokes every managed key,
3. removes model grants, or leaves them assigned but unused while the subject is disabled,
4. rejects future policy checks,
5. writes an audit event.

A short validation cache may outlive revocation. For service accounts, the cache window should be configurable and short enough for the operational requirement; deployment and validation tests must state the worst-case window.

## 9. Request path

```text
Automation client
    |
    | Authorization: Bearer sk-oai-... (service-account key)
    v
Praxis
    |
    | api_key_auth
    v
Key service
    |
    | username = sa:chai-bot
    v
Praxis identity metadata
    |
    | enmaas_policy / entitlement
    v
PriceTag v1
    |
    | resolve service_identity
    | check model policy + SA budget
    v
Model provider
    |
    v
Praxis
    |
    | usage event: user = sa:chai-bot
    v
PriceTag
    |
    | store usage, charge SA budget
    v
Dashboard / admin reports
```

No new public route is needed for ordinary inference.

## 10. Fail-closed behavior

Service accounts must not continue spending when policy enforcement is unavailable.

Required behavior:

- Missing `service_identity` subject -> deny.
- Disabled SA -> deny.
- Missing model grant -> deny.
- Missing SA budget -> deny.
- Policy service unavailable -> deny for `sa:*` principals.
- Budget/quota service unavailable -> deny for `sa:*` principals.
- Identity service unavailable -> deny.

Human behavior can remain on its existing path and is decided separately. This design does not change human fail-open/fail-closed behavior.

The gateway configuration should therefore support an explicit service-account fail-closed mode. If that is not available in the current filter, the minimal change is to deny `sa:*` identities on policy lookup failure.

## 11. Usage and reporting

### 11.1 Ledger

Each usage event records:

```json
{
  "user": "sa:chai-bot",
  "group": "service-account:chai-bot",
  "model": "example-model",
  "total_tokens": 1234
}
```

The service subject is resolved by `user`. Optional additive columns may record:

- `principal_type`,
- `principal_id`,
- `key_id`,
- `cost_center`.

These should be added if and when the usage schema is touched; they are not required for the autonomous v1 path because the typed subject can be resolved from `sa:<slug>`.

### 11.2 Dashboard

Required views:

- **Service accounts** list for owners/admins.
- SA detail: owner, cost center, budget, models, keys, last used, spend.
- SA-only usage table and summary.
- Admin view across all SAs and cost centers.

Excluded from human views:

- headcount,
- manager hierarchy,
- onboarding eligibility,
- country/region counts,
- personal quota and budget views.

### 11.3 Audit

Audit these actions with no secret material:

- SA created, updated, disabled, re-enabled,
- owners changed,
- budget or model policy changed,
- key minted, rotated, revoked,
- failed key mint,
- failed policy/budget decision.

## 12. API surface

Session-authenticated API under the existing EnMaaS dashboard/API area:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/service-accounts` | List SAs visible to the caller |
| `POST` | `/api/v1/service-accounts` | Create SA; administrator only |
| `GET` | `/api/v1/service-accounts/{id}` | SA detail |
| `PATCH` | `/api/v1/service-accounts/{id}` | Display name, description, cost center; administrator only |
| `PUT` | `/api/v1/service-accounts/{id}/owners` | Replace explicit human owners |
| `POST` | `/api/v1/service-accounts/{id}/disable` | Disable and revoke managed keys |
| `POST` | `/api/v1/service-accounts/{id}/enable` | Re-enable; administrator only |
| `GET` | `/api/v1/service-accounts/{id}/keys` | List managed keys |
| `POST` | `/api/v1/service-accounts/{id}/keys` | Mint a key |
| `DELETE` | `/api/v1/service-accounts/{id}/keys/{keyID}` | Revoke a managed key |
| `GET` | `/api/v1/service-accounts/{id}/usage` | SA-scoped usage |
| `GET` | `/api/v1/service-accounts/{id}/audit` | SA audit history |

Create body:

```json
{
  "slug": "chai-bot",
  "display_name": "Chai Bot",
  "description": "Support triage automation",
  "owner_group": "support-engineering",
  "owners": ["alice@example.com", "bob@example.com"],
  "cost_center": "CC-1234",
  "monthly_budget_usd": 2000,
  "models": ["example-model-a", "example-model-b"]
}
```

Create response:

```json
{
  "id": "0f3c2b1a-...",
  "username": "sa:chai-bot",
  "display_name": "Chai Bot",
  "status": "active",
  "owner_group": "support-engineering",
  "cost_center": "CC-1234"
}
```

Key mint response is show-once and mirrors the existing key response with the SA username.

## 13. Implementation breakdown by area

### 13.1 Metering/policy service (`pricetag-metering`)

1. Migration: `service_accounts`, `service_account_owners`, `service_account_keys`, `service_account_audit`.
2. Service subject creation with `EnsureServiceIdentity`.
3. Reserved `sa:` namespace validation in human registration/SSO sync paths.
4. Resolve `sa:*` usernames to typed `service_identity` subjects before model policy and quota checks.
5. Ensure SA subject gets an explicit managed role with selected models and monthly budget.
6. Deny when the SA has no model grant or no budget.
7. Spend aggregation for `sa:*` usernames.
8. SA lifecycle API and authorization.
9. Key mint/list/revoke through the existing key-service client.
10. Disable cascade to managed keys.
11. Dashboard and admin queries excluding SA from human views.
12. Tests for policy, quota, migration, key lifecycle, ownership, and reporting.

### 13.2 Key service (`enmaas-api`)

No change is required for the MVP if the human self-service path is not reused for SAs.

Optional compatibility changes:

- Allow/mint an SA username through an administrator path.
- Preserve the existing validate contract.
- No SA-specific cryptography.

### 13.3 Praxis

Minimal changes:

- Fail closed for `sa:*` identities on entitlement/quota lookup failure, or use the existing fail-closed switch configured only for SA principals.
- Keep existing API-key auth and metering headers unchanged.

No JWT, WIF, federation, token exchange, or new credential class is added.

### 13.4 Deployment repository

- Enable the feature flag.
- Confirm network policy for the key service and metering service.
- Set the service-account fail-closed policy.
- Update deployment and operations guides.
- Add post-deploy test for an SA inference request and denial behavior.

## 14. Compatibility and migration

- Existing human API keys keep the same format, hashing, validation, and behavior.
- Existing usage rows are unchanged.
- Existing quota policy and human budget behavior are unchanged.
- Service-account support is additive and can be rolled back by disabling the flag and revoking SA keys.
- The `sa:` namespace is reserved before enabling the feature so a later enable cannot collide with existing identities.
- The stable `external_id`, `subject_id`, owner group, and cost center are designed to map to the v2 principal model later without rewriting key ownership.

## 15. Rollout

1. Schema and reserved namespace.
2. Internal service-account API and key lifecycle.
3. Policy and budget resolution.
4. Admin UI and reporting.
5. Stage deployment with internal pilot accounts.
6. Production with the same fail-closed and audit checks.

Exit criteria:

- An administrator can create an SA with an owner group, cost center, models, and budget.
- An SA owner can mint multiple keys and revoke one without affecting the other.
- Autonomous traffic charges the SA budget.
- A disabled SA is denied.
- Missing budget or model policy denies.
- SA traffic is visible in SA reporting and absent from people metrics.

## 16. Risks and open questions

| Risk | Handling |
|---|---|
| `sa:` collision with human login | Reserve the prefix in human sync and registration before enabling |
| SA keys survive disable due to cache | Revoke managed keys and fail closed for `sa:*`; validate worst-case cache window |
| SA inherits human default budget | Explicitly deny when no SA role budget exists |
| SA appears in people metrics | Filter by `principal_type`/`sa:` prefix in human queries |
| Owning group grows without bound | Require an explicit owner group at creation; use explicit owners for narrow control |
| Multiple cost centers needed | Default cost center on the SA; per-credential cost center is a later enhancement |
| v2 migration changes policy model | Keep `service_identity` subject, stable external ID, and metadata isolated for migration |

## 17. Explicit deferrals

- WIF and OIDC.
- OIDC-based service-account login.
- RFC 8693 delegation and on-behalf-of access.
- User-owned scoped agent keys.
- Migrating to v2 metering.
- Outbound provider credentials.
- Fine-grained per-key budgets.

## 18. Review questions

1. Is an owning group required, or should an optional SA-only project/workspace also be allowed?
2. Should explicit human owners be mandatory, or is owning-group management sufficient?
3. Is `sa:<slug>` an acceptable external identity format?
4. Should model access reuse the existing managed role, or use direct SA grants?
5. What cache window is acceptable after disable?
6. Should SAs be able to create keys without an administrator, or only mint/revoke their own keys?
7. Is the cost center fixed per SA for v1, with per-key overrides deferred?
8. Which budget amount, if any, should be the default for a newly created SA?
