# EnMaaS Service Accounts + WIF — Detailed Implementation Plan

**Status:** Draft for review  
**Work items:** Internal EnMaaS backlog: service accounts, WIF, and multiple keys  
**Areas:** PriceTag metering, EnMaaS key service, Praxis gateway, and EnMaaS deployment  
**Author:** EnMaaS team  
**Date:** 2026-12-09

**Recent inputs that affect this plan (2026-12-09)**

- Review feedback confirmed that PPE `assertions:` is a supported wire contract, not a workaround: it removes every targeted client header before injection, supports `on_missing: deny`, and can project `subject.*`, `claim.*`, and `metadata.*` (fetched by PPE) into trusted request headers. This makes Route B (assertions) a viable pilot and possibly production route, with two proofs: `enmaas_policy` must consume the asserted headers, and security must accept the unsigned-header trust boundary.
- Client token acquisition is a real gap: not all coding agents support OIDC. OpenShell and Agent Substrate can mint/inject JWTs; the OpenShell + Praxis spike is tracked at `praxis-proxy/ai#172`. We should integrate with that work instead of building a parallel proxy.
- The corporate SSO/OIDC provider's WIF support is **not yet validated**. This is a Phase 0/3 prerequisite with IAM.
- **Inbound client WIF** (this plan) is separate from **outbound provider WIF** (AWS SigV4 → IAM OIDC, GCP/Azure/OpenAI). Outbound is a separate workstream; do not bundle it here.
- The WIF path may bypass the key service for credentials, but it does **not** bypass the EnMaaS principal model. Keys remain the credential path for clients that need them.
- A parallel track is adopting the new `ai-metering-service` v2 (Budget Units, BudgetPolicies, subjects) into EnMaaS. v2 already models users, groups, and organizations as policy subjects, but it does not model WIF, dual identity, or EnMaaS service-account ownership yet. This plan must not assume PriceTag v1 is the permanent metering target.

---

## 1. Executive summary

EnMaaS needs non-human identities that can call inference without a personal SSO account, with their own owners, model grants, cost center, and budget, plus secretless authentication for workloads.

The plan has two interlocking parts:

1. **Service accounts** — first-class `service_identity` principals in PriceTag’s existing typed subject model, with bindings, owners, budgets, model grants, and reporting.
2. **WIF** — Praxis verifies a short-lived OIDC token from an external IdP, resolves it to a registered EnMaaS binding, and passes the verified identity to PriceTag for policy, quota, and attribution.

The key principle:

> WIF authenticates the workload. The EnMaaS principal model decides what it may do, who pays, who owns it, and how its activity is reported.

EnMaaS remains a relying party. It does not become an IdP. It never auto-provisions a principal from a token.

### What changes, in one line per repo

| Repo | Change |
|---|---|
| `pricetag-metering` | Add service principals, bindings, owners, group/SA budgets, dual-identity attribution, SA reporting |
| `enmaas-api` | Add principal/scopes/purpose metadata to keys and the validate response |
| `praxis-ai` | Wire existing PPE JWT identity into the EnMaaS pipeline and propagate the dual-identity contract |
| `EnMaaS-opps` | Configure issuers, JWKS egress, build/FIPS choice, flags, and rollout |

The PriceTag changes below assume the current v1 metering service. If `ai-metering-service` v2 becomes the target, the principal/budget/usage work moves to v2’s subject and BudgetPolicy model; the architecture and identity contract stay the same.

---

## 2. Scope

### In scope

- Service-account principals and workload bindings.
- Multiple API keys per service account, with key classes and rotation.
- Scoped API keys for user-owned agents.
- WIF for GitHub Actions, GitLab CI, Kubernetes service accounts, and generic OIDC issuers.
- Owner model, cost center, model grants, and group/SA budgets.
- Dual-identity attribution: actor, on-behalf-of, effective subject.
- Dashboard/admin views and reporting separation.
- Fail-closed behavior for non-human identities.
- Deployment, observability, and rollback.
- Client token acquisition/integration: OpenShell/Agent Substrate injection, credential helper, or egress proxy for clients that cannot present OIDC directly.

### Out of scope

- EnMaaS becoming an IdP.
- Replacing the key service.
- Removing long-term API keys.
- Outbound provider WIF (AWS/GCP/Azure/OpenAI credentials used *by* EnMaaS). This is a separate workstream; the AWS SigV4 → IAM OIDC federation point belongs there.
- Human SSO changes.
- RFC 8693 on-behalf-of before the corporate IdP confirms the token profile.
- A general SCIM implementation.
- Multi-tenant expansion beyond the current single default tenant.

---

## 3. Use cases

Each use case is written so it can become a test.

### UC-1 — Human legacy key (no behavior change)

**Actor:** existing user with an `sk-oai-*` key.  
**Flow:** the client sends the key; `enmaas-api` validates it; Praxis meters under the human username.  
**Acceptance:** no change to request, response, dashboard, or usage for existing keys. `credential_type=api_key`, `principal_type=human`.

---

### UC-2 — User creates a scoped agent key

**Actor:** Alice, using the dashboard.  
**Flow:**

