[← Week 15 - Secrets and supply-chain security](week-15-secrets-and-supply-chain-security.md) | [My notes](week-15-notes.md)

# Week 15 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-15-secrets-and-supply-chain-security.md).

**Lab note:** the tools (`sops`, `age`, `cosign`, `syft`, `trivy`, `gitleaks`, Kyverno) all publish arm64 builds, but check each project's release page for your version. Kyverno plus Argo CD on an 8 GB Pi is tight: watch `kubectl top nodes`, and run Kyverno with its default settings only. If you use a local registry from week 5, it must be reachable from both the pipeline agent and the cluster.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Encrypt a secret with SOPS and age | 1 |
| 2 | Decrypt in the cluster through Argo CD | 2 |
| 3 | Scan: secrets, dependencies, image, SBOM | 3 |
| 4 | Sign an image and verify it with Kyverno | 4 |
| 5 | Pod Security, NetworkPolicy and the pipeline stage | 5 |

## Exercise 1: Encrypt a secret with SOPS and age

**Task:**

1. Generate an age key pair and store the private key outside Git (password manager) with a copy in a file that is listed in `.gitignore`.
2. Create `.sops.yaml` with a rule for `k8s/**/secrets/*.yaml` that encrypts only `data` and `stringData`.
3. Write a Kubernetes Secret manifest with a fake password, encrypt it in place, commit it, and view the diff after you change the value.
4. Decrypt it and apply it to a test namespace.

```bash
age-keygen -o age.key
echo 'age.key' >> .gitignore
sops --encrypt --in-place k8s/blazor/secrets/db-secret.yaml
git diff
sops --decrypt k8s/blazor/secrets/db-secret.yaml | kubectl apply -n blazor-dev -f -
```

**Done when:**

- `grep -i password k8s/blazor/secrets/db-secret.yaml` shows only an `ENC[...]` value, not the plaintext.
- `kubectl get secret db-secret -n blazor-dev -o jsonpath='{.data.password}' | base64 -d` gives the original value.
- `git log -p` for the file contains no plaintext at any commit.

**Hints:**

- Use `export SOPS_AGE_KEY_FILE=...` so `sops` finds your private key. Without it, decryption fails with a message about missing keys.
- If `sops` says no matching creation rule, check the `path_regex` against the file's path relative to the repo root.
- Never test with a real password.

**Stretch:** add a second age recipient (a second key pair), run `sops updatekeys` on the file and prove that either key alone can decrypt it.

## Exercise 2: Decrypt in the cluster through Argo CD

**Task:**

1. Choose one approach and document the choice: KSOPS or helm-secrets with Argo CD, or Sealed Secrets.
2. Implement it for one secret of the Blazor app: put the age private key (or the Sealed Secrets key) in the cluster only as a Secret or controller key, never in Git.
3. Let Argo CD deploy the app and see the Secret created from the encrypted file in Git.
4. Change the encrypted value in Git (re-encrypt), push, and see the Secret update.

```bash
kubectl -n argocd get pods
kubectl -n blazor-dev get secret db-secret -o yaml | head -20
argocd app get blazor-dev
```

**Done when:**

- The Argo CD application is `Synced` and `Healthy` and the Secret exists in the cluster with the right (decrypted) value.
- No plaintext secret and no age private key is in Git.
- A short `docs/secrets.md` in the lab repo explains the flow, where the key is, how to rotate it and what happens on a rebuild (link it from the runbook).

**Hints:**

- For KSOPS or helm-secrets you must customise the Argo CD repo-server (binaries, the key as a mounted Secret, environment variable for the age key file, Kustomize plugin options). Read the current KSOPS and Argo CD documentation, and expect to restart the repo-server.
- With Sealed Secrets: install the controller, fetch its public certificate and use `kubeseal` to produce a `SealedSecret`. Back up the controller's private key, or you cannot recover on a rebuild.
- If a decrypted app turns `Degraded` with a decryption error, look at the repo-server logs: `kubectl -n argocd logs deploy/argocd-repo-server`.

**Stretch:** try the second approach for another secret and write down which one you would choose for a team and why.

## Exercise 3: Scan: secrets, dependencies, image, SBOM

**Task:**

1. Install `gitleaks` as a pre-commit hook (with the `pre-commit` tool or a plain Git hook) and prove it blocks a commit containing a fake secret.
2. For the Blazor solution: run the dependency check and enable NuGet audit settings in the project.
3. Scan the app image with Trivy and generate an SBOM with Syft.
4. Record which findings you fix and which you accept (with reason).

```bash
gitleaks --help                        # check the current scan subcommands for your version
dotnet list package --vulnerable --include-transitive
trivy image --severity HIGH,CRITICAL --exit-code 1 REGISTRY/blazor:TAG
syft REGISTRY/blazor:TAG -o cyclonedx-json > sbom.cdx.json
jq '.components | length' sbom.cdx.json
```

**Done when:**

