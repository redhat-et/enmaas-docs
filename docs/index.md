<div class="enmaas-hero" markdown>
<p class="enmaas-eyebrow">Enterprise Models as a Service</p>

# One gateway. Your models. Your deployment.

Connect applications and coding clients to model providers through a common API gateway. EnMaaS brings together API keys, usage accounting, budgets, and administration on OpenShift or a single RHEL host.

[Choose a deployment](deploy/index.md){ .md-button .md-button--primary }
[Use EnMaaS](use/quickstart.md){ .md-button }
[Why EnMaaS](why/index.md){ .md-button }

</div>

## Start with your task

<div class="grid cards" markdown>

-   **Use an existing service**

    ---

    Get a user key, check the connection, and select an exact model ID. Keep the gateway URL and key when switching models.

    [Run the smoke test](use/quickstart.md)

-   **Connect your coding client**

    ---

    Configure OpenCode, Pi, Goose, Codex CLI, Claude Code, or ChatGPT desktop. Match the API dialect and keep credentials out of configuration files.

    [Choose your client](clients/index.md)

-   **Deploy on OpenShift**

    ---

    Install the Helm chart with reviewed image pins, provider Secrets, persistent storage, and HTTPS Routes.

    [Follow the Helm guide](deploy/openshift.md)

-   **Deploy on RHEL**

    ---

    Run the gateway, key service, metering, and database with rootless Podman and systemd. No Kubernetes cluster is required.

    [Follow the Podman guide](deploy/rhel.md)

</div>
