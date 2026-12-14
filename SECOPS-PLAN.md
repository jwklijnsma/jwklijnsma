# Account-wide SecOps, DevSecOps and Test Quality Plan

**Account:** jwklijnsma  
**Created:** 2026-12-15  
**Scope:** All repositories accessible through the connected GitHub account (initial inventory: 71 repositories).

> This is a repeatable account-wide audit and remediation plan, not a claim that every repository has already had a line-by-line security audit. The first pass inspected representative README files, CI workflows and existing test plans. Every finding must be verified against the current default branch before it is reported as a vulnerability.

## 1. Objectives

- Prevent secrets, vulnerable dependencies, unsafe build inputs and insecure defaults from entering projects.
- Make security checks and tests reproducible locally and mandatory in pull requests.
- Preserve existing behavior and interfaces. Prefer small, isolated, reversible changes.
- Give every repository a documented risk rating, test baseline, evidence-backed findings and remediation plan.
- Never deploy, destroy infrastructure, publish releases, merge pull requests or rotate credentials during an automated review.
- Make AI-generated changes safe for OpenCode, Claude Code and other coding agents to execute.

### Definition of done per repository

- [ ] Purpose, default branch, language, ownership, upstream/fork status and deployment impact recorded.
- [ ] Threat model, entry points and trust boundaries documented.
- [ ] Current-tree and Git-history secret scans completed; findings triaged without exposing secret values.
- [ ] Dependencies, source, IaC, containers and CI workflows reviewed where applicable.
- [ ] Unit, integration, negative/security, render/configuration and smoke tests identified and executed.
- [ ] Critical missing tests added before security fixes or risky refactors.
- [ ] CI gates run from a clean environment and fail closed for critical checks.
- [ ] SECURITY.md or an appropriate vulnerability-reporting path exists.
- [ ] Secure installation, least-privilege credentials, updates and recovery documented.
- [ ] Findings include severity, confidence, file/line evidence, impact, fix, regression test and status.

## 2. First-pass observations

These are observations from sampled repositories, not conclusions about all 71.

### Existing strengths to preserve

- sovereign-k8s: read-only default workflow permissions, Go race tests, Ansible checks, template/build checks and a signature round-trip.
- shift-mox: read-only default permissions, Ansible lint/syntax checks, Redfish driver unit tests, shellcheck and documented end-to-end deployment tests.
- wireguard: pinned action SHAs, Go vet/race tests, cross-compilation and a container vulnerability scan with a high-severity threshold.
- terp: multi-language CI for Go, Python engines and web UI, with tests, type checks and build checks.
- vulnboard: pytest, shellcheck and Helm lint/render checks before image publishing.
- ansreview: Python and web test workflows and local/offline test support.
- infra/plan.md: recorded baseline includes syntax-checking 40 Ansible playbooks, production-profile ansible-lint, 33 passing Python unit tests, 5 Node tests and template rendering. It also records two skipped Python tests and checks not manually run in that review environment. Re-run on the current branch; historical results are not proof of current status.

### Priority areas to verify

1. **Self-hosted runner isolation — P0 review item.** Several workflows route same-repository PRs to self-hosted project runners and fork PRs to GitHub-hosted runners. Verify that PR jobs cannot access production networks, persistent credentials, privileged Docker sockets, shared workspaces/caches or secrets. Same-repository branches are not automatically trusted.
2. **Write-capable workflow tokens — P0 review item.** Some release, auto-merge, image-publish or generated-bundle jobs need write permissions. Verify permissions are job-scoped, minimal, isolated from test jobs and never combined with execution of untrusted PR code. Do not remove required publishing permissions blindly.
3. **Supply-chain provenance.** Verify pinned actions, pinned base images/dependencies, immutable artifacts, checksums/signatures, provenance attestations, protected tags and release-only credentials.
4. **Secret hygiene.** Scan tracked history and current files for real credentials, private keys, tokens, kubeconfigs, vault passwords, connection strings and sensitive data. Never print secret values. Rotate only with explicit human authorization.
5. **Test completeness.** Add meaningful tests for security boundaries, failure paths, authorization, input validation, rollback and destructive operations.
6. **Fork/upstream boundaries.** Identify upstream forks and separate local patches from upstream code. Avoid mass changes to vendored or upstream-maintained code.

