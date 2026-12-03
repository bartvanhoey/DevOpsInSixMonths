[← Week 7 - Services, Ingress and configuration](week-07-services-ingress-and-config.md) | [My notes](week-07-notes.md)

# Week 07 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-07-services-ingress-and-config.md). They assume the Blazor app already runs as a Deployment in k3s on the Pi, in a namespace of your choice (the examples use `blazor` and an app called `blazor-app`; adapt the names).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Services and cluster DNS | 1 |
| 2 | Ingress with Traefik over HTTP | 2 |
| 3 | TLS with cert-manager | 3 |
| 4 | ConfigMap and Secret for the Blazor app | 4 |
| 5 | Forwarded headers and the full deliverable | 5 |

## Exercise 1: Services and cluster DNS

**Task:**

1. Expose the Deployment with a ClusterIP Service. Compare `port`, `targetPort` and the container port.
2. Create a second Service of type NodePort for the same Pods and reach it from WSL2 on the Pi's IP.
3. Inspect Traefik's Service in `kube-system` and note its type and `EXTERNAL-IP`.
4. Start a debug Pod and resolve the app's Service by short name, by `<svc>.<ns>` and by FQDN. Look at `resolv.conf` and explain the `ndots` option.

```bash
kubectl -n blazor expose deployment blazor-app --port=80 --target-port=8080 --name=blazor-app
kubectl -n blazor get svc,endpointslices
kubectl -n kube-system get svc traefik -o wide

kubectl -n blazor run dnsdebug --rm -it --image=busybox:stable --restart=Never -- sh
# inside the Pod:
cat /etc/resolv.conf
nslookup blazor-app
nslookup blazor-app.blazor.svc.cluster.local
nslookup example.com
```

**Done when:**

- `kubectl get endpointslices` shows your Pod IPs for the Service.
- `curl http://<pi-ip>:<nodeport>/` from WSL2 returns the app.
- Your notes explain, in your own words, why `nslookup example.com` can try several names first, and what a trailing dot changes.
- You can name the type and `EXTERNAL-IP` of the Traefik Service and say why it is the Pi's IP.

**Hints:**

- The target port must match the port Kestrel really listens on (`ASPNETCORE_HTTP_PORTS` or `ASPNETCORE_URLS` in the image). Non-root .NET images commonly listen on 8080; check yours.
- `busybox` is an official multi-arch image and has `nslookup`. Verify the arm64 variant with `docker buildx imagetools inspect busybox:stable` if the Pod fails to start with an exec format error.
- Delete the NodePort Service afterwards; it is a test tool.

**Stretch:** break the selector on purpose (change the label), watch the endpoints disappear, then fix it. Write down the exact command that shows the problem in one line.

## Exercise 2: Ingress with Traefik over HTTP

**Task:**

1. Write an Ingress for the app with host `blazor.lab.example` (any name you control locally) and `ingressClassName: traefik`.
2. Make the name resolve to the Pi's IP: add it to `/etc/hosts` in WSL2 (and the Windows hosts file if you browse from Windows), or add a local DNS record on your router.
3. Add a second path rule that routes `/other` to a different Service (for example a plain `nginx` or `whoami`-style test Deployment) to see path-based routing.
4. Practice the Host-header test with `curl`.

```bash
kubectl -n blazor apply -f ingress.yaml
kubectl -n blazor get ingress
kubectl -n blazor describe ingress blazor-app

curl -i http://<pi-ip>/                                  # expect 404 (no matching host)
curl -i -H "Host: blazor.lab.example" http://<pi-ip>/    # expect the app
curl -i http://blazor.lab.example/                       # needs the name to resolve
```

**Done when:**

- The request without the right Host header returns 404 from Traefik, and the one with it returns the app.
- The browser opens `http://blazor.lab.example` and the Blazor page works (including interactive components, which proves WebSockets pass).
- `/other` reaches the second Service.

**Hints:**

- `kubectl get ingressclass` shows the available classes.
- `kubectl -n kube-system logs deploy/traefik` shows routing errors.
- If you get 503, check that the Service has endpoints (Exercise 1).
- Multi-arch test image: choose an image that publishes arm64, and verify it before applying.

**Stretch:** create a Traefik `Middleware` that redirects HTTP to HTTPS and attach it with an annotation. Note what the annotation looks like and why it makes the manifest Traefik-specific.

## Exercise 3: TLS with cert-manager

**Task:**

1. Install cert-manager using its official installation instructions (current release), including its CRDs. Wait until all its Pods are Ready.
2. Pick your path and write down why:
   - **Public name available:** a `ClusterIssuer` for Let's Encrypt **staging** with HTTP-01 (needs a public DNS name, port 80 forwarded to the Pi) or DNS-01 (needs an API-capable DNS provider; see the cert-manager docs).
   - **No public name:** a `selfSigned` ClusterIssuer that creates a CA certificate, plus a `ca` ClusterIssuer that signs with it.
3. Add the `cert-manager.io/cluster-issuer` annotation and a `tls:` section to the Ingress.
4. Browse to `https://blazor.lab.example` and inspect the certificate chain.

```bash
kubectl get pods -n cert-manager
kubectl get clusterissuer
kubectl -n blazor get certificate
kubectl -n blazor describe certificate blazor-app-tls
kubectl -n blazor get certificaterequest,order,challenge

curl -vI https://blazor.lab.example 2>&1 | grep -iE "issuer|subject|expire|HTTP/"
# local CA only: trust the CA for curl
kubectl -n cert-manager get secret <ca-secret> -o jsonpath='{.data.ca\.crt}' | base64 -d > lab-ca.crt
curl --cacert lab-ca.crt -I https://blazor.lab.example
```

