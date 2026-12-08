# Architecture and trust boundaries

An EnMaaS deployment connects clients to configured model providers through an authenticated gateway. Each component owns a different part of the request lifecycle.

| Component | Responsibility | Keep private |
| --- | --- | --- |
| Praxis AI gateway | API dialect routing, inference authentication, admission checks, streaming and usage reporting | Internal listeners, upstream credentials, internal authentication |
| MaaS API | Key issuance, identity validation, expiry and revocation | Trusted identity interfaces and database credentials |
| PriceTag Metering | User/account administration, browser sessions, budgets, prices, admission and usage records | Internal meter/admission APIs and service-management credentials |
| PostgreSQL | Persistent key and metering state | Both databases, roles and backup credentials |
| Upstream provider | Actual model inference | Provider credentials; users receive gateway keys instead |

```mermaid
flowchart TB
  U[Users and coding clients] -->|HTTPS + personal key| G
  A[Administrators and managers] -->|HTTPS browser session| G
  subgraph D[EnMaaS deployment: OpenShift or one RHEL host]
    G[Praxis AI gateway]
    G -->|validate key| K[MaaS API keys]
    G -->|admission and usage| M[PriceTag Metering]
    M --> K
    K --> DB[(PostgreSQL)]
    M --> DB
  end
  G -->|server-held provider credential| P[Model providers or self-hosted inference]
```

Only the gateway is reachable from clients. The key service, metering and database stay private, and only the gateway holds provider credentials.

## An inference request

1. A client sends an ordinary-user gateway key with the header for its [API dialect](../use/api.md).
2. Praxis validates identity through MaaS, then requests admission under the configured PriceTag policy.
3. A configured route selects the upstream model and injects the server-held provider credential.
4. The provider streams or returns its response. Usage is attributed to the user and recorded for accounting.

A model being advertised does not prove that a credential can use it. Multiple keys for a user do not necessarily create separate budgets. Confirm both properties with the selected profile.

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant G as Praxis gateway
  participant K as MaaS
  participant M as PriceTag
  participant P as Provider
  C->>G: Request with the user's key and a model ID
  G->>K: Validate key
  K-->>G: User identity, or 401
  G->>G: Strip client-supplied identity headers, check the model allowlist
  G->>M: Admission: user, model, budget
  M-->>G: Allow, or deny (429)
  G->>P: Forward with the provider credential
  P-->>G: Response or stream
  G-->>C: Response
  G->>M: Report tokens, cost is recorded per user
```

### Where a request can stop

```mermaid
flowchart TB
  R[Request] --> A[Key valid and active?]
  A -->|no| X1[401, not forwarded]
  A -->|yes| B[Model in the catalog?]
  B -->|no| X2[Rejected, no usage row]
  B -->|yes| C[Within USD budget?]
  C -->|no| X3[429, recorded at $0]
  C -->|yes| F[Forwarded to the provider]
  F --> U[Tokens and USD recorded for the user]
```

Every refusal happens before the provider is called, so refused requests cost nothing. In Mini's published profile, admission fails closed: if metering is unavailable, the gateway refuses inference rather than forwarding it unmetered. The sequence and decision diagrams follow that profile's gateway configuration; Helm deploys the same roles, but filter details can differ. An administrator can list post-limit models that remain available after a budget is spent.

## Administration is a separate path

A gateway inference key, a PriceTag browser session, a partner-service bearer and an upstream provider credential are different credentials. [User and budget operations](../operate/users-budgets.md) identify the interface to use. Do not send management or provider credentials to clients.

On OpenShift, Routes expose approved paths to the gateway and dashboard. Services remain inside the cluster. Do not expose every PriceTag path by replacing the chart's route allowlist with a catch-all proxy.

On RHEL, the public listener is `https://gateway.example.com:8443`. Internal inference/dashboard listeners, the key service and the database stay private. Host-loopback management access is a trusted administrator interface, not a remotely authenticated user API. Rootless containers do not eliminate that boundary.

## Persistence and failure behavior

PostgreSQL is stateful even when the application containers are disposable. Preserve key records, identity relationships, budgets and usage together with their configuration and credentials. API timeouts can leave a mutation applied: inspect server state before retrying key issuance, account creation or revocation.

Admission, accounting and provider limits are separate concerns. Cached admission and concurrent in-flight requests can overshoot a USD allowance. Confirm enforcement with ordinary-user keys and realistic streaming/concurrent traffic; an administrator's successful inference request does not prove a user's budget gate works.