## 3. Risk model

- **P0 Critical:** confirmed credential exposure; unauthenticated remote code execution; authorization bypass; untrusted PR code can access production secrets or privileged persistent runners; destructive operations can escape their explicit scope; unverified artifacts can become a production trust root.
- **P1 High:** exploitable injection/path traversal/SSRF; privilege escalation; unsafe deserialization; missing authentication on sensitive APIs; insecure cryptographic/session handling; exploitable high/critical dependency; dangerous default network exposure; release pipeline tampering.
- **P2 Medium:** weak validation, overly broad but constrained permissions, missing important negative tests, weak rate limiting, non-critical dependency risk or insufficient audit logging.
- **P3 Low:** maintainability, documentation, defense-in-depth and low-impact test gaps.

Every finding must include ID, repository, severity, confidence, affected component, exact file/line or reproducible command, preconditions, impact, remediation, regression test and verification result. Separate confirmed findings from hypotheses. Never invent CVEs or infer exploitability from a scanner label alone.

## 4. Required assessment for every repository

### A. Inventory and threat model

Record default branch, visibility, archive status, last push, license, language, release method and maintainers. Identify original project vs fork, mirrors, vendored/generated code, submodules and binaries. Classify runtime criticality (production, homelab, lab, library, experiment or archived). Map entry points, exposed ports, APIs, auth providers, data stores, external services, privileged operations, CI runners, environments, credentials, registries and release destinations.

### B. Secrets and sensitive data

- Scan current tree and Git history with Gitleaks or equivalent.
- Check private keys, cloud/API tokens, passwords, bearer tokens, kubeconfigs, Terraform state, Ansible vault material, environment files, backups, debug dumps and personal data.
- Verify ignore rules, example configs, generated artifacts and test fixtures.
- Inject secrets at runtime from protected environments or a secret manager; never bake them into images, logs or source.
- Redact credentials and authorization headers from logs and exceptions.
- If a real secret is found: stop, report its location without reproducing the value, recommend revocation/rotation and wait for approval.

### C. Application security

Apply relevant OWASP Top 10 / ASVS controls:
- Authentication, authorization, tenant/resource isolation and deny-by-default behavior.
- Input validation, output encoding, parameterized SQL and safe command execution.
- Path traversal, archive extraction, symlink and temporary-file handling.
- SSRF, redirect validation, DNS rebinding and outbound network restrictions.
- CSRF, XSS, CORS, clickjacking, security headers and TLS validation.
- Session expiry, secure cookies, password hashing, TOTP/recovery flows and replay protection.
- Rate limits, lockouts, abuse controls and safe error messages.
- File upload MIME/content validation, size limits and storage permissions.
- Cryptographic randomness, key lifecycle, signature verification and safe algorithms.
- Race conditions, concurrency, idempotency, retries and cleanup.

### D. Infrastructure and Kubernetes

For Ansible, Terraform, Helm, Kubernetes, OpenShift, Proxmox and Metal3:
- Run syntax/lint/format checks and render charts/templates with representative values.
- Validate RBAC least privilege; avoid cluster-admin, wildcard permissions and unnecessary service-account tokens.
- Use non-root containers, read-only root filesystems, dropped capabilities, seccomp and no privilege escalation where compatible.
- Set resource requests/limits, probes, disruption budgets and safe rollout/rollback behavior.
- Review NetworkPolicies, ingress exposure, TLS, host networking, hostPath and privileged pods.
- Pin production images by digest; verify signatures and provenance before admission/deployment.
- Check chart defaults, CRDs, hooks, upgrade/uninstall behavior, secret handling and namespace scoping.
- For Ansible: FQCN, idempotency, check mode, diff safety, no_log on secret-bearing tasks, validated variables, safe shell use, become scope and destructive-task guards.
- For Proxmox/API automation: narrowly scoped API tokens, explicit VM/tag/cluster allowlists, dry-run, destructive-action confirmation, bounded retries and rollback.
- Test unavailable APIs, partial deployments, stale state, insufficient permissions, timeouts, malformed input and rollback.

