# EnMaaS documentation

Public documentation for using and deploying Enterprise Models as a Service.

**Site:** https://redhat-et.github.io/enmaas-docs/

The site separates service-user tasks from OpenShift/Helm and RHEL/Podman deployment guides. Example deployment endpoints use reserved example domains, loopback for local management, or the explicitly labeled private-IP placeholder `10.0.0.4` required by the self-hosted registry. The documentation does not contain service credentials or private onboarding links.

## Build and preview

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-docs.txt
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
.venv/bin/python scripts/check_docs.py
.venv/bin/mkdocs build --strict
.venv/bin/mkdocs serve
```

Open the local URL printed by MkDocs. See [CONTRIBUTING.md](CONTRIBUTING.md) for content checks and Pages setup.

## Publish

GitHub Actions validates pull requests and builds/publishes `main` to GitHub Pages. Select **GitHub Actions** as the Pages source in repository settings. Deployment uses only the built-in GitHub token and the `github-pages` environment; no custom token is needed. The first site publication follows merge of the documentation PR.
