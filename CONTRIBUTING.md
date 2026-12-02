# Contributing

Make all content and workflow changes through pull requests. Build commands are in the README. The strict build checks internal links and anchors; `scripts/check_docs.py` checks public-content hygiene and structured examples. Review the built site at desktop and mobile widths before submitting changes.

## Content rules

- Deployment/service endpoints must use `example.com` or its subdomains. Loopback addresses are allowed for local management. The self-hosted registry requires an IPv4 literal; `10.0.0.4` is the sole approved private-IP placeholder and must be labeled as an example. Preserve real public source repository and official documentation links.
- Do not publish internal portals, cluster domains, cloud instance addresses, support-channel details, credentials, generated key responses, or screenshots containing them.
- Keep gateway origin URLs distinct from client base URLs ending in `/v1`.
- Check commands against the relevant repository's implementation, not just an old README. Record the source revision and review date on the sources page when changing deployment contracts.
- Keep hosted model metadata separate from self-hosted defaults. Do not turn a pending PR or locally repaired evaluation into a released capability.
- Label historical runtime evidence, source/template checks and new tests separately. A passing build is not a live deployment test.
- Give each instruction its execution location: workstation, cluster administrator shell, or RHEL host. Keep one-time credentials in protected files or environment variables, not tracked config.

## GitHub Pages

Select **Settings → Pages → Build and deployment → Source → GitHub Actions**. The workflow builds PRs with read-only repository access. Only `main` pushes and explicit dispatches from `main` can upload and deploy a Pages artifact. The deployment job alone receives `pages: write` and `id-token: write`, and uses the `github-pages` environment. Protect that environment to allow deployments from `main`.

No `gh-pages` branch, custom token, custom DNS, or live API key is required. Test data never calls the gateway. After merging, inspect the workflow's deployment URL, then verify navigation/search and a nested page under the `/enmaas-docs/` project path. Do not mark a site live before that deployment succeeds.