1. Alice opens **Account → Keys → Create key**.
2. Chooses purpose **Personal agent**.
3. Selects endpoints (`Chat`) and models (two coding models).
4. Sets expiry (for example, 30 days).
5. Creates the key.
6. The key shows its scopes and last-used time.

**Acceptance:**

- The key is `credential_type=scoped_key`, `principal_id=Alice`.
- Request to an allowed model succeeds.
- Request to a model outside the key scope returns `403`.
- Request to a model outside Alice’s policy also returns `403`, even if the scope lists it.
- Revoking the key stops the agent within the revocation target.

---

### UC-3 — Autonomous service account with an API key

**Actor:** Support Engineering admin.  
**Flow:**

1. Admin creates service account **Chai Bot** with owner group **Support Engineering**, cost center **CC-1234**, budget **$2,000/month**, and approved models.
2. Admin adds Alice and Bob as owners.
3. Alice mints keys `ci-prod` and `batch` with different classes.
4. The bot calls EnMaaS with a key.
5. Usage is charged to the owning group/SA, not to Alice.

**Acceptance:**

- The SA appears in the SA view, not in headcount/manager/country views.
- Alice can rotate keys without Bob.
- Disabling the SA revokes keys and rejects new requests.
- The SA never falls back to a human `$600` budget.
- Missing budget denies with `service_account_budget_missing`.

---

### UC-4 — GitHub Actions WIF (autonomous)

**Actor:** release workflow in `example-org/example-repo`.  
**Flow:**

1. Workflow requests a GitHub OIDC token with `aud=enmaas`.
2. Sends it as `Authorization: Bearer <JWT>`.
3. Praxis verifies issuer, audience, signature, expiry, repository, and ref.
4. Praxis resolves the registered binding to **Chai Release Bot**.
5. PriceTag applies the SA model grants and owning-group budget.
6. Usage records `credential_type=wif_jwt`, the service principal, and the group.

**Acceptance:**

- No secret in the workflow.
- Wrong repository/ref, wrong audience, expired token, unknown issuer, and unknown binding are rejected.
- Binding disable stops traffic within the target.
- The JWT never reaches the model provider.

---

### UC-5 — Kubernetes CronJob WIF (autonomous)

**Actor:** nightly triage CronJob using a projected service-account token.  
**Flow:** same as UC-4, with `iss=https://kubernetes.default.svc`, `sub=system:serviceaccount:support-triage:enmaas-triage`, `aud=enmaas`.  
**Acceptance:** same as UC-4; the workload has no long-lived secret; disabling the binding stops the job.

---

### UC-6 — Shared agent on behalf of a user (phase 6)

**Actor:** shared support agent acting for Alice.  
**Flow:**

1. The agent obtains Alice’s user token and exchanges it at the IdP for an EnMaaS-audience token with `sub=Alice` and `act=shared-support-agent`.
2. Praxis verifies both identities.
3. PriceTag charges Alice and records the service account as actor.
4. Unverified delegation is rejected.

**Acceptance:**

- Alice sees the spend; the service account appears in the SA/audit view.
- A verified user without a partner record is rejected, not switched to group billing.
- The IdP capability is confirmed before this phase starts.

---

### UC-7 — Owner leaves / key rotation

**Actor:** Alice leaves the team.  
**Flow:** admin removes Alice as owner; Bob rotates the SA keys; the old key is revoked after overlap.  
**Acceptance:** removing the last owner blocks or disables the SA with an alert; rotation does not require the original creator; audit records every action.

---

### UC-8 — Policy outage / fail-closed

**Actor:** autonomous SA.  
**Flow:** PriceTag entitlement or quota lookup is unavailable.  
**Acceptance:** the request is denied for scoped keys, SAs, on-behalf-of, and unknown bindings. Human legacy behavior is decided separately and documented. The gateway does not fail open for non-human principals.

---

### UC-9 — Ambiguous credentials

**Client sends both a key and a JWT.**  
**Acceptance:** `400 credential_ambiguous`; no identity established; no usage recorded.

---

### UC-10 — Cost-center reporting

**Actor:** finance/admin.  
**Flow:** filter usage by cost center and principal type.  
**Acceptance:** autonomous SA spend is reported under the owning group/cost center, separate from human spend; SA spend is excluded from people metrics.

---

## 4. Target architecture

```text
External IdP (SSO / GitHub / GitLab / K8s / SPIFFE)
  owns lifecycle, issues short-lived tokens
        │ aud=enmaas
        ▼
Praxis gateway
  api_key_auth (key path) ──> enmaas-api validate
  PPE identity/jwt (WIF path) ─> verify + resolve binding
  enmaas_policy / external_metering
        │ actor + on_behalf_of + effective_subject + credential_type + key_id
        ▼
PriceTag
  policy_subjects (human | group | service_identity)
  service_identity_bindings
  model access roles/grants
  budgets + quota
  usage + dashboards + audit
        │
        ▼
enmaas-api
  api_keys with principal/scopes/purpose metadata
  validate response with principal + scopes + expiry
```

### Identity contract

