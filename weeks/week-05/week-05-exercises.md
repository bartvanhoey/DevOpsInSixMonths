[← Week 5 - Container images done right](week-05-container-images-done-right.md) | [My notes](week-05-notes.md)

# Week 05 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-05-container-images-done-right.md). Use a small Blazor Server app (the template app is fine); `<app>` and `<project>` below are placeholders for its name and `.csproj`.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Naive vs multi-stage Dockerfile | 1 |
| 2 | Non-root, `.dockerignore`, config by environment | 2 |
| 3 | Multi-arch with buildx | 3 |
| 4 | Registry, tags, Trivy and Syft | 4 |
| 5 | The pipeline and a run on the Pi | 5 |

## Exercise 1: Naive vs multi-stage Dockerfile

**Task:**

1. Write a naive single-stage Dockerfile on the SDK image and record its size.
2. Write a multi-stage Dockerfile: restore in a cached layer, publish in the SDK stage, final stage on the ASP.NET runtime image.
3. Rebuild after a one-line source change and confirm the restore layer was cached.

```dockerfile
# check the current .NET image tags in Microsoft's documentation and pin the version you tested
FROM mcr.microsoft.com/dotnet/sdk:<version> AS build
WORKDIR /src
COPY <project>.csproj ./
RUN dotnet restore
COPY . .
RUN dotnet publish -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:<version> AS final
WORKDIR /app
COPY --from=build /app .
ENTRYPOINT ["dotnet", "<app>.dll"]
```

```bash
docker build -t <app>:naive -f Dockerfile.naive .
docker build -t <app>:multi .
docker image ls <app>
docker build -t <app>:multi .       # after a source-only change: look for CACHED on restore
```

**Done when:**

- `docker image ls` shows both sizes and the multi-stage image is clearly smaller; the sizes are in your notes.
- The second build output marks the restore step as cached.
- `docker run --rm -p 8080:8080 <app>:multi` serves the app on the port your .NET version listens on (check the logs for the URL).

**Hints:**

- Use the same major version for SDK and runtime.
- `docker history <app>:multi` shows the layer sizes.
- In a solution with several projects, copy every `.csproj` before restore.

**Stretch:** add a `--target build` run to execute tests in the SDK stage (`dotnet test`) as a separate build target.

## Exercise 2: Non-root, `.dockerignore`, config by environment

**Task:**

1. Add a `.dockerignore` (`bin`, `obj`, `.git`, `.vs`, `*.user`, secrets) and compare the build context size shown by the build output.
2. Run as a non-root user. Look up the right approach for your base image in the current Microsoft documentation, then verify.
3. Try a chiseled or other minimal runtime tag if one exists for your .NET version and for arm64, and compare size.
4. Pass configuration only through environment variables, using the double-underscore form, and demonstrate two different configurations with one image.
5. Run with `--read-only --tmpfs /tmp --cap-drop ALL`.

```bash
docker run --rm <app>:hardened id
docker run --rm -p 8080:8080 -e MyApp__Greeting="Hello from env" <app>:hardened
docker run --rm -p 8081:8080 --read-only --tmpfs /tmp --cap-drop ALL \
  -e MyApp__Greeting="Second config" <app>:hardened
docker inspect <app>:hardened --format '{{.Config.User}}'
```

**Done when:**

- `id` shows a non-zero UID and the app still starts with `--read-only` and `--cap-drop ALL`.
- Two containers from the same image show two different greetings (or any setting you chose).
- Notes have a size comparison of the images (naive, multi-stage, hardened, minimal if used).

**Hints:**

- If the app cannot write (data protection keys, temp files), find the path in the error and give it a `tmpfs` or a volume instead of dropping `--read-only`.
- Chiseled images have no shell, so `docker exec -it ... sh` fails; this is intended. Use `docker logs` and an ephemeral debug container if needed.
- A HEALTHCHECK needs a tool in the image. Decide and document: HEALTHCHECK in the Dockerfile (if you add a tool) or probes later in Kubernetes.

**Stretch:** add OCI labels (`org.opencontainers.image.source` and `revision`) from build args and read them with `docker inspect`.

## Exercise 3: Multi-arch with buildx

**Task:**

1. Create a buildx builder and enable QEMU emulation for arm64.
2. Build `linux/amd64,linux/arm64` and push to a registry (a temporary local registry is fine for this exercise: `docker run -d -p 5000:5000 --name registry registry:2`, a local address over plain HTTP is accepted by Docker on localhost).
3. Inspect the manifest list and run each platform.
4. Time the arm64 build under emulation, and note what takes the longest.