- A commit with a fake token (for example a string in the format of a well-known API key) is rejected by the hook, and removing it lets the commit pass.
- `dotnet list package --vulnerable --include-transitive` output is in your notes, with each finding fixed or accepted.
- The Trivy run's exit code is what you expect (non-zero if serious findings exist), and `sbom.cdx.json` has a component count.

**Hints:**

- Use an obviously fake secret that still matches a pattern. Do not commit real credentials "just to test".
- To make NuGet audit stricter, check the NuGet documentation for `NuGetAuditMode` and how to treat audit warnings as errors.
- `.trivyignore` entries need a reason in a comment above them.
- On the Pi or in an arm64 image, scan the arm64 variant: `trivy image --platform linux/arm64 ...`, and check the flag in `trivy image --help`.

**Stretch:** feed the SBOM into Trivy (`trivy sbom`) and confirm the findings match the image scan.

## Exercise 4: Sign an image and verify it with Kyverno

**Task:**

1. Generate a cosign key pair, and keep `cosign.key` out of Git. Push an image to your registry and note its digest.
2. Sign the image by digest and verify it with the public key.
3. Install Kyverno (use the current release's install method from its documentation, with a pinned version) and add three policies: `verifyImages` with your public key, `runAsNonRoot` and disallow `latest`. Start in audit mode, read the policy reports, then switch to enforce.
4. Demonstrate: deploy the signed non-root image (accepted), an unsigned image (rejected) and an image that runs as root (rejected). Save the rejection messages.

```bash
cosign generate-key-pair
DIGEST=$(docker buildx imagetools inspect REGISTRY/blazor:TAG --format '{{json .Manifest.Digest}}' | tr -d '"')
cosign sign --key cosign.key REGISTRY/blazor@$DIGEST
cosign verify --key cosign.pub REGISTRY/blazor@$DIGEST
kubectl get clusterpolicy
kubectl get policyreport -A
```

**Done when:**

- `cosign verify` succeeds for the signed digest and fails for an image you never signed.
- Applying an unsigned image to the enforced namespace is rejected with a Kyverno message, and so is a root-running one.
- `kube-system`, `argocd` and `kyverno` are excluded, and Argo CD keeps working.

**Hints:**

- Check the cosign release you installed: signing and verification flags and where signatures are stored changed between major versions. Use `cosign sign --help`.
- A multi-arch image has an index digest and one digest per platform; sign the index digest you deploy by.
- For `verifyImages`, the public key goes in the attestor entry of the policy; the exact schema is in the Kyverno documentation for your version. Use `kubectl explain clusterpolicy.spec.rules` if the CRD is installed.
- Kyverno's enforce/audit field name differs between versions: check the docs.
- Keep a way out: if you lock yourself out, delete the policy (`kubectl delete clusterpolicy NAME`) or scale down the Kyverno admission controller.

**Stretch:** attach the SBOM from exercise 3 with `cosign attest` and write a Kyverno rule that requires it.

## Exercise 5: Pod Security, NetworkPolicy and the pipeline stage

**Task:**

1. Label the app namespace with Pod Security `warn` and `audit` set to `restricted`, fix what the warnings tell you (non-root user, no privilege escalation, dropped capabilities, seccomp profile) and then set `enforce`.
2. Add a default-deny ingress NetworkPolicy and explicit allows (Traefik to the app, app to its database). Verify enforcement on k3s with a test pod.
3. Extend the Azure DevOps pipeline (from week 2/5 templates) with stages: gitleaks, dependency audit, build and push by digest, Trivy scan, Syft SBOM, cosign sign. The private key and its password come from secret variables or a secret library.
4. Run the pipeline and confirm the signed image is accepted by the cluster.

```bash
kubectl label ns blazor-dev pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted
kubectl -n blazor-dev run nettest --rm -it --image=busybox:stable --restart=Never -- wget -qO- -T 3 http://blazor
kubectl -n blazor-dev get networkpolicy
```

**Done when:**

- Deploying a pod that violates `restricted` is rejected (after `enforce`), and the app itself passes.
- With the default-deny policy, the test pod's request is blocked (times out) while traffic through the ingress still works; removing the policy makes the test pod succeed again.
- The pipeline run has all scan stages, a published SBOM artifact and a signed image; the secret key never appears in logs.

**Hints:**

- If the policy seems not to be enforced, check the k3s documentation for its network policy controller and whether it was disabled in your k3s configuration. Verify with the test above rather than assuming.
- Allow DNS egress if you also add egress policies, or name resolution breaks.
- Map secret variables explicitly into the `env:` of the signing step, and use `COSIGN_PASSWORD` for the key password; check the cosign docs for the variable name in your version.
- The pipeline must sign the digest returned by the push, not the tag.

**Stretch:** write a short SLSA-style note in `docs/supply-chain.md`: what your pipeline proves today (source, builder, digest signed) and what would need to be added for provenance.