```json
{
  "credential_type": "api_key | scoped_key | wif_jwt | exchanged_jwt",
  "actor": { "type": "human | service", "id": "..." },
  "on_behalf_of": { "type": "human", "id": "..." },
  "effective_subject": { "type": "human | service | group", "id": "..." },
  "key_id": "...",
  "scopes": ["..."],
  "tenant_id": "..."
}
```

### Who pays

| Request | actor | on_behalf_of | effective subject | Charged to |
|---|---|---|---|---|
| Human key | human | null | human | human |
| Scoped agent key | human | null | human | human |
| Autonomous SA | service | null | group/SA | group/SA |
| SA on behalf of user | service | human | human | human |

Cost center is not necessarily one attribute per principal. A user or service account can charge work to multiple budgets/cost centers. The principal stores a default; the effective cost center comes from the budget policy or credential and is recorded on the usage row.

---

## 5. Work breakdown by repository

### 5.1 PriceTag (`pricetag-metering`)

PriceTag is the largest change because it owns the principal model, policy, budgets, ledger, and UI.

#### P1. Schema and migrations

- Add service attributes to `policy_subjects`: `owner_group_id`, `owner_user_id`, `cost_center`, `organization`, `disabled_at`.
- Create `service_identity_bindings`.
- Add usage attribution columns:
  `credential_type`, `key_id`, `actor_principal_type`, `actor_principal_id`,
  `on_behalf_of_principal_id`, `effective_subject_type`, `effective_subject_id`,
  `tenant_id`, `owner_group_id`, `cost_center`.
- Add indexes for actor/effective subject/owner group/key.
- Migration tests, legacy-row defaults, idempotency.

**Files:** `internal/storage/postgres.go`, `internal/storage/model_access.go`, new `internal/storage/service_identity.go`.

#### P2. Service-principal model and bindings

- Materialize `service_identity` subjects (`EnsureServiceIdentity`).
- CRUD for service principals, owners, bindings.
- Resolve `(issuer, subject, audience, claims)` to a principal.
- Add an internal resolve endpoint for PPE `metadata.*` fetch (if Route B is chosen).
- Enforce one active binding, no wildcard subject, tenant isolation.
- Disable cascades to bindings and keys.
- Audit events.

**Files:** `internal/storage/service_identity.go`, `internal/handler/service_accounts.go`, `internal/handler/admin.go`.

#### P3. Quota and budget by effective subject

- Resolve quota by `effective_subject_id`, not only `username`.
- Use existing role budgets (`model_access_roles.monthly_usd`, `GetRoleBudgetAndCreditsUSD`).
- For `service_identity`, if no role budget → deny; never use the human default.
- Spend aggregation by effective subject/owner group.
- Group budget support (shared by SAs).
- Cache key includes tenant + effective subject + credential/scope fingerprint.
- Fail-closed behavior for SA/scoped/on-behalf-of.

**Files:** `internal/storage/quota.go`, `internal/storage/model_access.go`, `internal/handler/entitlements.go`.

#### P4. Usage ingestion and attribution

- Parse new CloudEvent fields.
- Default historical rows.
- Validate/normalize principal IDs.
- Record key ID, credential type, actor, on-behalf-of, effective subject, cost center.
- Ensure autonomous rows do not pollute human counts.

**Files:** `internal/handler/events.go`, `internal/storage/postgres.go`.

#### P5. Service-account API and dashboard

- List/create/detail/update/disable SA.
- Owners management.
- Bindings management.
- Key list/mint/revoke proxy to `enmaas-api`.
- Budget/model policy editor.
- SA usage view.
- Admin all-SA view.
- Exclude SAs from human views.

**Files:** `internal/handler/service_accounts.go`, `internal/dashboard/*`, `cmd/main.go`.

#### P6. Reporting and cost-center rollups

- SA/group/issuer/binding/key/model filters.
- Cost-center rollups.
- Rotation history.
- Last-used/stale-account views.

**Files:** `internal/handler/dashboard.go`, `internal/storage/postgres.go`, dashboard assets.

#### P7. Tests

- Unit tests for principal/binding/quota/attribution.
- Integration tests with Postgres.
- Regression tests for human flows.
- Migration/backfill tests.

**Risk:** the dashboard is the least predictable area because it needs new UI components.

---

### 5.2 enmaas-api (the EnMaaS key service)

#### E1. Schema additions

```sql
ALTER TABLE api_keys ADD COLUMN principal_type TEXT;
ALTER TABLE api_keys ADD COLUMN principal_id UUID;
ALTER TABLE api_keys ADD COLUMN credential_type TEXT NOT NULL DEFAULT 'api_key';
ALTER TABLE api_keys ADD COLUMN scopes TEXT[] NOT NULL DEFAULT '{}';
ALTER TABLE api_keys ADD COLUMN purpose TEXT;
```

- Migration `0007` (idempotent); keep existing table contract.
- Update required-column checks.

#### E2. Create/search/get contract

- Accept `principalType`, `principalId`, `credentialType`, `scopes`, `purpose` from trusted caller.
- Validate scope grammar; reject unknown scopes.
- For `scoped_key`, require at least one inference and one model scope.
- Return new fields in create/search/get.
- Preserve legacy behavior when fields are absent.