### E. CI/CD and GitHub Actions

- Set workflow and job permissions explicitly; default to contents: read.
- Pin third-party actions to full commit SHAs and review update provenance.
- Use minimal GITHUB_TOKEN permissions. Isolate package publishing, releases, deployments and auto-merge into separate jobs.
- Never expose secrets to untrusted pull requests or execute untrusted code on privileged self-hosted runners.
- Use ephemeral/clean runners or verified cleanup; isolate workspaces, Docker, caches, tool caches and network access.
- Avoid privileged pull_request_target patterns that check out or execute PR-head code.
- Prevent artifact/cache poisoning between trust levels.
- Add timeouts, concurrency controls, explicit checkout refs and safe shell quoting.
- Separate build/test from publish/deploy; publish only from protected branches/tags/environments after required checks.
- Require review for changes to workflows, CODEOWNERS, security policy and release configuration.
- Add dependency review, secret scanning, CodeQL/SAST and container/IaC scanning where appropriate.

### F. Supply chain

- Enable Dependabot or Renovate with lockfiles and bounded/grouped updates.
- Generate CycloneDX or SPDX SBOMs for release artifacts and images.
- Scan OS packages, language dependencies, base images, Helm dependencies and GitHub Actions.
- Set severity policy with exploitability/fix-availability context; document accepted exceptions with expiry.
- Pin base images and build tools; verify upstream checksums/signatures.
- Use reproducible builds where practical; sign releases/images with Cosign or equivalent.
- Produce provenance attestations and verify them before deployment.
- Link SBOM, scan report and provenance to the exact release digest.

## 5. Test strategy and quality gates

Use a risk-based test pyramid; do not chase an arbitrary coverage percentage while critical behavior is untested.

| Layer | Minimum expectation |
|---|---|
| Unit | Parsers, validators, policy decisions, permission checks, state transitions and error mapping |
| Negative/security | Unauthorized user, invalid/expired token, malformed input, traversal, injection, oversized payload, replay and rate limit |
| Integration | Database/API/message broker/Proxmox/Kubernetes interactions against fakes or disposable services |
| Contract | API schemas, CLI exit codes/output, config compatibility, event formats and engine adapters |
| IaC/render | Ansible syntax/lint/check mode; Helm lint/template; Kubernetes schema/policy validation |
| E2E/smoke | Critical user journeys and safe deployment/upgrade/rollback in ephemeral lab environments |
| Regression | One focused test for every fixed defect; reproduce first, fix second |
| Supply chain | SBOM creation, vulnerability scan, signature/provenance verification and release digest checks |

### CI gates

- Format, lint, static type checks and clean build.
- Unit tests with race detection where supported.
- Integration and contract tests for critical adapters and APIs.
- SAST/CodeQL, dependency review and secret scan.
- Container and IaC scans when those assets exist.
- Helm/Kubernetes/Ansible validation when applicable.
- Generated files verified against source.
- No publish/deploy after failed checks.
- Critical/high findings block releases unless a documented, time-limited exception is approved.

### Coverage policy

Measure line and branch coverage where supported, but prioritize auth, authorization, secrets, crypto, parsers, policy engines, network clients, destructive operations and release tooling. Add mutation testing to selected high-risk packages where practical. Every bug fix adds a regression test; every security control has a negative test proving the unsafe case is rejected. Avoid tests that mock away the security boundary.

