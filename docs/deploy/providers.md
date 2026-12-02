# Configure providers and models

Gateway model IDs map to explicit upstream connections. A model name does not configure an upstream, select a new API dialect or authorize a user. The three hosted IDs in the [model guide](../use/models.md) are examples from the supplied hosted service, not a model bundle installed by the chart or RHEL installer.

## OpenShift

Enable the desired provider in your Helm values and reference a pre-created Secret. The chart supports OpenAI, Anthropic, Vertex and custom upstream definitions. Copy the structure from its [reviewed examples](https://github.com/redhat-et/enmaas-helm/tree/ddbe7fe367843112201dfb8b638fe84e2aedc089/examples), keeping credentials outside values files.

Check each provider's host, TLS/SNI, port, Secret key name, API dialect and model inventory. A Chat Completions route does not guarantee that the same backend accepts Responses or Anthropic Messages. Run a request for every enabled dialect and exact model alias after installation. Do not enable all example models without confirming provider-account access and applicable limits.

## RHEL: external OpenAI-compatible or Messages upstream

On a fresh gateway host, complete the [reviewed checkout](rhel.md#1-review-the-installer)
and [private MaaS TLS bundle preparation](rhel.md#3-create-the-internal-maas-tls-bundle),
then prepare an
administrator-owned `0600` provider-key file and replace both example provider URLs. An external upstream is a backend, not your new gateway's public address:

```bash
sudo scripts/pricetag/install --hostname gateway.example.com \
  --provider external --external-api both \
  --external-openai-url https://provider.example.com/v1 \
  --external-messages-url https://provider.example.com \
  --external-key-file /root/external.key \
  --maas-tls-bundle /root/maas-tls \
  --image-mode published --no-sample-users --non-interactive --yes
```

Use `--external-api openai` or `anthropic` with only that endpoint when appropriate. One supplied key must authorize the APIs you enable. To combine a direct OpenAI and external provider, include both sets of flags in one installer invocation. Do not install twice on one host.

Review the source's `configs/pricetag/provider-models.json` before provisioning. Its per-API rows specify upstream model ID, context tokens and output tokens. Validate JSON, use the backend's actual limits, and preserve any other models you need. Generated gateway aliases can differ from raw upstream IDs; inspect the deployment's catalog and route configuration before selecting a client model.

## RHEL: register a private GPU backend

For an already serving private vLLM backend, follow [self-hosted models](self-hosted-models.md). That source-candidate workflow covers GPU deployment, root-only backend credentials, and registration through a local operator UI or CLI. Registration manages routing and accounting; model downloads and GPU lifecycle remain on the backend host. Its RHEL-only registry does not change OpenShift provider configuration.

## Pricing and enforcement

PriceTag loads its pricing catalog separately from model discovery. `/v1/models` does not establish a billing rate. Inspect pricing for every enabled model, including token categories, cache usage and zero-price entries. A model priced at zero can consume no USD budget while still counting against another configured token or rate policy.

Hosted-model client costs are estimates. They are not your provider contract, PriceTag's configured rate or a guarantee of free usage. Validate an ordinary user's spend attribution and admission denial with a known price before opening access. See [deployment validation](validation.md).