```bash
docker run --privileged --rm tonistiigi/binfmt --install all
docker buildx create --name multi --use
docker buildx build --platform linux/amd64,linux/arm64 \
  -t localhost:5000/<app>:1.0.0 --push .
docker buildx imagetools inspect localhost:5000/<app>:1.0.0
docker run --rm --platform linux/arm64 localhost:5000/<app>:1.0.0 uname -m   # needs a shell in the image
```

**Done when:**

- `imagetools inspect` lists both `linux/amd64` and `linux/arm64`.
- You have two build times in the notes (and the note says which is emulated).
- An arm64 run on the PC works (a different base image or `--entrypoint` may be needed if the image has no `uname`).

**Hints:**

- If the `docker-container` driver cannot reach `localhost:5000`, use the host's LAN IP or a builder option for host networking (see the buildx docs for the driver option).
- Check which platforms your chosen base image tag supports (`docker buildx imagetools inspect <base>`).
- If the arm64 build is very slow, try the cross-compile approach from the week file.

**Stretch:** implement the cross-compile variant (`--platform=$BUILDPLATFORM` for the build stage) and compare build times against emulation.

## Exercise 4: Registry, tags, Trivy and Syft

**Task:**

1. Push the image to a registry the Pi can reach (your own registry with TLS, or a hosted one). Keep credentials out of Git.
2. Tag with a git SHA, and note its digest; pull it on the Pi by digest.
3. Scan the naive and the hardened images with Trivy and compare HIGH and CRITICAL counts.
4. Generate an SBOM with Syft (SPDX or CycloneDX JSON) and find three packages in it.
5. Write down your tagging policy in three lines.

```bash
docker buildx imagetools inspect <registry>/<app>:<sha> | head -5     # digest
trivy image --severity HIGH,CRITICAL <registry>/<app>:<sha>
trivy image --severity HIGH,CRITICAL --exit-code 1 <registry>/<app>:<sha>; echo $?
syft <registry>/<app>:<sha> -o spdx-json=sbom.spdx.json
jq '.packages | length' sbom.spdx.json
# on the Pi
docker pull <registry>/<app>@sha256:<digest>
```

**Done when:**

- A table in the notes lists the findings for each image by severity.
- The SBOM file exists and `jq` shows its package count.
- The Pi has pulled the image by digest and `docker image ls --digests` shows it.

**Hints:**

- Install Trivy and Syft from their official instructions and use the current release; check `--help` for flag names if one is rejected.
- On the Pi, the pull gets the arm64 variant automatically from the manifest list.
- A plain-HTTP registry needs the insecure-registry setting on the Pi's Docker daemon; prefer TLS.

**Stretch:** scan the SBOM instead of the image with Trivy (see its docs for the SBOM subcommand or input type) and check the result matches.

## Exercise 5: The pipeline and a run on the Pi

**Task:**

1. Create a pipeline (use the templates from week 2) that builds the multi-arch image, scans it, generates the SBOM, pushes it with an immutable tag, and publishes the SBOM and the digest as artifacts.
2. Make the scan a gate: the pipeline fails on CRITICAL findings (decide and document the threshold).
3. Run the resulting image on the Pi and on the PC and prove that each runs on its own architecture.

```bash
# on the Pi
docker run -d --name blazor -p 8080:8080 <registry>/<app>@sha256:<digest>
docker exec blazor uname -m 2>/dev/null || docker inspect blazor --format '{{.Platform}} {{.Image}}'
docker image inspect <registry>/<app>@sha256:<digest> --format '{{.Architecture}}'   # arm64
curl -sI http://localhost:8080 | head -1
```

**Done when:**

- A pipeline run is green, with the SBOM and digest in its artifacts, and a deliberately vulnerable base image makes it fail.
- `curl` on the Pi and on the PC both return an HTTP response, and the notes show `arm64` and `amd64` from the respective `docker image inspect`.
- The Dockerfile and pipeline YAML are in the lab repo.

**Hints:**

- If the agent cannot run `buildx` with QEMU, build arm64 natively on the Pi (register it as an agent in a separate pool, keeping week 2's least-privilege rules) or use a separate job.
- Use the build id or commit SHA as the tag; never reuse a tag.
- If the vulnerability database download is blocked on your server, mirror or cache it, and document the setup.

**Stretch:** push the image once per commit and add a scheduled pipeline that rescans the latest released digest and fails when new CRITICAL findings appear.
