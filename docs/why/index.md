# Why EnMaaS

<p class="enmaas-eyebrow">For decision makers and customer-facing teams</p>

**Give every developer AI models and coding agents, with a personal key, a budget and a usage record, on infrastructure you control.**

Teams adopting AI coding tools usually start by sharing a provider API key. That works for a pilot and breaks at scale:

- **Provider keys spread** to laptops, CI jobs and configuration files. Rotating one means touching every user.
- **Nobody knows who spent what.** The provider invoice shows one total per key, not per person, team or model.
- **Spending has no ceiling** until the invoice arrives.
- **Offboarding is a key rotation**, not a single action on one person's access.
- **Each tool needs its own setup** for each provider, and platform teams can't enforce which models are allowed.

## What EnMaaS changes

```mermaid
flowchart TB
  subgraph Before[Before: shared provider keys]
    direction LR
    d1[Developer] --> pk1[Provider key copy]
    d2[Developer] --> pk2[Provider key copy]
    d3[CI job] --> pk3[Provider key copy]
  end
  subgraph After[With EnMaaS: one gateway]
    direction LR
    u1[Developer] -->|personal key| g[Gateway: identity, models, USD budget, usage]
    u2[Developer] -->|personal key| g
    u3[CI job] -->|own key| g
    g -->|server-held credential| pk[Provider]
  end
  Before ~~~ After
```

<div class="grid cards" markdown>

-   **One gateway, many clients**

    ---

    OpenAI- and Anthropic-style APIs behind one HTTPS endpoint. Recipes for OpenCode, Claude Code, Codex CLI, Goose, Pi and ChatGPT desktop.

    [Choose a client](../clients/index.md)

-   **Personal keys, private provider credentials**

    ---

    Users get their own expiring keys. Provider credentials stay on the server and never reach a laptop.

    [Keys and access](../use/keys.md)

-   **Budgets in dollars, checked before each request**

    ---

    Each user has a monthly USD allowance. Over budget, the gateway refuses the request before the provider is called, so the refusal costs nothing. Cached admission and in-flight requests can overshoot the allowance, and this release sets no bound on how far, so it is not a hard spending cap.

    [Users, keys and budgets](../operate/users-budgets.md)

-   **Usage you can attribute**

    ---

    Tokens and cost per user and model in the dashboard. Managers see their team; users see their own spending and keys.

    [UI demo walkthrough](../quickstarts/remote-gateway-pricetag/demo.md)

-   **Offboarding in two actions**

    ---

    Revoke the person's keys and deactivate the account. Their usage history stays for audits.

    [Offboarding](../operate/users-budgets.md#offboarding-and-scope)

-   **Runs where you decide**

    ---

    OpenShift with Helm, or a single RHEL host with rootless Podman and systemd. Use hosted providers, your own vLLM, or both.

    [Choose a deployment](../deploy/index.md)

</div>

## What we have seen in testing

Results from hands-on runs of Mini's PriceTag profile, each on the stated platform and revision. Later revisions need their own checks; [compatibility and evidence](../operate/compatibility.md) records the current validated deployment.

| Question | What happened | Where |
| --- | --- | --- |
| Is the budget really enforced? | Over budget, requests returned **429** with **$0** recorded; raising the budget restored access | RHEL 10.3, Mini `537a856`, December 2026 |
| Can I trust the dollar amounts? | Recorded tokens × the listed rates reproduced the dashboard figures; the dashboard rounds to cents, the API keeps full precision | RHEL 10.3, Mini `537a856` and PriceTag `e4ba826`, December 2026 |
| Does revocation take effect immediately? | The next request with a revoked key returned **401**; keys are validated on every request | RHEL 10.3, Mini `537a856`, December 2026 |
| Does history survive key changes? | After deactivation, reactivation and a new key, the user's earlier usage was still there | RHEL 10.3, Mini `537a856`, December 2026 |
| Does the full deployment work? | Real-provider install and acceptance checks at Mini `ad35641` | RHEL 9.8, 2026-12-08 ([details](../operate/compatibility.md)) |

## Questions customers ask

??? question "Is it production-ready?"

    Not yet as a product. EnMaaS is an open source project from Red Hat Emerging Technologies, not a supported Red Hat product. The single-host profile is meant for pilots run by trusted administrators: one host is one failure domain, and certificate renewal isn't automated. Use the pilot to measure adoption and spending, then plan production on OpenShift.

??? question "Which models can we use?"

    Any model you configure: OpenAI and Anthropic-compatible hosted APIs, other OpenAI-compatible services, or models you serve yourself with vLLM. Users can only call models in the deployment's catalog. See [providers and models](../deploy/providers.md).

??? question "What happens to a request when someone is over budget?"

    The gateway asks PriceTag for admission before forwarding. Over budget, the client gets HTTP 429 and the provider is never called. Administrators can name post-limit models (for example, a free self-hosted model) that stay available after the budget is spent.

??? question "Do developers have to change how they work?"

    They keep their tools. Each client points at the gateway URL with a personal key instead of a provider key; the [client recipes](../clients/index.md) show the exact settings.

??? question "How do we know who used what?"

    Usage that the gateway reports and the metering service accounts for is attributed to the user, model, token counts and cost. Administrators see everything, managers see their reports, and users see their own usage.

## Show it in five minutes

1. Open the administrator dashboard: users, budgets and the usage overview.
2. As a user, run a coding client with a personal key and ask one question. The request appears in Usage with its cost.
3. Lower that user's budget below what they've spent, wait about 15 seconds for the policy cache to refresh, and send another request to a paid model that is not on the post-limit list. It gets 429, and the denied request appears at $0. Use an ordinary user, not an administrator.
4. Revoke the user's keys. The client gets 401 on its next request.

The [UI demo walkthrough](../quickstarts/remote-gateway-pricetag/demo.md) sets up the same scenario with sample users.

## Next steps

| You are | Start here |
| --- | --- |
| Evaluating for your organization | [Architecture and trust boundaries](../deploy/architecture.md) |
| A platform administrator | [Choose a deployment](../deploy/index.md) |
| A developer with a key | [First connection](../use/quickstart.md) |