## 6. Language-specific test discovery

Use the repository's own documented commands first; do not assume one test runner for all projects.

| Project family / examples | Checks to discover and run |
|---|---|
| Go: wireguard, terp, kubemox, sovereign-k8s | gofmt, go vet ./..., go test -race -count=1 ./..., build and cross-compile |
| Python: ansreview, vulnboard, labscout, helmreview | ruff, format check, type check if configured, pytest and coverage |
| Ansible/IaC: infra, shift-mox, metal3-sm-server | yamllint, ansible-lint, syntax-check all playbooks, unit tests, check-mode/render tests, shellcheck |
| Helm/Kubernetes: charts, nginx-ingress, permission-manager-k8s | helm lint, helm unittest, helm template, kubeconform/kube-linter/Polaris, policy tests |
| Web/Node: ansreview, terp and website projects | lockfile install, typecheck, unit/component tests, lint, production build and dependency audit |
| Containers | build, Hadolint, Trivy/Grype, non-root runtime test, SBOM and digest verification |
| Shell/system | ShellCheck, bash -n, Bats tests and installer/upgrade tests |
| Forks/upstream mirrors | upstream test suite plus local patch tests; track patch delta and avoid unrelated changes |

## 7. Execution roadmap

### Phase 0 — Baseline (read-only)

- [ ] Refresh and paginate the complete repository inventory.
- [ ] Classify each repo: active original, active fork, archived, mirror, experiment or duplicate.
- [ ] Identify production-facing and privileged automation repositories.
- [ ] Run secret/history scans and workflow inventory without changing source.
- [ ] Map runner trust, secrets, environments and package/release permissions.
- [ ] Create per-repository reports; make no source changes during baseline collection.

**Exit:** 100% of repositories inventoried and risk-tiered; P0 candidates escalated.

### Phase 1 — Contain critical risk

- [ ] Resolve confirmed exposed credentials through human-approved rotation.
- [ ] Remove untrusted code from privileged/persistent self-hosted runner paths.
- [ ] Split test and publish jobs; scope write permissions to the smallest possible job.
- [ ] Fix confirmed critical authorization, injection or destructive-scope bugs.
- [ ] Add regression tests before closing each P0/P1 finding.

**Exit:** No unresolved confirmed P0; P1 items fixed or covered by an owner-approved exception.

### Phase 2 — Secure the supply chain

- [ ] Pin actions and build dependencies.
- [ ] Add dependency review and automated update PRs.
- [ ] Add secret scanning, SAST, IaC and container scanning where applicable.
- [ ] Generate SBOMs and attestations for release artifacts.
- [ ] Sign images/releases and verify signatures before deployment.
- [ ] Protect release tags/environments and enforce required checks.

**Exit:** Every maintained release-producing repo has an enforced artifact trust path.

### Phase 3 — Test and application hardening

- [ ] Add unit tests around high-risk logic.
- [ ] Add negative tests for auth, permissions, validation and failure handling.
- [ ] Add disposable integration tests for external APIs and stateful components.
- [ ] Add safe E2E smoke/upgrade/rollback tests for infrastructure projects.
- [ ] Remove flaky/skipped tests or track each skip with an owner and expiry date.
- [ ] Establish coverage baselines and trend reporting.

**Exit:** Every maintained repository has repeatable CI tests appropriate to its risk and language.

### Phase 4 — Continuous prevention

- [ ] Add SECURITY.md, reporting instructions and security ownership.
- [ ] Add CODEOWNERS for workflow, release, auth and infrastructure paths.
- [ ] Add threat model and secure deployment/rollback documentation.
- [ ] Schedule recurring dependency, secret, image and configuration scans.
- [ ] Track remediation SLAs and accepted-risk expiry dates.
- [ ] Repeat the account review quarterly and after major architecture changes.

**Exit:** Security checks are continuous, observable and owned.

## 8. AI coding-agent execution contract

For each repository, the agent must:

