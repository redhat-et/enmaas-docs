---
title: Keys and access
description: Obtain, protect, and rotate inference credentials
---

# Keys and access

Start by loading `ENMAAS_KEY` from a secret manager or protected environment.
For an interactive **Bash** session, enter it without adding the secret to your
shell history:

```bash
read -r -s -p 'EnMaaS key: ' ENMAAS_KEY
printf '\n'
export ENMAAS_KEY
```

Ask your deployment administrator privately how to obtain an inference key.
On deployments with the PriceTag dashboard, you usually receive a short-lived onboarding key; see [get your first key](#get-your-first-key).
Do not include real keys in documentation, source control, issue reports, or
inference request JSON bodies.

## Get your first key

If your administrator sends you an **onboarding key** and a dashboard URL:

1. Open the dashboard URL (for example `https://gateway.example.com:8443/login`) and sign in with the onboarding key.
2. Go to **My usage → API keys** (**My keys** on dashboards from older published images) and choose **Create key**. Name it `inference`, pick a lifetime your administrator allows, and save the key straight into your secret manager or a private file (`chmod 600`). The name is only a label, not a scope: like any personal key, it can call models and sign in to the dashboard.
3. In the same list, **Revoke** the onboarding key. It expires on its own within days; revoking it now stops further use of that key. It does not end a dashboard session already signed in with it, which can last up to seven days; see [offboarding and scope](../operate/users-budgets.md#offboarding-and-scope). If the onboarding key may have leaked, tell your administrator.
4. Use the new key for clients and for future dashboard sign-ins.

If your administrator gives you an inference key directly, skip to [use the right credential](#use-the-right-credential).

## Use the right credential

| Credential | Purpose |
| --- | --- |
| Ordinary user key | Authenticate inference and model-discovery requests to the gateway. |
| Administrator credential | Manage the deployment and access; keep separate from ordinary inference use. |
| Provider credential | Authenticate the gateway to its upstream provider; managed separately by the deployment administrator. |

A user key is not an upstream provider key. Use an ordinary user key for the
[quickstart](quickstart.md) and [client configuration](../clients/index.md).
Deployment management belongs in the [deployment guide](../deploy/index.md).

## Send keys in headers

For Messages, send `x-api-key: $ENMAAS_KEY` together with
`anthropic-version: 2023-06-01`. Bearer authentication is not accepted on
`/v1/messages` when that version header is present.

For Chat Completions and Responses, send
`Authorization: Bearer $ENMAAS_KEY`. For `GET /v1/models`, either scheme is
appropriate. The [API guide](api.md) includes complete curl examples using the
placeholder origin `https://api.example.com`.

## Rotate a key

1. Arrange a replacement key through your deployment administrator's private onboarding process.
2. Update the secret manager entry or protected environment used by each client.
3. Restart clients and background services so they load the replacement; running processes retain their original environment.
4. Confirm a small inference request succeeds, then coordinate retirement of the old key with the administrator.

Do not assume revocation takes effect instantly: enforcement timing can depend
on backend caching and deployment configuration. Ask the administrator about
the applicable timing, especially when a key may have been exposed.

## Check access without assuming entitlement

The provided hosted-profile snapshot is dated **2026-12-02**. Its models and
limits do not automatically exist in a new self-hosted installation. A key's
catalog response may also omit working models. Confirm the exact supported
[model ID](models.md) and availability before pinning it locally; neither a
catalog entry nor its absence establishes entitlement.

For request failures, first check the key loaded by the running process and the
headers required by the selected route. See [limits](limits.md) and
[troubleshooting](../operate/troubleshooting.md) for additional checks. Share
sanitized errors with the administrator without exposing credentials.

The [EnMaaS CLI guide](cli.md) explains protected key-file discovery, quota sessions, and the different credentials used by operator commands.
