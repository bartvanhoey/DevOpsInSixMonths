[← Week 14](../week-14/week-14-gitops-with-argo-cd.md) | [Overview](../../README.md) | [My notes](week-15-notes.md) | [Exercises](week-15-exercises.md) | [Week 16 →](../week-16/week-16-pipeline-to-cluster.md)

# Week 15 - Secrets and supply-chain security

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Keep secrets out of Git while still doing GitOps, and be able to prove what you ship: scan, build, sign, and make the cluster verify the signature.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-15-exercises.md](week-15-exercises.md); your results and write-ups go in [week-15-notes.md](week-15-notes.md).

**Reading:**

- The [SOPS documentation](https://getsops.io/docs/) (age section) and the [age documentation](https://github.com/FiloSottile/age).
- The [Sealed Secrets](https://github.com/bitnami-labs/sealed-secrets) project documentation (overview, to compare).
- The Sigstore documentation for cosign: [signing and verifying](https://docs.sigstore.dev/cosign/signing/overview/), with a key pair.
- The [Kyverno documentation](https://kyverno.io/docs/): policies, validate rules and `verifyImages`.
- The Kubernetes documentation: [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/), [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/), [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
- The [SLSA](https://slsa.dev/) specification overview and the NuGet documentation on [auditing packages for vulnerabilities](https://learn.microsoft.com/en-us/nuget/concepts/auditing-packages).
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša): the chapters on Secrets and security.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Why not Secrets in Git; SOPS with age | 1.5 h | 1 |
| 2 | Secrets with Argo CD; Sealed Secrets, External Secrets, Vault | 1 h | 2 |
| 3 | Scanning: secrets, dependencies, images, SBOM | 1.5 h | 3 |
| 4 | Signing with cosign; Kyverno admission policy | 1.5 h | 4 |
| 5 (weekend) | Pod Security, NetworkPolicy, pipeline stage, demo | 2 h | 5 + deliverable |

## Session 1: Secrets and SOPS with age (Exercise 1)

- **Why Kubernetes Secrets in Git are not OK:** a Secret is only base64-encoded, not encrypted. Anyone with read access to the repository, its clones, its backups and its history can read it, and removing it later does not remove it from history. A leaked secret must be rotated, not just deleted.
- **The goal:** values are encrypted in Git, reviewers can still see which keys changed, and only the cluster (and you) can decrypt.
- **SOPS** encrypts the values of YAML, JSON, env and ini files and leaves the keys readable. **age** is a small modern encryption tool that SOPS can use instead of GPG or a cloud KMS.
- **Basic flow:**

```bash
age-keygen -o age.key            # prints the public key; keep age.key secret, out of Git
export SOPS_AGE_KEY_FILE=$PWD/age.key
sops --encrypt --in-place secret.yaml
sops secret.yaml                 # opens decrypted in your editor, re-encrypts on save
sops --decrypt secret.yaml | kubectl apply -f -
```

- **`.sops.yaml`** in the repo root holds the rules, so nobody has to pass flags: a `creation_rules` entry with a `path_regex`, the age public key(s) as recipients, and an `encrypted_regex` such as `^(data|stringData)$` so only the secret values are encrypted and the rest of the manifest stays readable. Check the SOPS documentation for the exact syntax of your version.
- **Key handling:** the age private key is the real secret now. Back it up outside Git (password manager). Add more than one recipient (yours and the cluster's) so you can rotate. Plan for key rotation (`sops updatekeys`).
- **Pitfall:** commit only encrypted files. A pre-commit check (session 3) catches the day you forget.

**Write down:** where the age private key lives, who has it, and how you would rotate it.

## Session 2: Decrypting in the cluster (Exercise 2)

- **With Argo CD you have to decide where decryption happens.** Argo CD renders manifests in its repo-server; it does not decrypt SOPS files by itself. Options and trade-offs:
  - **KSOPS (Kustomize plugin):** the repo-server runs a Kustomize plugin that decrypts at render time. Works with Kustomize, but you must customise the repo-server (extra binaries via an init container or custom image, the age key mounted as a Secret, Kustomize build options enabling plugins). The decrypted secret exists in the repo-server's memory and in the cluster, and the age key is a powerful secret in the cluster. Check the KSOPS and Argo CD documentation for the current setup; it changes between versions.
  - **helm-secrets:** the same idea for Helm charts (encrypted values files). Same repo-server customisation, and Argo CD needs to be configured to allow the plugin's value-file schemes.
  - **Flux:** decrypts SOPS natively in its kustomize controller. A real advantage of Flux if secrets are your main concern.
  - **Sealed Secrets:** a controller in the cluster holds a private key; you encrypt with `kubeseal` into a `SealedSecret` that only that cluster can decrypt. No Argo CD customisation, and encryption is cluster-specific. Trade-offs: you cannot easily read or edit the plaintext later, the controller key must be backed up (lose it and you lose the secrets), and a secret is tied to one cluster.
  - **External Secrets Operator or Vault (overview):** Git holds only a reference; the operator fetches the value from a secret store (Vault, a cloud secret manager) into a Secret. Best for central rotation and audit, but you must run and secure the store. Beyond the scale of this lab, but know the pattern.
- **Recommendation for this lab:** SOPS with age and KSOPS (or helm-secrets) if you want to understand the mechanics; Sealed Secrets if you want the least moving parts. Pick one, document why.
- **Remember:** whichever you choose, the result is still a normal Kubernetes Secret in etcd. Restrict who can read Secrets with RBAC, and consider encryption at rest for etcd (see the k3s documentation on secrets encryption).

**Write down:** your choice, the trade-off you accepted, and how a new cluster gets the decryption key.

## Session 3: Scanning (Exercise 3)

- **Secret scanning:** `gitleaks` finds committed secrets by pattern. Use it two ways: as a pre-commit hook (so secrets never reach a commit) and as a pipeline step (so a skipped hook is still caught). Command names changed between gitleaks versions, so check `gitleaks --help` for the current scan commands. If a real secret is found: rotate it first, then clean the history.
- **Dependency scanning for .NET:**
  - `dotnet list package --vulnerable --include-transitive` lists known vulnerable packages, including indirect ones.
  - **NuGet audit** runs during restore (enabled by default in recent SDKs) and emits warnings (NU1901 to NU1904 by severity). Configure it with the MSBuild properties `NuGetAudit`, `NuGetAuditMode` (for example to include transitive packages) and `NuGetAuditLevel`; and escalate selected warnings to errors with `WarningsAsErrors`. Check the NuGet documentation for exact names and defaults for your SDK.
- **Image scanning (recap from week 5):** `trivy image --severity HIGH,CRITICAL --exit-code 1 IMAGE` fails a pipeline on serious findings. Trivy also scans the filesystem and configuration (`trivy fs`, `trivy config`). Scanners produce noise: use `.trivyignore` entries with a reason and an expiry date, not a blanket ignore.
- **SBOM (Software Bill of Materials):** a list of what is inside an artifact. `syft IMAGE -o cyclonedx-json` (or `spdx-json`) generates it; Trivy can also generate and scan SBOMs. Store the SBOM with the image (as a pipeline artifact or an attestation). An SBOM answers "are we affected?" when the next big vulnerability is announced.
- **Pitfall:** scan the exact image you will deploy (by digest), not a rebuilt one.

**Write down:** your pipeline's fail thresholds for secrets, dependencies and images.

## Session 4: Signing and admission policy (Exercise 4)

- **Why sign:** a registry tag can be overwritten, and a registry can be compromised. A signature proves "this exact digest was built and approved by us".
- **cosign** (Sigstore) signs images and stores the signature in the registry next to the image.
  - **Key pair (use this on-prem):** `cosign generate-key-pair` creates `cosign.key` (encrypted with a password) and `cosign.pub`. The pipeline signs with the private key from a secret store; verifiers use the public key.
  - **Keyless:** uses short-lived certificates tied to an OIDC identity and a transparency log; no keys to manage, but it relies on public Sigstore infrastructure and an identity provider your pipeline can use. Usually not available for an on-prem pipeline, so know the idea and use a key pair.
  - Sign the **digest**, not a tag: `cosign sign --key cosign.key REGISTRY/IMAGE@sha256:DIGEST`, verify with `cosign verify --key cosign.pub REGISTRY/IMAGE@sha256:DIGEST`. Command behaviour and flags differ between cosign major versions (storage of signatures and attestations changed), so check the release notes and `--help` of the version you install, and pin it. Your registry must support the OCI artifacts cosign uses; a plain `registry:2` does for signatures.
  - You can also attach the SBOM as an attestation with `cosign attest`.
- **Kyverno** is a Kubernetes-native policy engine (admission controller). Policies are YAML, not a new language. A `ClusterPolicy` has rules that can **validate** (reject), **mutate** or **generate**, and **verify images** against signatures.
  - Typical starter policies: require `runAsNonRoot`, disallow the `latest` tag, require resource requests and limits, and `verifyImages` with your public key.
  - Start in **audit** mode (report only), look at the policy reports, fix what is flagged, then switch to **enforce**. The field name for this has changed between Kyverno versions; check the current documentation for the exact field.
  - Exclude system namespaces (`kube-system`, `argocd`, `kyverno`) or you will lock yourself out. Test on a spare namespace first.
  - Kyverno runs several pods; check memory use on the Pi, and confirm its images run on arm64.
- **Alternatives:** Gatekeeper with OPA (Rego language), and the built-in ValidatingAdmissionPolicy in newer Kubernetes releases. Know they exist.

**Write down:** the digest you signed and the `cosign verify` output.

## Session 5 (weekend): Pod Security, NetworkPolicy, pipeline and demo (Exercise 5)

- **Pod Security Standards:** three levels (`privileged`, `baseline`, `restricted`) enforced by the built-in Pod Security admission through namespace labels (`pod-security.kubernetes.io/enforce`, `audit`, `warn`). Start with `warn` and `audit` to see what would break; a .NET app with a non-root user, `readOnlyRootFilesystem`, dropped capabilities and `allowPrivilegeEscalation: false` fits `restricted`.
- **NetworkPolicy basics:** by default every pod can talk to every pod. A policy selects pods and allows listed traffic; the usual pattern is a default-deny ingress policy per namespace and then explicit allows (ingress controller to app, app to database). k3s ships an embedded network policy controller, so policies should be enforced out of the box; **verify it** with a test: apply a deny policy and confirm a connection that should be blocked is blocked. Remember to allow DNS and traffic from Traefik.
- **SLSA (overview):** a framework of levels for build integrity: scripted builds, builds on a hosted or controlled service, provenance (a signed record of what built what from which source), and hardened builds. Your signed, pipeline-built, SBOM-attached image with Git-based config is a reasonable first step; know what provenance adds.
- **The pipeline stage:** in the Azure DevOps pipeline: secret scan, dependency audit, build, image scan, SBOM, push, sign. Fail fast on the cheap checks first.
- **Demo:** show Kyverno rejecting an unsigned image and an image running as root.

## Deliverable

Secrets encrypted in Git and decrypted in the cluster (SOPS with age or Sealed Secrets), a pipeline with stages for scanning, building and signing the image, and a Kyverno policy set that rejects an unsigned image and a root-running image in a recorded demonstration.

## What you should be able to explain at the end of the week

- Why a Kubernetes Secret in Git is a leak, and how SOPS or Sealed Secrets solve it with their trade-offs.
- Where the decryption key lives and what happens if it is lost.
- What secret, dependency and image scanning each catch, and what an SBOM is for.
- What cosign signs, why the digest matters, and key pair versus keyless.
- What Kyverno does at admission and why you start in audit mode.
- What Pod Security Standards and NetworkPolicy add.

---

[← Week 14](../week-14/week-14-gitops-with-argo-cd.md) | [Overview](../../README.md) | [My notes](week-15-notes.md) | [Exercises](week-15-exercises.md) | [Week 16 →](../week-16/week-16-pipeline-to-cluster.md)