#### E3. Validate contract

- Add `credentialType`, `principalType`, `principalId`, `scopes`, `expiresAt`, `purpose` to the response.
- Keep existing fields unchanged.
- Ensure legacy keys return `api_key`/human/empty scopes.

#### E4. Tests and contract docs

- Contract tests for legacy, scoped, principal keys.
- OpenAPI/docs update.
- Backward-compatibility test with the current Praxis validator.

**Note:** do not add WIF/JWT validation here. The key service is the credential store.

---

### 5.3 Praxis (`praxis-ai`)

The range depends on the rebase/port strategy.

#### X1. Rebase or cherry-pick PPE/JWT

- Decide full rebase vs cherry-pick.
- Bring in PPE `identity/jwt`, JWKS, issuer/audience/expiry, claim mapping.
- Bring in tier-0 identity handoff (upstream PR #1981) or port it.
- Re-apply ET filters: `api_key_auth`, `enmaas_policy`, `model_access`, `model_catalog`, `identity_header_guard`.
- Regression test: key path, catalog, routing, metering, QoS, Vertex.

**Risk:** full rebase is high-risk; cherry-pick is lower risk but keeps drift.

#### X2. WIF identity path

- Configure issuer allowlist, audience `enmaas`, JWKS caching.
- Map claims to `AuthenticatedIdentity`.
- Resolve bindings to PriceTag principal:
  - static PPE policy for the pilot, or
  - `metadata.<instance>.<path>` fetched from a PriceTag binding-resolve endpoint.
- If using assertions: configure `global.assertions.request.headers` with `on_missing: deny`, target removal, and the `x-tenant-*` fields; prove `enmaas_policy` consumes them.
- If using tier-0: port/sync upstream `AuthenticatedIdentity` and read it in policy/metering.
- Reject unknown/disabled bindings.
- Reject ambiguous credentials.

#### X3. Identity propagation / event contract

- Pass `credential_type`, `key_id`, `actor`, `on_behalf_of`, `effective_subject`, `owner_group_id`, `cost_center` to `enmaas_policy` / `external_metering`.
- Extend the usage event.
- Ensure verified identity wins over client headers.

#### X4. Key path updates

- `api_key_auth` reads new validation fields.
- Metadata includes principal/scopes/credential type.
- Cache bounded by `expires_at`.
- Keep backward compatibility with old responses.

#### X5. Fail-closed and cache/revocation

- Deny for scoped/SA/on-behalf-of when policy/quota unavailable.
- JWT cache never outlives `exp`.
- Entitlement cache key includes credential/scope fingerprint.
- Binding disable behavior.

#### X6. Model access integration

- `model_access` uses effective subject and scopes.
- Preserve per-group behavior for humans.

#### X7. Tests

- Valid/expired/wrong aud/wrong sub/unknown issuer/unknown binding.
- Header spoofing.
- Cache/revocation.
- Key/WIF coexistence.
- Ambiguous credentials.

**FIPS:** separate decision; if WIF must work under FIPS, a compatible verification path is a prerequisite, or FIPS must be explicitly excluded from the pilot.

---

### 5.4 EnMaaS-opps

#### O1. Configuration and secrets

- WIF issuer list, audience, identity route (`tier0`/`assertions`).
- Secrets/flags: `SERVICE_ACCOUNTS_ENABLED`, `WIF_ENABLED`.
- Standard vs FIPS image selection.

#### O2. Network policy

- Egress 443 to JWKS hosts.
- Keep `enmaas-api`/metering internal.

#### O3. Stage rollout

- Stage params, deploy, smoke tests.
- Verify running image/route.

#### O4. Prod rollout and rollback

- Prod params, staged enablement, rollback switches.
- Update runbook/deployment guide.

---

### 5.5 Cross-cutting

- **E2E**: GitHub Actions, Kubernetes SA, API key coexistence, revocation, budget denial, ambiguous credential.
- **Observability**: WIF validation metrics, JWKS fetch, SA spend, key expiry, alerts.
- **Security review**: trust parser, SSRF, header spoofing, cache/revocation, audit.
- **Docs**: admin guide, user guide, WIF provider setup, rotation, troubleshooting.
- **Load/soak**: JWKS cache, validation under load, cache behavior.

---

## 5.6 Identity handoff — updated assessment

The assertions documentation changes the earlier “interim only” framing. `assertions:` is a first-class PPE contract with:

- automatic removal of every targeted client header before injection, even when the source is missing;
- `on_missing: deny`, which gives fail-closed behavior for unknown bindings;
- sources for `subject.*`, `claim.*`, `client.*`, `secret.*`, and `metadata.*`;
- `metadata.<instance>.<path>` after a `fetch(instance)` in `authorization.pre_invocation`, which can resolve a binding from PriceTag.

| Route | What it needs | When to use |
|---|---|---|
| **A. Tier-0 `AuthenticatedIdentity`** | Port/sync upstream PR #1981 or equivalent; internal filters read verified identity directly | Preferred for internal policy/metering; no unsigned headers |
| **B. PPE assertions** | Assertion config with `on_missing: deny`; PriceTag resolve endpoint or static claim mapping; proof that `enmaas_policy` reads the asserted headers | Viable pilot and possibly production if the trust-boundary review passes |

The unsigned nature of assertions is not a bug; the documentation states the trust model explicitly: the receiver trusts the network path, and the gateway is the boundary. That is acceptable only if:

1. every asserted header is removed before injection (PPE does this automatically),
2. `enmaas_policy` and metering read the asserted values, not client copies,
3. headers are stripped before the upstream provider,
4. the gateway is the only ingress to the policy/metering path.

Route B can reduce Praxis custom code, but it increases the importance of the security proof. Route A remains cleaner for in-process policy. The Phase 0 decision should pick one for the pilot and state whether B is allowed for GA.

## 5.7 Client token acquisition — separate workstream

Not all agents support OIDC. The client side is a real dependency, not a gateway detail.

| Client type | Options |
|---|---|
| OpenShell / Agent Substrate workloads | Native token minting/injection; align with `praxis-proxy/ai#172` |
| GitHub/GitLab CI | Native OIDC token |
| Kubernetes | Projected service-account token |
| Laptop tools (Codex, Claude Code, Pi) | Credential helper (Claude Code `apiKeyHelper`, Codex `auth.command`), egress proxy, or long-term/scoped key |
| Legacy scripts | Long-term key |

Do not build a parallel egress proxy if OpenShell/Agent Substrate covers the pilot. Add an owner for the client-integration workstream and test one real client in Phase 3.

## 5.8 Metering-service v2 and repo consolidation

A parallel EnMaaS track is evaluating `ai-metering-service` v2 as the long-term metering target. This changes where the principal/budget work lands.

### What v2 already has

- Subjects: users, groups, organizations.
- BudgetPolicies with per-subject rates/budgets.
- Budget Units (BU) rather than USD.
- Control-plane rate/budget/policy definition, ingest, and usage queries.
- Admission enforcement is still expected from Praxis.

### What v2 does not have yet

- WIF identity resolution.
- The dual-identity contract: `actor`, `on_behalf_of`, `effective_subject`, `credential_type`, `key_id`.
- EnMaaS-specific service-account ownership and cost-center reporting semantics.
- A decision on how BU relate to the current USD budgets and dashboard.

### Current repository state

- `opendatahub-io/ai-metering-service` has `v2` as its default branch.
- `v2` and `main` have **no common ancestor**. This is a rewrite, not a feature branch.
- `main` still matches the v1 lineage used by `pricetag-metering`.
- A normal merge of `v2` into `main` is not meaningful; it would be an unrelated-history merge or a content replacement.

This changes the repo discussion: the question is not “merge the branch” but “promote the rewrite and retire the old line.”

### Recommended consolidation

1. **Canonical code:** `opendatahub-io/ai-metering-service`, because it already hosts the 3.7 v2 work and Tekton pipelines.
2. **Promote v2 by branch rename, not merge:** keep the old line as `v1` (or a `v1.x` tag), rename `v2` to `main`, and update the default/protected branch.
3. **Freeze v1:** only critical bug/security fixes, no new service-account/WIF features.
4. **Redhat-et becomes downstream:** `pricetag-metering` either tracks tagged v2 releases as a thin deployment/config repo or is archived. It must not remain a second code source.
5. **One release artifact:** EnMaaS deploys a tagged v2 image; no double-coding and no bidirectional sync.
6. **Historical migration:** v1 usage remains queryable for reporting; new v2 usage/charges use the new schema. Do not try to replay old events through v2 admission.

### Why this matters for this plan

- The PriceTag v1 schema/budget work in this plan is **conditional**. If v2 becomes the target before implementation, the equivalent work belongs in v2, not in v1.
- v2’s “service account is just another subject” model is close, but only if the auth layer resolves the service identity and the event carries enough information to distinguish actor, on-behalf-of, and effective subject.
- v2’s BU model means the plan must not hard-code `$` or a single monthly dollar budget in the principal model. Budget limits, units, and display belong to the metering service.
- Cost center is not a single property of a person or service account. A user or SA can work against multiple cost centers/budgets. The default belongs on the principal; the effective cost center must be selectable per budget policy or credential and recorded on the usage row.

### Data migration and units

v1 and v2 are different accounting models, not just different tables.

| v1 | v2 |
|---|---|
| `usage_events`, `user_month_spend` | `usage`, `usage_charges` (normalized event + per-budget charge) |
| `quota_policy`, `quota_overrides`, role budgets | `budgets`, `budget_policies`, `rates` |
| USD amounts | integer Budget Units (BU), converted from USD at rate-seed time |
| partner users/logins | identity JSON on usage; BudgetPolicy subjects (user/group/org/tenant) |
| per-user model allowlists | rate/resource keys plus policy subjects |

Migration approach:

1. **Do not replay old events through v2 admission.** Import historical v1 usage as read-only reporting rows or keep v1 queryable during transition.
2. **Map identities:** partner users/logins → v2 subject keys; service accounts → `service_identity` subjects; groups/cost centers → policy subjects or usage attributes.
3. **Convert rates once:** seed v2 rates from the USD pricing tables into integer BU, preserving the conversion factor so the dashboard can still show USD.
4. **Translate budgets:** v1 policy default/override → v2 budget + BudgetPolicy; keep a mapping table for audit.
5. **Dual-run in stage:** emit shadow events to v2 and compare BU cost, per-subject totals, and admission decisions against v1 before cutover.
6. **Define the display contract:** v2 stores BU; EnMaaS shows USD using the configured conversion. Never mix units in one budget.

### Blocking decision

Before Phase 1 implementation, decide:

1. **Target metering service:** v1 PriceTag, v2 `ai-metering-service`, or a staged v1→v2 path.
2. **Repository consolidation:** implement in the repo that will survive. Do not build service-account/WIF metering features in a fork that v2 replaces.
3. **Wire contract owner:** who defines the identity fields v2 ingests from Praxis (`actor`, `on_behalf_of`, `effective_subject`, `credential_type`, `key_id`, cost center).
4. **Budget units:** how v2 BU and v1 USD are represented, converted, and shown during the transition.

### Recommended split

| Layer | Responsibility |
|---|---|
| Praxis | Authenticate (key/WIF), verify, resolve or forward the identity; enforce model access and the metering decision; stay agnostic to human vs service account except for the fields it forwards |
| Key service | Credential store and validation; return typed principal/scopes/credential metadata |
| Metering service (v1 or v2) | Principal/subject model, policy, budgets, cost center, usage, reporting, audit |
| EnMaaS deployment | Repo/version selection, flags, egress, rollout |

This preserves the design principle: Praxis decides “is this request authenticated and allowed?”, the metering/policy layer decides “what does this identity own, what may it use, who pays, and how is it reported?”

## 6. Phase plan

Phases can overlap where dependencies allow. The order below reflects dependency and risk, not fixed delivery dates.

### Phase 0 — Review and decisions

**Deliverables**

- This plan reviewed and agreed.
- Decisions: identity handoff route, FIPS scope, key-service target, budget owner, binding administration.
- Validate corporate SSO/OIDC provider as a WIF issuer: issuer URL, audience, JWKS, claim shape, token lifetime, refresh, device flow, DPoP, and whether the migration affects it. Owner: IAM.
- Align with the OpenShell + Praxis initiative (`praxis-proxy/ai#172`) and identify the pilot client (an OpenShell-based pilot client).
- Confirm the assertions contract for Route B: `on_missing: deny`, automatic target removal, and whether `enmaas_policy` can consume asserted headers.
- Wire contract frozen.

**Exit:** no open blocking decisions, SSO issuer validated, pilot client agreed.

---

### Phase 1 — Principal + attribution contract

**Goal:** add the schema/API shape with no behavior change.

**Work**

- PriceTag schema/migrations, binding table, usage columns.
- Key service metadata/validate fields.
- Add `key_id`/`principal_type` plumbing; cache-key/expiry fixes.
- Tests and docs.

**Exit criteria**

- Existing human keys/dashboards unchanged.
- New fields populate for a test key; legacy rows default correctly.
- No reporting change yet.

---

### Phase 2 — Scoped user-agent keys

**Goal:** user-owned agent pattern.

**Work**

- Mint scoped keys; enforce user policy ∩ scopes.
- Charge the user; record key ID.
- Dashboard key creation scopes/presets.
- Revocation/cache.

**Exit criteria**

- Scoped key cannot exceed user access.
- Revocation within target.
- Usage records user + key ID + credential type.

---

### Phase 3 — Direct WIF pilot

**Goal:** one bound workload, no secret.

**Work**

- Rebase/cherry-pick PPE/JWT.
- One issuer, one binding (Kubernetes SA or GitHub), using the validated corporate SSO/GitHub issuer.
- Identity propagation to policy/metering:
  - **Route B (assertions):** configure `global.assertions.request.headers` with `on_missing: deny`, target removal, and either `subject.*`/`claim.*` directly or `metadata.*` fetched from a PriceTag binding-resolve endpoint. Prove `enmaas_policy` consumes the asserted headers before relying on it.
  - **Route A (tier-0):** port/sync the upstream `AuthenticatedIdentity` lookup; preferred if the fork work is acceptable.
- Client integration: use OpenShell/Agent Substrate token injection where possible; document the credential-helper/egress-proxy fallback for other clients.
- Fail-closed and revocation.
- Stage rollout.

**Exit criteria**

- Valid token succeeds; no secret.
- Wrong subject/aud/exp/issuer/unknown binding rejected.
- Usage records SA + effective subject + `wif_jwt`.
- Binding disable stops traffic within target.
- JWT never reaches upstream.
- Assertions route (if used) proves client-supplied `x-tenant-*` removal and `on_missing: deny`.
- One real pilot client (OpenShell/Fullsend or a GitHub workflow) works end-to-end.

---

### Phase 4 — Service-account control plane

**Goal:** admins/owners can manage SAs.

**Work**

- PriceTag SA CRUD, owners, bindings, budget, model grants.
- Key mint/revoke for SAs.
- Dynamic binding resolver if needed.
- Audit and dashboards.

**Exit criteria**

- Admin creates SA with owner group, owner, cost center, budget, models, binding.
- Owner rotates keys/bindings; non-owner denied.
- Disable cascades.
- SA absent from human views.

---

### Phase 5 — Autonomous group billing + reporting

**Goal:** safe autonomous traffic.

**Work**

- Group/SA budgets and fail-closed preflight.
- Spend by effective subject.
- SA/group/cost-center reports.
- Exclude SAs from human metrics.

**Exit criteria**

- Autonomous SA charges owning group, never human.
- Missing budget denies.
- Reports and cost-center rollups correct.

---

### Phase 6 — On-behalf-of

**Goal:** shared agents acting for users.

**Work**

- Confirm IdP RFC 8693 capability.
- If missing, an operated token service is a separate dependency.
- Exchange token, verify actor + user, charge user, record SA.

**Exit criteria**

- Verified user charged; SA recorded.
- Unverified delegation rejected.
- No fallback to group billing for a verified user without a partner record.

---

## 7. PR sequence

| # | Repo | PR |
|---|---|---|
| 1 | PriceTag | Schema: service attributes, bindings, usage attribution |
| 2 | enmaas-api | Key metadata + validate response |
| 3 | PriceTag | Service-principal model + bindings + resolve |
| 4 | PriceTag | Quota by effective subject + fail-closed |
| 5 | enmaas-api | Scoped-key create/validate behavior |
| 6 | PriceTag | Scoped-key creation UI + attribution |
| 7 | Praxis | Rebase/cherry-pick PPE + tier-0 |
| 8 | Praxis | WIF identity path + binding resolution |
| 9 | Praxis | Dual-identity event + cache/revocation |
| 10 | PriceTag | SA control plane + admin UI |
| 11 | PriceTag | Group billing + reporting |
| 12 | EnMaaS-opps | Stage config + egress + flags |
| 13 | EnMaaS-opps | Prod rollout |
| 14 | All | E2E + docs + observability |

PRs 1–2 can land in parallel. PR 7 blocks everything WIF. PR 10 can start once PR 3 lands.

---

## 8. Sequencing and dependencies

- The v1 vs v2 metering target and repo consolidation must be decided before any schema/budget implementation.
- The contract/schema work in the chosen metering repo and the key-service metadata change can run in parallel.
- WIF cannot start before the Phase 0 issuer validation and the Praxis identity-route decision.
- The service-account control plane depends on the principal/binding schema and the key-service metadata.
- Group billing and reporting must land before autonomous traffic is enabled.
- On-behalf-of depends on the corporate IdP's delegation profile and is intentionally last.
- Client token acquisition can proceed in parallel with the gateway work and may be owned by the OpenShell/Agent Substrate initiative.

---


## 9. Test plan

### Unit / integration

- Principal/binding CRUD, tenant isolation, disable cascade.
- Quota by effective subject; no human fallback; group budget.
- Usage attribution and dashboard filters.
- Key metadata, scopes, validation compatibility.
- JWT verification: valid, expired, wrong aud/sub/iss, unknown binding, algorithm confusion.
- Cache/revocation.
- Ambiguous credentials.
- Header spoofing.

### End-to-end

1. Existing human key unchanged.
2. Scoped user key allowed/denied.
3. GitHub Actions WIF success + wrong repo/ref.
4. Kubernetes SA WIF success + unknown SA.
5. SA key + WIF coexistence.
6. Disable SA/binding within target.
7. Missing budget denies.
8. On-behalf-of (phase 6) verified/unverified.
9. Cost-center reporting.

### Non-functional

- JWKS cache under load and rotation.
- Validation latency within the gateway budget.
- Load/soak with many SAs/keys.
- Fail-closed under PriceTag outage.
- Audit log completeness.

---

## 10. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Praxis rebase conflicts | Regressions and rework | Cherry-pick minimum for pilot; full rebase later with regression matrix |
| Metering v2 replaces v1 before this lands | Wasted v1 schema/budget work | Make the v1/v2 target a Phase 0 blocking decision; implement in the surviving repo |
| Two metering repos / forks diverge | Duplicate work, migration risk | Consolidate on one repo and one Praxis fork before feature work |
| v2 and v1 have unrelated histories | A normal merge is impossible or creates a misleading history | Promote by branch rename/tag and retire v1; do not force a merge |
| Cost center is modeled as one principal attribute | Wrong chargeback for multi-cost-center work | Keep a default on the principal; select the effective budget/cost center per credential or policy and record it on usage |
| Corporate SSO/RHBK not validated as WIF issuer | Phase 3 blocked | Validate issuer/JWKS/claims/audience/lifetime in Phase 0 with IAM; have GitHub/K8s as fallback pilot |
| Assertions trust boundary (unsigned headers) | Identity spoofing if misconfigured | Use automatic removal + `on_missing: deny`; prove `enmaas_policy` consumption; prefer tier-0 for GA if security requires |
| OpenShell/Agent Substrate dependency | Client integration delay | Align with `praxis-proxy/ai#172`; keep helper/egress-proxy/long-term-key fallback |
| FIPS excludes PPE | WIF unavailable under FIPS | Decide pilot scope; build FIPS path or exclude explicitly |
| IdP lacks RFC 8693 `act` | Phase 6 blocked | Confirm early; separate token service with owner |
| Dynamic binding resolver complexity | Phase 4 delay | Static pilot binding; resolve endpoint in Phase 4 |
| Dashboard scope creep | PriceTag delay | Ship API + minimal tabs first; iterate |
| Cache/revocation ambiguity | Security | Define targets per credential; test |
| Human default fallback | Budget leak | Fail closed for service identities |
| Client token acquisition | Adoption | Document helper/proxy patterns; keep long-term keys |
| Metrics/reporting pollution | Wrong numbers | `principal_type` filtering in Phase 1/5 |
| Duplicate work in Python/Go key services | Waste | Pick one target per phase; keep contract portable |

---

## 11. Open decisions

1. **Target metering service:** v1 PriceTag, v2 `ai-metering-service`, or a staged path. Recommendation: v2 as the target, with v1 maintained for current production and frozen for new features.
2. **Repository consolidation:** which repo owns the service-account/WIF metering work, and how the Praxis fork is consolidated. Recommendation: `ai-metering-service` canonical, promote `v2` to `main` by branch rename, and make the redhat-et repo downstream. Avoid two code sources.
3. **Identity handoff:** tier-0 target vs assertions interim. Recommendation: tier-0, assertions only if rebase blocks the pilot.
4. **FIPS:** must WIF run under FIPS? If yes, add a FIPS-compatible path or block.
5. **Key-service target:** Python `enmaas-api` now vs Go `maas-api` consolidation. Recommendation: Python now, portable contract.
6. **Budget owner:** owning group vs per-SA. Recommendation: per-SA role first; group budget in a later phase.
7. **Binding administration:** static policy for pilot; dynamic metering control plane later.
8. **Resolver:** if tier-0 cannot call the metering control plane, decide static config vs a resolver service.
9. **IdP capability:** RFC 8693 `act`/`may_act` and client assertion support, gates Phase 6.
10. **Revocation target:** settle max delay for key/binding/principal disable (suggest ≤60 s non-human).

---

## 12. Review questions

1. Is the four-repo split accepted, or should any part move?
2. Is the per-SA budget first, group budget later, the right order?
3. Is the Python `enmaas-api` the Phase 1–5 target, with Go `maas-api` as a later consolidation?
4. Given the assertions contract, is assertions + `on_missing: deny` acceptable for the Phase 3 pilot, or is tier-0 required before any production traffic?
5. Who owns validating corporate SSO/RHBK as a WIF issuer, and what is the fallback pilot issuer if it is not ready?
6. Does the WIF pilot need FIPS? If yes, who owns the FIPS-compatible verification path?
7. Is static binding for the Phase 3 pilot acceptable, with dynamic bindings in Phase 4?
8. Do we integrate with OpenShell/Agent Substrate for client token injection, or fund a separate egress proxy/helper? Who owns that workstream?
9. Who owns Phase 6 if the corporate IdP cannot do RFC 8693?
10. Is outbound provider WIF (AWS SigV4 → IAM OIDC, GCP/Azure/OpenAI) explicitly a separate workstream with its own owner?

---

## Appendix A — Example requests

### Scoped agent key

```bash
curl -X POST https://dashboard.example.com/api/v1/me/keys \
  -H "Cookie: $SESSION" \
  -d '{
    "name": "claude-code-laptop",
    "purpose": "user_agent",
    "expiresIn": "720h",
    "scopes": [
      "inference:chat",
      "model:rits/zai-org/glm-5-3",
      "model:rits/deepseek-ai/DeepSeek-V4.1-Flash"
    ]
  }'
```

### WIF call

```bash
curl https://api.example.com/v1/chat/completions \
  -H "Authorization: Bearer $OIDC_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"model":"rits/zai-org/glm-5-3","messages":[{"role":"user","content":"hello"}]}'
```

### Service-account identity

```json
{
  "credential_type": "wif_jwt",
  "actor": {"type":"service","id":"0f3c2b1a-..."},
  "on_behalf_of": null,
  "effective_subject": {"type":"group","id":"support-eng-group-uuid"},
  "key_id": null,
  "scopes": [],
  "tenant_id": "..."
}
```

---

## Appendix B — Why not one repo

| Repo | Owns |
|---|---|
| PriceTag | Principal, policy, budget, usage, dashboard, audit |
| enmaas-api | Credential mint/validate |
| Praxis | Request-time verification and identity propagation |
| EnMaaS-opps | Deployment, build, network, rollout |

A single-repo implementation would duplicate one of those engines or break the existing credential separation.

---

## Appendix C — Non-goals

- EnMaaS as an IdP.
- Replacing the key service.
- Removing long-term keys.
- Outbound provider WIF.
- Human SSO changes.
- RFC 8693 before IdP confirmation.
- Multi-tenant expansion.