1. Read README, contribution guide, license, security policy, workflows, manifests, build files, tests and deployment docs.
2. Record current branch and commit SHA. Never work directly on the default branch.
3. Establish a clean baseline by running existing tests and linters before changes.
4. Inspect the complete relevant code path for every finding. Search results and README claims are leads, not proof.
5. Record exact file/line evidence, severity and confidence. Separate confirmed issues from hypotheses.
6. Propose a minimal patch and regression tests; explain compatibility and operational impact.
7. Implement one logical fix per branch/commit. Avoid unrelated dependency bumps and refactors.
8. Run targeted tests, full relevant tests, static checks and build; record exact commands and results.
9. Review the diff for secrets, generated-file churn, weakened tests, new permissions and unrelated changes.
10. Open a PR or leave a branch for human review. Never merge, deploy, publish, destroy or rotate secrets without explicit approval.

### Hard prohibitions

- Never print or commit discovered secret values.
- Never run destructive commands against real infrastructure during review.
- Never disable a security check merely to make CI green.
- Never suppress a finding without evidence and an expiring exception.
- Never upgrade major dependencies blindly or rewrite upstream forks wholesale.
- Never claim a test passed unless it actually ran and its exit status was checked.
- Never claim a vulnerability is confirmed from a filename, README, scanner label or workflow snippet alone.

## 9. Initial repository inventory (71 accessible repositories)

Refresh this list before execution. It includes repositories that may be forks, mirrors or archived; presence does not imply that every repository is an original maintained project.

- unrealircd-wc-k8s
- powerdns-resolver
- powerdns-resolver-k8s
- wp01-irc-k8s
- minecraft-wp02-k8s
- services-wp
- services-wp-k8s
- wp02-irc
- wp02-irc-k8s
- minecraft-wp01
- minecraft-wp01-k8s
- webserverek
- sftp
- webserverekwrodpress
- discloud-platform
- wp-irc-image
- wp-irc-ngn-k8s
- Personal-Website
- goacmealleeninkt
- charts
- toolz
- pdns-resolver
- ProxmoxVE-Local
- Test-bio-pipeline-check
- bio-check-suite
- DevScripts
- berend
- docpipe
- local-autofix
- Penlocal-lite
- Emby-Prune
- ansreview
- ekhosting-platform
- csf-firewall
- neighbourhood-radar
- ProxLB
- webservertixwaves
- Shiftmox
- helmreview
- teleport-repo
- teleport
- igc-nvm-checksum
- log2ram
- ingress-nginx
- nginx-ingress
- shift-mox
- wireguard
- keycloak
- nzbforge
- janwiebe-eu
- keycloak-config-cli
- fixplan
- permission-manager-k8s
- infra
- discloud-website
- netbox-software-discovery
- labscout
- pbs-synology
- lorekeeper
- vulnboard
- kubemox
- greenlight
- ha-ir-learner
- terp
- sovereign-k8s
- metal3-sm-server
- arr-dashboard
- jwklijnsma
- voice
- aurora-junkies
- cdn

## 10. Per-repository report format

Create SECURITY-REVIEW.md (or update an existing review without destroying history) with:
- Repository metadata and reviewed commit SHA/date.
- Scope and components inspected.
- Test commands, environment and exact pass/fail/skip counts.
- Findings table: ID, severity, confidence, file:line, evidence, impact, fix, regression test and status.
- Controls present and controls missing.
- Risk rating and rationale.
- Remediation order and acceptance criteria.
- Explicit limitations: unavailable secrets, production systems, external services or unrun E2E.

Maintain an account-level summary linking all reports. Close a finding only after its regression test and required CI gates pass.

**Initial execution order:** infra, terp, wireguard, sovereign-k8s, shift-mox, kubemox, metal3-sm-server, ansreview and vulnboard; then remaining maintained repositories by exposure and privilege. Classify upstream forks and archived repositories separately before modifying them.
