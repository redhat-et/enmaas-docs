---
title: Hosted models
description: Exact model IDs, modalities, and availability for the provided hosted profile
---

# Hosted models

This is the **provided hosted-profile snapshot dated 2026-12-02**. It describes
three hosted models, not the automatic contents of a new self-hosted
installation. A deployment administrator must configure upstream providers,
models, and access; see [deployment](../deploy/index.md).

## Supported IDs and modalities

| Model | Exact model ID | Context window (tokens) | Input | Output |
| --- | --- | --- | --- | --- |
| GLM 5.3 | `rits/zai-org/glm-5-3` | 1,048,576 | Text | Text |
| DeepSeek V4.1 Flash | `rits/deepseek-ai/DeepSeek-V4.1-Flash-1017` | 1,048,576 | Text, image | Text |
| Muse Spark Open | `rits/meta-models/Muse-Spark-Open-816B-A42B-NVFP4` | 1,048,576 | Text, image | Text |

DeepSeek and Muse are reasoning models. The snapshot reports user verification
of both on Messages, Chat Completions, and Responses. GLM is configured for all
three dialects; no fresh live verification is asserted here. See
[API examples](api.md) for the request format for each route.

## Confirm availability, then pin locally

Start with `GET /v1/models` using an ordinary inference key as shown in the
[quickstart](quickstart.md). Discovery is credential-dependent and can omit
working models. A catalog response is not proof of entitlement, and an omitted
entry is not proof that inference is unavailable.

Confirm availability with your deployment administrator and a small request
using the exact supported ID. Once confirmed, declare that ID explicitly in your
local [client configuration](../clients/index.md), including clients whose model
picker relies on an incomplete catalog. Pinning an ID does not grant access.
Older Claude IDs can return `404`; use the current catalog and administrator's
confirmed IDs rather than inventing newer names.

### Standalone Mini registry scope

The [self-hosted registry workflow](../deploy/self-hosted-models.md) targets Mini `893ab56`. Its public `/v1/models` response is a static deployment-wide inventory, including registered private models, and does not validate or filter by a recipient key. The companion CLI's `models gateway` sends a recipient key but displays the server's catalog; `models registered` is the separate root operator inventory. Neither command adds principal-aware enforcement. Per-user catalog filtering remains separate implementation work; independently qualify recipient-specific inference policy for that Mini profile. The hosted snapshot above does not establish those properties for a standalone installation.

## Keep capabilities specific to each model

GLM accepts text input only; image requests return `400`. DeepSeek and Muse
accept text and image input and produce text output. Do not apply GLM-specific
penalty or capability settings to DeepSeek or Muse. If a GLM client exposes
sampling penalties, the provided profile recommends keeping them at zero to
avoid language drift; that guidance is specific to GLM.

Muse supports client-side function tool calling. A model emitting a function
call requires a client to execute the function and return its result. It does
not imply that the hosted service runs built-in tools. See
[tool and reasoning limits](limits.md) for restrictions and streaming behavior.

The context window does not promise an equally large output allowance. A 128K
client output cap is a practical choice, not a gateway hard limit. Output must
fit within the remaining context and any model or provider limits.
