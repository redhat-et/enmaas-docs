# EnMaaS Workload Identity Federation — Discussion Note

**Status:** Discussion note, not an approved design  
**Scope:** Client-side WIF for workloads calling EnMaaS  
**Companion document:** PR #13, EnMaaS service accounts v1 design  
**Date:** 2026-12-15

## 1. Why this is separate from service accounts

The current service-account design is intentionally limited to v1:

- API keys.
- Autonomous service accounts.
- Explicit owners, cost center, model policy, and budget.
- No OIDC, WIF, token exchange, or delegated access.

WIF is still a valid requirement, but it is not required to land service-account support. This note exists to keep the discussion open without expanding the v1 service-account scope.

The important distinction is:

- **Service account:** what EnMaaS authorizes, bills, audits, and reports.
- **WIF:** how a workload proves it is that service account without presenting a long-lived secret.

They must use the same principal and accounting model, but they do not have to ship together.

## 2. Requirements under discussion

A workload should be able to call EnMaaS without a stored EnMaaS API key when the platform already issues a short-lived OIDC token.

Initial candidates:

- GitHub Actions.
- GitLab CI.
- Kubernetes service accounts.
- SPIFFE / SPIRE.
- Corporate SSO/OIDC for workloads, if validated.

The token is presented to the EnMaaS gateway. EnMaaS validates it and maps it to a registered service principal. It never auto-provisions a principal from an unregistered token.

## 3. Architecture direction

```text
External OIDC provider
  owns workload identity and lifecycle
        |
        | short-lived JWT, aud=enmaas
        v
Praxis
  verifies issuer, signature, audience, expiry, and claims
  resolves the registered EnMaaS binding
  forwards the identity contract
        |
        v
EnMaaS policy and metering
  resolves the service principal
  checks model grants and budget
  charges the service account / owning group
```

EnMaaS remains a relying party. The external provider owns identity lifecycle. EnMaaS owns bindings, authorization, budgets, usage, and audit.

## 4. Identity contract

Any WIF design must resolve to the same internal contract used by the rest of EnMaaS:

```json
{
  "credential_type": "wif_jwt",
  "actor": {"type": "service", "id": "..."},
  "on_behalf_of": null,
  "effective_subject": {"type": "service", "id": "..."},
  "key_id": null,
  "scopes": [],
  "tenant_id": "..."
}
```

A shared WIF note must not fork the identity model from the service-account design. Any additional fields required for delegation or cost-center selection should be additive and backward compatible.

## 5. What must be true before implementation

### 5.1 Provider profile

The participating provider must be validated before a pilot is chosen:

- issuer URL and discovery,
- audience handling,
- signing keys and rotation,
- token lifetime and refresh,
- subject claim shape,
- repository/ref or namespace/service-account claims,
- required-claim semantics,
- whether the provider can express the intended binding,
- whether the corporate SSO migration changes any of the above.

If the corporate SSO is not ready, an external workload issuer such as GitHub Actions or Kubernetes is the fallback pilot.

### 5.2 Gateway verification

The EnMaaS Praxis build must either include the policy engine/JWT path, or a separate verification path must be explicitly supported. The FIPS build may not include the same policy engine. This is a build decision, not a configuration detail.

The implementation must support:

- issuer allowlisting,
- JWKS discovery/caching/rotation,
- asymmetric algorithms only,
- audience validation,
- expiry and clock-skew validation,
- required-claim matching,
- rejection of unknown bindings,
- rejection of ambiguous credentials.

### 5.3 Identity handoff

There are two candidate routes.

#### Route A — verified identity object

The policy and metering consumers read the verified identity directly from the Praxis request context. No unsigned identity headers are required.

Advantages:

- strongest boundary,
- client cannot influence the values,
- no header-stripping dependency.

Cost:

- requires the EnMaaS Praxis fork to port or sync the upstream verified-identity integration.

#### Route B — policy-engine assertions

The policy engine maps verified claims into trusted request headers. The receiving filter reads those headers.

Advantages:

- potentially configuration-driven,
- avoids a fork-only identity object.

Cost:

- headers are unsigned,
- every targeted header must be removed from the client request before injection,
- `on_missing: deny` is required,
- the gateway must be the only ingress to the receiving filter,
- the filter must not be reused as a general trusted-header boundary outside the gateway.

