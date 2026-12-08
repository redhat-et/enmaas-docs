---
title: Quickstart
description: Make your first inference request with an EnMaaS user key
---

# Quickstart

Load `ENMAAS_KEY` from your secret manager or a protected environment. For an
interactive **Bash** session, this prompt keeps the key out of shell history:

```bash
read -r -s -p 'EnMaaS key: ' ENMAAS_KEY
printf '\n'
export ENMAAS_KEY
```

Your deployment administrator gives you the gateway origin and either an
ordinary inference key or a short-lived onboarding key. With an onboarding key,
first [create your own key in the dashboard](keys.md#get-your-first-key), then
load that key here. See [keys and access](keys.md) for rotation.

## Choose the service and model

All URLs below use the placeholder gateway origin `https://api.example.com`.
Replace it with the origin supplied by your administrator. The origin has no
`/v1` suffix; each curl URL below includes its full endpoint path. Clients that
expect an OpenAI API base URL usually need `https://api.example.com/v1` instead.
Do not construct a URL containing `/v1/v1`.

These guides describe the **provided hosted profile as of 2026-12-02**. A new
self-hosted installation does not automatically include these hosted models or
limits; follow the [deployment guide](../deploy/index.md) for setup.

Check discovery with your key:

```bash
curl --fail-with-body 'https://api.example.com/v1/models' \
  -H "Authorization: Bearer $ENMAAS_KEY"
```

Discovery can omit working models for some credentials. A listing or an omission
does not establish entitlement. Confirm the exact model ID with your administrator
and a small inference request before relying on it; then pin that ID locally in
your client. See the [three hosted models](models.md).

## Send a GLM Messages request

```bash
curl --fail-with-body 'https://api.example.com/v1/messages' \
  -H "x-api-key: $ENMAAS_KEY" \
  -H 'anthropic-version: 2023-06-01' \
  -H 'Content-Type: application/json' \
  --data-raw '{
    "model": "rits/zai-org/glm-5-3",
    "max_tokens": 512,
    "messages": [{"role": "user", "content": "Reply exactly OK"}]
  }'
```

This asks GLM to reply `OK`. The 512-token budget is a small smoke-test budget,
not a recommended budget for every task. Reasoning can consume the budget before
visible text appears; see [reasoning and streaming limits](limits.md).

Messages requires `x-api-key` and the version header above. Bearer authentication
is not accepted there when `anthropic-version` is present. Credentials belong in
headers, never in the JSON body.

Continue with [API examples](api.md), [client configuration](../clients/index.md),
or [troubleshooting](../operate/troubleshooting.md).

For terminal-based catalog, quota and administration workflows, continue with the [EnMaaS CLI guide](cli.md).