**Done when:**

- `kubectl get certificate` shows `READY True`.
- `curl` shows the expected issuer (the staging issuer or your own CA) and HTTPS returns the app.
- Your notes name which challenge type or issuer you used and why the other options did not fit.

**Hints:**

- The Let's Encrypt staging directory address is in the Let's Encrypt documentation. Use staging until everything is Ready.
- If an Order stays pending, `kubectl describe challenge` almost always names a DNS or reachability problem.
- The Pi must have a synchronized clock (`timedatectl`).
- The Secret holding the key pair is created by cert-manager in the namespace of the Certificate; do not create it by hand.
- The self-signed CA example in the cert-manager docs uses a `Certificate` with `isCA: true` in the `cert-manager` namespace; follow it for the current API fields.

**Stretch:** import `lab-ca.crt` into your Windows or browser trust store so the lock icon turns green, then remove it again after the exercise and note why trusting a private CA is a security decision.

## Exercise 4: ConfigMap and Secret for the Blazor app

**Task:**

1. Move non-secret settings (for example `Logging__LogLevel__Default`, a feature flag, a display name) from the image or Deployment into a ConfigMap and load them with `envFrom`.
2. Put one secret value (a fake API key or the future database password) into a Secret, consume it as an env var, and mount a second value as a file under `/etc/blazor-secrets` (read-only).
3. Show that the app reads the values (add a small, non-production endpoint or log line that prints the key names, not secret values).
4. Change the ConfigMap and observe that the running Pod does not see the new value until `kubectl rollout restart`.
5. Demonstrate that a Secret is only base64.

```bash
kubectl -n blazor create configmap blazor-config \
  --from-literal=Logging__LogLevel__Default=Information \
  --from-literal=App__DisplayName="Pi lab"
kubectl -n blazor create secret generic blazor-secret \
  --from-literal=App__ApiKey='dummy-not-a-real-key'

kubectl -n blazor set env deployment/blazor-app --from=configmap/blazor-config
kubectl -n blazor exec deploy/blazor-app -- printenv | grep App__   # only if the image has printenv
kubectl -n blazor get secret blazor-secret -o jsonpath='{.data.App__ApiKey}' | base64 -d; echo

kubectl -n blazor rollout restart deployment/blazor-app
kubectl -n blazor rollout status deployment/blazor-app
```

**Done when:**

- The Deployment YAML in your repo references the ConfigMap and Secret and contains no secret value.
- You decoded the Secret with `base64 -d` and wrote down who in your cluster could do the same (hint: anyone allowed to `get secrets` in that namespace).
- You changed a config value and showed the before and after (Pod env or app output) around a rollout restart.

**Hints:**

- `kubectl create ... --dry-run=client -o yaml > file.yaml` generates YAML you can edit. Do not commit generated Secret YAML with real values; commit a `secret.example.yaml` with placeholders and add the real file to `.gitignore`.
- Slim or distroless images may lack `printenv` and a shell. Use `kubectl debug` (week 10) or an app endpoint instead, or read `/proc/1/environ` from a debug container.
- `stringData` in a Secret manifest accepts plain text and the API server encodes it.
- The double underscore maps to a colon: `App__ApiKey` becomes `App:ApiKey` in `IConfiguration`.

**Stretch:** make the ConfigMap immutable (`immutable: true`) with a versioned name (`blazor-config-v2`), update the Deployment to reference it, and note how this turns a config change into a normal rollout.

## Exercise 5: Forwarded headers and the full deliverable

**Task:**

1. Reproduce the problem: add a temporary diagnostic (log or endpoint) that prints `Request.Scheme`, `Request.Host` and `HttpContext.Connection.RemoteIpAddress`. Browse through the Ingress with HTTPS and note what the app sees.
2. Fix it: enable forwarded headers. Either set `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true` in the Deployment, or configure `UseForwardedHeaders` in code with trusted proxies or networks. Read the ASP.NET Core proxy documentation for your .NET version first.
3. Verify scheme `https`, host `blazor.lab.example` and a client IP that is your WSL2 or LAN address rather than a cluster IP.
4. Assemble `k8s/blazor/` in the lab repo: namespace, Deployment, Service, Ingress, ClusterIssuer, ConfigMap, `secret.example.yaml`, and a README with the apply order and the DNS setup.
5. Prove it works from a clean state: delete the namespace and rebuild it from the files only.

```bash
kubectl delete namespace blazor
kubectl apply -f k8s/blazor/
kubectl -n blazor get deploy,svc,ingress,certificate
curl -I https://blazor.lab.example
```

**Done when:**

- The app reports `https` and the correct host and client address behind Traefik.
- Rebuilding from the repo gives a working HTTPS site, apart from creating the real Secret by hand.
- The README lets someone else follow the same steps.
- You ticked the **Done** box in the week file.

**Hints:**

- Remember the ClusterIssuer and cert-manager live outside the app namespace; do not delete them when you recreate the namespace.
- If the client IP shows a Traefik Pod IP, the header is not trusted or not sent. With ServiceLB on a single node the source address can be the node or cluster network address, which also hides the real client IP; note this as a known limitation of the lab.
- Remove the diagnostic endpoint before you commit.

**Stretch:** scale to 2 replicas and reload the Blazor page repeatedly. Note any circuit or antiforgery errors and explain how the Data Protection key ring relates; plan to fix it with shared keys after week 9.
