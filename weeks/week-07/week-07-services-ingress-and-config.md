[← Week 6](../week-06/week-06-k3s-and-the-kubernetes-basics.md) | [Overview](../../README.md) | [My notes](week-07-notes.md) | [Exercises](week-07-exercises.md) | [Week 8 →](../week-08/week-08-probes-resources-and-scheduling.md)

# Week 7 - Services, Ingress and configuration

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Expose the Blazor app by hostname over HTTPS through Ingress, and feed it configuration from a ConfigMap and a Secret instead of baking it into the image.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-07-exercises.md](week-07-exercises.md); your results and write-ups go in [week-07-notes.md](week-07-notes.md). Session 5 is the weekend session.

**Reading:**

- Kubernetes documentation (official, free): the Concepts pages on [Services](https://kubernetes.io/docs/concepts/services-networking/service/), [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/), [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) and [Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/), [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).
- K3s documentation: the page on [networking](https://docs.k3s.io/networking) (bundled Traefik, ServiceLB) and on [Helm and add-on manifests](https://docs.k3s.io/helm).
- cert-manager documentation: [Getting Started](https://cert-manager.io/docs/getting-started/) and the [ACME issuer](https://cert-manager.io/docs/configuration/acme/) pages (HTTP-01 and DNS-01).
- ASP.NET Core documentation: [Configuration](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/configuration/) (environment variables provider) and ["Configure ASP.NET Core to work with proxy servers and load balancers"](https://learn.microsoft.com/en-us/aspnet/core/host-and-deploy/proxy-load-balancer).
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša): the chapters on Services and on ConfigMaps and Secrets.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Service types and cluster DNS | 1.5 h | 1 |
| 2 | Ingress with Traefik, host and path routing | 1.5 h | 2 |
| 3 | TLS with cert-manager | 1.5 h | 3 |
| 4 | ConfigMaps, Secrets and ASP.NET Core configuration | 1 h | 4 |
| 5 (weekend) | Forwarded headers and the full deliverable | 1.5-2 h | 5 + deliverable |

## Session 1: Services and cluster DNS (Exercise 1)

- **Why Services exist:** Pods are replaced and get new IPs. A Service gives a stable virtual IP and DNS name and load-balances over the Pods that match its label selector. The matching Pods that are Ready appear as endpoints (`kubectl get endpointslices`).
- **Service types:**
  - **ClusterIP** (default): reachable only inside the cluster.
  - **NodePort:** also opens a port (default range 30000-32767) on every node. Useful for quick tests, not for production.
  - **LoadBalancer:** asks the environment for an external IP. On a cloud this provisions a cloud load balancer. On k3s the bundled **ServiceLB** (formerly klipper-lb) runs a small Pod on each node that forwards the service port from the node's IP, so `EXTERNAL-IP` shows the node IP. That is how Traefik becomes reachable on ports 80 and 443 of the Pi.
  - **ExternalName:** a DNS alias (CNAME) to an outside name.
- **Cluster DNS:** CoreDNS answers for `<service>.<namespace>.svc.cluster.local`. From a Pod in the same namespace the short name `myapp` works; from another namespace use `myapp.<namespace>`.
- **The ndots pitfall:** Pod `/etc/resolv.conf` has `search` domains and `options ndots:5`. A name with fewer than 5 dots (like `api.example.com`) is first tried with every search suffix, so one lookup becomes several, and failures or slowness in DNS multiply. A trailing dot (`api.example.com.`) marks a fully qualified name and skips the search list.
- **Debugging tools:** run a throwaway Pod with a shell and DNS tools (`kubectl run`), then `nslookup` or `getent hosts`, and `kubectl exec ... -- cat /etc/resolv.conf`. Slim .NET images have no `nslookup`, which is why you bring your own debug Pod.
- **Pitfalls:**
  - A selector that does not match the Pod labels gives a Service with no endpoints.
  - `port` (what the Service listens on), `targetPort` (what the container listens on) and the container's real port are three separate numbers.
  - Blazor Server needs WebSockets (SignalR), so a Service with plain HTTP is fine, but all requests of one circuit should reach the same Pod once you scale beyond one replica (see session 5).

**Write down:** the Service type of Traefik in `kube-system` and its `EXTERNAL-IP`, and the three search domains in a Pod's `resolv.conf`.

## Session 2: Ingress with Traefik (Exercise 2)

- **Ingress** is an API object with HTTP routing rules (host and path to a Service). An **Ingress controller** is the program that implements them. k3s bundles **Traefik** and an IngressClass named `traefik`. Check the Traefik version your k3s release ships; it changes between releases.
- **Rules:** host-based routing (`blazor.lab.example` to one Service) and path-based routing (`/api` to another). `pathType` is `Prefix` or `Exact` (or controller-specific).
- **Traefik has its own CRDs** (IngressRoute, Middleware). Plain `Ingress` is portable and enough for this week. Look at Middleware once, for example for redirecting HTTP to HTTPS, and note that it ties your manifests to Traefik.
- **Customizing k3s add-ons:** the bundled Traefik is installed from a Helm chart manifest. Change its settings with a `HelmChartConfig` resource, not by editing the generated manifest, which k3s overwrites.
- **Getting a name to resolve at home:** add the hostname to `/etc/hosts` in WSL2 (and in Windows if you browse from there), or add a local DNS record in your router. No public DNS is needed for plain HTTP.
- **Pitfalls:**
  - 404 from Traefik means no rule matched (wrong host header or IngressClass). 502 or 503 means the rule matched but the backend has no ready endpoints.
  - Test with `curl -H "Host: blazor.lab.example" http://<pi-ip>/` to separate DNS problems from routing problems.
  - WSL2 has its own network. Make sure the Pi's IP is reachable from WSL2 and not shadowed by a stale `/etc/hosts` entry.

**Write down:** the Ingress YAML that works, and one `curl -v` showing the Host-header routing.

## Session 3: TLS with cert-manager (Exercise 3)

- **cert-manager** is a controller that requests and renews certificates. Install it from its official manifest or Helm chart (use the current release; follow its installation page). Key resources: `Issuer` / `ClusterIssuer` (who signs), `Certificate` (what you want), and the Secret it writes (`tls.crt`, `tls.key`).
- **Ingress integration:** annotate the Ingress with `cert-manager.io/cluster-issuer: <name>` and add a `tls:` section with the host and a `secretName`. cert-manager creates the Certificate for you ("ingress-shim").
- **Let's Encrypt (ACME):** always start with the **staging** directory (look up its address in the Let's Encrypt docs). Staging certificates are not trusted by browsers, but the rate limits are generous. Switch to production only when the flow works.
- **What a home network needs.** ACME has to prove you control the name:
  - **HTTP-01:** Let's Encrypt connects to your host on port 80 from the internet. Needs a public DNS name pointing at your public IP and a port forward on your router. Does not work for wildcard certificates.
  - **DNS-01:** cert-manager creates a TXT record at your DNS provider through its API. Works for a Pi that is not reachable from the internet and for wildcards, but needs a domain you own and a DNS provider with API support (check the cert-manager docs for the supported providers).
  - **No public domain at all:** use a `selfSigned` ClusterIssuer to create your own CA, then a `ca` ClusterIssuer that signs with it. Browsers will not trust it until you import the CA certificate on your machine, which is fine for a lab and teaches the same mechanics.
- **Debugging chain:** `Certificate` -> `CertificateRequest` -> `Order` -> `Challenge`. `kubectl describe` on each shows the failure. Most failures are DNS or reachability.
- **Pitfalls:**
  - Do not mix up the staging and production issuer names. Delete the Secret and the Certificate to force a re-issue.
  - Pi clock skew breaks TLS validation; `timedatectl` should show it is synchronized.
  - Let's Encrypt production has rate limits; hitting them locks you out for days.

**Write down:** which challenge type you chose and why, and the output of `kubectl get certificate`.

## Session 4: ConfigMaps, Secrets and ASP.NET Core (Exercise 4)

- **ConfigMap:** non-secret key-value data or whole files. **Secret:** the same API for sensitive values, but only **base64 encoded**, not encrypted. Anyone with read access to Secrets (or to etcd, or to a backup) can decode them. Encryption at rest is a separate cluster setting; k3s supports it (see its secrets encryption docs). Real secret management comes in week 15; until then never commit Secret manifests with real values.
- **Two ways to consume:**
  - **Environment variables** (`env` with `valueFrom`, or `envFrom`): simple, fixed at Pod start. Changing the ConfigMap does not change running Pods.
  - **Volume mounts:** files in a directory; the kubelet updates mounted files eventually (not instantly), except when you use `subPath`, which never updates. ASP.NET Core can reload JSON files with `reloadOnChange`, but most teams just restart the Pods.
- **Rollout on change:** Deployments do not restart when a ConfigMap changes. Common fixes: a hash of the config in a Pod annotation (Helm does this in week 10), or `kubectl rollout restart deployment/<name>`.
- **Immutable** ConfigMaps and Secrets (`immutable: true`) protect against accidental edits and reduce API server load. To change one you create a new one with a new name and update the Deployment.
- **ASP.NET Core mapping:** the environment variable configuration provider turns a double underscore into the section separator. `ConnectionStrings__Default` maps to `ConnectionStrings:Default`, and `Logging__LogLevel__Default` to `Logging:LogLevel:Default`. Use `__` because a colon is not valid in env var names in many shells. Env vars override `appsettings.json`.
- **Creating them:** `kubectl create configmap ... --from-literal` and `--from-file`, `kubectl create secret generic ...`, or YAML. Use `--dry-run=client -o yaml` to generate YAML to edit.
- **Pitfalls:**
  - `echo "value" | base64` includes a newline; use `echo -n`. Use `stringData` in YAML to avoid hand-encoding.
  - Secret values appear in `kubectl describe pod` only as references, but `kubectl get secret -o yaml` shows the base64 value. RBAC on Secrets matters.
  - Do not put secrets in container args; they show up in process lists.

**Write down:** which settings of the Blazor app belong in a ConfigMap and which in a Secret.

## Session 5 (weekend): Forwarded headers and the full deliverable (Exercise 5)

- **Behind a proxy the app sees the proxy, not the client.** Traefik terminates TLS and talks plain HTTP to the Pod. Without correction ASP.NET Core sees `http` as scheme and the Pod or Traefik IP as the client. Effects: wrong absolute URLs and redirects, broken HTTPS redirection loops, wrong client IPs in logs, OAuth/OIDC redirect URI mismatches.
- **The fix:** the Forwarded Headers middleware reads `X-Forwarded-For`, `X-Forwarded-Proto` and `X-Forwarded-Host`. Call `app.UseForwardedHeaders()` early in the pipeline with `ForwardedHeaders` set to the headers you trust. By default only loopback proxies are trusted, so in a cluster you must either configure `KnownProxies` / `KnownNetworks` (the Pod CIDR) or, in containers, set the environment variable `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true`, which enables the middleware for you. Read the ASP.NET Core proxy documentation for the exact behavior of your .NET version and understand the security trade-off: trusting these headers from any source lets a client spoof its IP.
- **Redirect to HTTPS:** let Traefik do the HTTP to HTTPS redirect, and make sure the app knows it is on HTTPS through the forwarded headers, instead of the app redirecting on its own and looping.
- **Blazor Server specifics:** SignalR uses WebSockets, which Traefik proxies without extra config. With more than one replica, the Data Protection keys must be shared (a persistent key ring, week 9 storage) or the antiforgery and circuit state will fail across Pods. For now keep one replica and note this as an open item.
- **Assemble the deliverable:** one directory in the lab repo with Deployment, Service, Ingress, ClusterIssuer, ConfigMap and a Secret template (no real values). A README with the apply order.

## Deliverable

In the `devops-platform-lab` repo, `k8s/blazor/` with manifests that make the Blazor app reachable at `https://<hostname>` through Traefik with a certificate from cert-manager (staging or local CA), with settings from a ConfigMap and a Secret, plus a short README with the apply order and the DNS setup.

## What you should be able to explain at the end of the week

- The difference between ClusterIP, NodePort and LoadBalancer, and how ServiceLB makes LoadBalancer work on a single Pi.
- How a name like `myapp` resolves inside a Pod, and what the ndots setting does.
- What Ingress, an Ingress controller and an IngressClass are, and how a request travels from your browser to the Pod.
- How a certificate gets issued and which challenge type fits a home network.
- Why a Secret is not secret, and how double-underscore environment variables become ASP.NET Core settings.
- Why an app behind a proxy needs forwarded headers.

---

[← Week 6](../week-06/week-06-k3s-and-the-kubernetes-basics.md) | [Overview](../../README.md) | [My notes](week-07-notes.md) | [Exercises](week-07-exercises.md) | [Week 8 →](../week-08/week-08-probes-resources-and-scheduling.md)
