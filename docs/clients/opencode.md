# OpenCode

This recipe targets **OpenCode 2.x**, which uses `providers` (plural). OpenCode v1 uses `provider` and a different runtime configuration; do not install this file into v1. Check `opencode --version` first. The [official configuration](https://opencode.ai/docs/config/) and [provider reference](https://opencode.ai/docs/providers/) describe the v2 schema and environment substitution.

## Configure

Follow the [shared endpoint and credential setup](index.md#prepare-the-endpoint-and-credential). Back up `~/.config/opencode/opencode.json` if it exists. Download [opencode.json](../assets/configs/opencode/opencode.json), change every example `baseURL` value, and merge its `providers` and default `model` into that file. The minimal GLM setup is:

```json
{
  "model": "zai/glm-5.3",
  "providers": {
    "zai": {
      "settings": {
        "baseURL": "https://api.example.com/v1",
        "apiKey": "{env:ENMAAS_KEY}"
      },
      "env": ["ENMAAS_KEY"],
      "models": {
        "glm-5.3": {
          "modelID": "rits/zai-org/glm-5-3",
          "limit": {"context": 1048576, "output": 131072},
          "compatibility": {"supportsDeveloperRole": false}
        }
      }
    }
  }
}
```

This routes the hosted model through the provider's OpenAI-compatible Chat Completions implementation, to `/v1/chat/completions`. The downloadable file also maps `deepseek/deepseek-flash` and `meta/muse-spark-open` to the exact hosted IDs. These provider IDs merge with OpenCode's catalog; other catalog entries may appear and need not be available through EnMaaS. GLM is text-only even if a catalog entry suggests otherwise. The supplied recipe relies on v2's built-in provider packages for those family IDs; inspect the selected model before using images.

### OpenAI models and provider IDs OpenCode does not ship

Three things matter when the gateway serves an OpenAI model, or any provider ID
that is not already in OpenCode's catalog:

- `package`: `"@ai-sdk/openai-compatible"`. Without it OpenCode 2.0.32 still
  lists the provider and its models, but the model is refused with
  `Unsupported package for enmaas/gpt-5.4-mini`. The package pins the
  implementation the gateway actually serves.
- `modelID`: the exact alias from `GET /v1/models` (here `openai/gpt-5.4-mini`).
  A short name is not translated; the gateway answers `404` with an empty body.
- `limit`: `praxis.context` and `praxis.output` from that alias, not the vendor's
  published maximum.

The newer OpenAI models used in this example also reject `max_tokens`
with HTTP 400 `Unsupported parameter:
'max_tokens' ... Use 'max_completion_tokens' instead`. OpenCode streams this
recipe's requests and does not send that field on its own, so
`compatibility.maxTokensField` is a guard rather than a requirement: it forces
`max_completion_tokens` when a request would otherwise carry `max_tokens`. Both
the provider and the model can hold it in 2.0.32; it sits on the model here,
like the family providers above.

```json
{
  "model": "enmaas/gpt-5.4-mini",
  "providers": {
    "enmaas": {
      "name": "EnMaaS",
      "package": "@ai-sdk/openai-compatible",
      "settings": {
        "baseURL": "https://api.example.com/v1",
        "apiKey": "{env:ENMAAS_KEY}"
      },
      "env": ["ENMAAS_KEY"],
      "models": {
        "gpt-5.4-mini": {
          "modelID": "openai/gpt-5.4-mini",
          "limit": {"context": 400000, "output": 128000},
          "compatibility": {"maxTokensField": "max_completion_tokens"}
        }
      }
    }
  }
}
```

The download also carries this `enmaas` entry, so the same file covers both the
family providers above and the gateway's OpenAI aliases. Replace `gpt-5.4-mini`
and its `modelID` with an alias your gateway lists; a model in this file is not
an entitlement, and an alias your deployment does not serve will fail.

Token accounting does not depend on client options here: OpenCode sends
`stream_options.include_usage`, and the gateway's chat route also injects usage
options, so metering recorded usage with and without a `streamUsage` setting.

## Launch and smoke test

```bash
: "${ENMAAS_KEY:?Load your user key}"
opencode --standalone
```

In the TUI, use `/models`, select `zai/glm-5.3`, and ask `Reply with exactly: OK`. For another hosted model, select the corresponding local name from the download. Use a disposable project, and check the displayed provider/model. `--standalone` is a v2-only option for a private server; check your installed help if it is unavailable.

## Restart and rotate

OpenCode v2's background server retains its startup environment and configuration. Reloading your shell alone does not update it. For a standalone run, exit and launch again after loading the rotated key. For the service mode described by the supplied v2 recipe:

```bash
opencode service status
opencode service restart
```

Check `opencode service --help` for your build; ensure the restarted service receives the new protected environment. Avoid sharing raw diagnostic output that might contain request data.

## Roll back

Exit the standalone process or stop the service using your version's service controls. Restore the saved configuration (or remove only the entries you added), restore the previous credential environment, and restart. See [troubleshooting](../operate/troubleshooting.md) and the [limits](../use/limits.md).