This is an acceptable pilot route only if the client-supplied header removal and `on_missing` behavior are proven. It is not automatically acceptable for production.

### 5.4 Client acquisition

Not every agent supports OIDC out of the box.

| Client type | Candidate path |
|---|---|
| GitHub Actions / GitLab CI | Native OIDC token |
| Kubernetes | Projected service-account token |
| Agent Substrate / OpenShell | Native token minting/injection |
| Laptop agents | credential helper, egress proxy, or a scoped long-lived key |
| Legacy scripts | long-term API key |

WIF does not replace all key use cases. Non-OIDC clients remain on keys unless a helper can refresh a short-lived credential.

## 6. Budget and policy semantics

WIF must not change accounting semantics:

- autonomous service account -> charge the service account or owning group;
- on-behalf-of -> charge the verified user;
- user-owned scoped credential -> charge the user;
- missing budget -> deny;
- unknown binding -> deny;
- no inherited human budget ever;
- no implicit default models ever.

Whether the budget owner is the service account, its owning group, or a workspace is unresolved. The owning group is the initial candidate because it matches the service-account ownership model.

## 7. Proposed discussion phases

### Phase 0 — validation and decisions

- Validate the participating issuer.
- Decide FIPS scope.
- Decide Route A vs Route B.
- Decide dynamic vs static binding for the pilot.
- Confirm the client acquisition path.
- Confirm cost-center selection model.

### Phase 1 — one explicitly bound workload

- One issuer.
- One service account.
- One explicit binding.
- Autonomous calls only.
- Existing service-account model and v1 ledger.
- No human fallback or delegated access.

### Phase 2 — lifecycle and reporting

- Binding create/update/disable.
- Service-account and binding audit.
- Revocation behavior verified.
- Usage and cost reporting verified.
- Fail-closed behavior verified.

### Phase 3 — second provider

- Add the second practical provider: Kubernetes or GitHub Actions, whichever is not the first.
- Confirm the design is provider-agnostic across the two.

### Phase 4 — delegation, only after IdP confirmation

- RFC 8693 or equivalent capability must be confirmed first.
- If the corporate IdP cannot bind actor, subject, audience, and delegated scopes, a separate token service is a distinct dependency.
- Delegation is not required for autonomous WIF and should not block it.

## 8. Acceptance criteria for a WIF proposal

A WIF implementation plan is not ready until it can answer:

- Which issuer is used first and who validated it?
- Which subject/claim maps to the binding?
- Who creates and disables bindings?
- How does an IdP-side disable reach EnMaaS, and within what delay?
- What happens during a JWKS outage?
- What is the maximum cache lifetime?
- What happens if the policy/quota service is unavailable?
- Which route carries identity into the policy/metering consumer?
- How does on-behalf-of differ from autonomous access?
- Which clients can use WIF directly, and which need a helper/proxy?
- Which v1 service-account resources are reused?
- How does it migrate to the v2 metering service later?

## 9. Open questions

1. Is the first pilot issuer GitHub Actions, Kubernetes, GitLab CI, or corporate SSO?
2. Is the corporate SSO validated for WIF, or should the pilot avoid it?
3. Is the workload identity bound to a service account, an owner group, or either?
4. Is Route A or Route B acceptable for production?
5. Is the FIPS build required for the pilot?
6. Who owns binding create/update/disable?
7. Who owns the client acquisition problem for laptop agents?
8. Is the owning group the budget owner?
9. How is cost center selected for a service account with more than one budget?
10. Does on-behalf-of require RFC 8693, or is there another supported exchange profile?
11. How should this be represented when the v2 metering service is adopted?

## 10. Out of scope

- Service-account creation, owners, keys, budgets, and reporting — covered by the v1 service-account design.
- Outbound provider WIF (for example, EnMaaS authenticating to an external model provider).
- Replacing the API-key credential class.
- Multi-tenant expansion.
- A new service-account directory.
- Human SSO changes.

## 11. References

- EnMaaS service accounts v1 design — PR #13.
- OpenShell + Praxis integration — `praxis-proxy/ai#172`.
- Tokenomics / metering architecture decision record — `architecture-decision-records#187`.
