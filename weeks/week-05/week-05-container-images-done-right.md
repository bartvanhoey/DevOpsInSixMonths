[Overview](../../README.md) | [My notes](week-05-notes.md) | [Exercises](week-05-exercises.md) | [← Week 4](../week-04/week-04-linux-internals-for-containers.md) | [Week 6 →](../week-06/week-06-k3s-and-the-kubernetes-basics.md)

# Week 5 - Container images done right

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Build small, safe, multi-arch images with scanning and an SBOM, from a pipeline, and run the same image on your PC and on the Pi.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-05-exercises.md](week-05-exercises.md); your results and write-ups go in [week-05-notes.md](week-05-notes.md).

**Reading:**

- Docker documentation: ["Building best practices"](https://docs.docker.com/build/building/best-practices/), ["Multi-stage builds"](https://docs.docker.com/build/building/multi-stage/), ["Multi-platform builds"](https://docs.docker.com/build/building/multi-platform/) and the [`buildx` reference](https://docs.docker.com/reference/cli/docker/buildx/).
- Microsoft documentation for .NET container images: the [container tutorial for .NET](https://learn.microsoft.com/en-us/dotnet/core/docker/build-container), the [ASP.NET Core Docker guide](https://learn.microsoft.com/en-us/aspnet/core/host-and-deploy/docker/building-net-docker-images), and the announcement of the ["chiseled" (distroless-style) images](https://devblogs.microsoft.com/dotnet/announcing-dotnet-chiseled-containers/).
- [OCI image specification](https://github.com/opencontainers/image-spec), for what a digest and a manifest list are.
- Documentation of [Trivy](https://trivy.dev/docs/latest/) and [Syft](https://github.com/anchore/syft) (the projects' own docs).
- *[The DevOps Handbook](https://itrevolution.com/product/the-devops-handbook-second-edition/)*: the part on integrating security into the pipeline.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Docker recap and the multi-stage .NET Dockerfile | 1.5 h | 1 |
| 2 | Non-root, small images, HEALTHCHECK, config, caching | 1.5 h | 2 |
| 3 | Multi-arch builds with buildx and QEMU | 1.5 h | 3 |
| 4 | Registries, tags and digests, Trivy and Syft | 1 h | 4 |
| 5 (weekend) | The pipeline: build, scan, SBOM, push, run on the Pi | 1.5-2 h | 5 + deliverable |

## Session 1: Multi-stage Dockerfile for .NET (Exercise 1)

- **Recap from the Linux plan:** an image is layers plus metadata, a container is a running process from it (you built one by hand last week). `docker build`, `run`, `ps`, `logs`, `exec`, `images`, `system df`, and Compose for local stacks. This week is about producing better images, not about the basic commands.
- **Multi-stage build:** one stage with the SDK image restores, builds and publishes; the final stage starts from the much smaller ASP.NET runtime image and copies only the publish output. The SDK never ships.
- **Image variants:** the official .NET images come in several flavours (SDK, ASP.NET runtime, runtime-deps, and Linux distribution variants such as Debian, Alpine and "chiseled" Ubuntu). Chiseled images have no shell and no package manager, which shrinks size and attack surface, and they run as a non-root user by default. Tag names and availability change with each .NET release and not every variant exists for every architecture, so check the current tag list in Microsoft's documentation before you pin one.
- **Layer caching order:** copy the `.csproj` files and run `dotnet restore` first, then copy the source and build. The restore layer is then reused until dependencies change.
- **Blazor:** a Blazor Server app is an ASP.NET Core app and needs the ASP.NET runtime image. Blazor WebAssembly is static files, which nginx can serve, but that is a different image. Pick one and say which.
- **`.dockerignore`:** exclude `bin/`, `obj/`, `.git`, `.vs`, local secrets and test output. It speeds up the build context transfer and keeps secrets out of layers.
- **Pitfalls:**
  - `COPY . .` before restore invalidates the restore cache on every source change.
  - The `latest` tag is a moving target; pin the base image tag you tested (and later its digest).
  - Secrets in `ARG` or `ENV` end up in image history.

**Write down:** the image size of a naive single-stage build versus your multi-stage build.

## Session 2: Non-root, small, healthy, configurable (Exercise 2)

- **Non-root:** set `USER` to a numeric non-root user in the final stage. Chiseled and some other official images already provide a non-root user; look up its name or UID in the current documentation. Run `docker run --rm <image> id` to check. A non-root process cannot bind ports below 1024 without a capability, so listen on a high port (ASP.NET Core images in current releases default to port 8080, and you set it with the `ASPNETCORE_HTTP_PORTS` environment variable; check the current documentation for your .NET version).
- **Read-only root filesystem:** `docker run --read-only --tmpfs /tmp` is a test that your app writes only where intended.
- **HEALTHCHECK:** `HEALTHCHECK --interval=30s CMD ...` runs a command inside the container. Chiseled images have no `curl` or shell, so an in-image check needs a different approach (a small .NET health-check tool, or skip the Docker check and rely on Kubernetes probes in week 8). Docker's HEALTHCHECK is ignored by Kubernetes, which uses its own probes. Say which you use and why.
- **Configuration through environment variables:** ASP.NET Core maps `Section__Key` environment variables to configuration (the double underscore replaces the colon). Build one image and configure it per environment; never bake environment-specific settings into the image. This is the "build once, deploy many" idea from week 2.
- **Size and speed:** `docker history`, `docker image ls`, and the tool `dive` (if you install it) show which layer adds what. Remove build tools from the final stage, not in a later `RUN` (deleting in a later layer does not shrink the image).
- **Labels:** add OCI labels such as `org.opencontainers.image.source`, `.revision` and `.created` so an image can be traced to a commit.
- **Pitfall:** ownership of copied files: `COPY --chown` when the runtime user must write to a folder.

**Write down:** the image size and `docker run --rm <image> id` output of your hardened image.

## Session 3: Multi-arch with buildx (Exercise 3)

- **Why:** the PC is amd64 and the Pi 5 is arm64 (`aarch64`). An image built on one does not run on the other (`exec format error`). A **manifest list** (image index) points to one image per platform under a single tag, and the runtime picks the right one.
- **buildx:** `docker buildx create --use` makes a builder with the `docker-container` driver; `docker buildx build --platform linux/amd64,linux/arm64 -t <registry>/<name>:<tag> --push .` builds both and pushes the manifest list. A multi-platform result cannot be loaded into the local classic image store in one go; push to a registry or use `--output type=oci,dest=...`. Newer Docker releases with the containerd image store relax this, so check `docker info` and the current docs.
- **Emulation:** building the arm64 variant on amd64 uses QEMU user-mode emulation through binfmt. Install it with the QEMU emulators image from the buildx documentation (`docker run --privileged --rm tonistiigi/binfmt --install all`) or the distro package `qemu-user-static`. Emulated builds are slow, often 5 to 20 times slower, especially for compilers and `dotnet restore`.
- **Faster alternative:** cross-compile instead of emulating. In the build stage use `--platform=$BUILDPLATFORM` and the automatic build args `TARGETARCH`, so `dotnet publish -a $TARGETARCH` (check the current .NET docs for the exact option) runs natively on the amd64 builder and only the small final stage is per-architecture. The Pi can also be a native build node.
- **Verify:** `docker buildx imagetools inspect <image>:<tag>` lists the platforms; `docker run --platform linux/arm64 ...` on amd64 runs the emulated variant for a quick test.
- **Pitfall:** a base image without an arm64 variant breaks the multi-arch build; check the tag's platforms first.

**Write down:** the build time of each architecture and the output of `imagetools inspect`.

## Session 4: Registries, tags, Trivy and Syft (Exercise 4)

- **Registries:** the Pi and the cluster need to pull the image. Options: a registry from your Git hosting service, a cloud registry, or the open source `registry` image run on your network. Keep this generic: the steps are `docker login`, `docker push`, and later a Kubernetes pull secret (week 7 and 15). A plain local registry without TLS needs the Docker daemon's insecure registry setting on every client, so prefer TLS (you know nginx and certificates from the Linux plan).
- **Tagging strategy:**
  - Tags are mutable pointers; a **digest** (`sha256:...`) is immutable. Deploy by digest, or by tags that you never overwrite.
  - A good scheme: a unique immutable tag per build (git short SHA or build number) plus optional human tags such as a semantic version. Avoid deploying `latest`.
  - Record the digest of every build; it is the identity of what you shipped.
- **Trivy:** scans images, filesystems and config for known vulnerabilities (and misconfigurations). `trivy image <ref>` and options for severity filter and exit codes, such as `--severity HIGH,CRITICAL` and `--exit-code 1`, turn it into a pipeline gate (check `trivy image --help` for current flags). The vulnerability database is downloaded on first run and needs network access or an offline copy, which matters on an on-prem server.
- **Syft:** generates an SBOM (software bill of materials) in formats such as SPDX or CycloneDX: `syft <image> -o spdx-json=sbom.spdx.json` (check `syft --help` for the output option names). Trivy can also generate and scan SBOMs. Keep the SBOM with the build artifact.
- **Interpreting scan results:** most findings are in the OS layer of the base image; a smaller base (chiseled) has fewer. A fixed version may not exist yet. Triage: severity, is it reachable, is there a fix, and decide, rather than aim for zero.
- **Pitfall:** a scan is a snapshot; new vulnerabilities appear after the build. Rescan images that are already deployed (week 15 returns to this).

**Write down:** the number of HIGH and CRITICAL findings of your first image versus your hardened one.

## Session 5 (weekend): The pipeline (Exercise 5)

- **Pipeline stages:** build the image with buildx, scan with Trivy (fail on a threshold), generate the SBOM with Syft, push with an immutable tag, publish the SBOM and the digest as pipeline artifacts.
- **On Azure DevOps Server:** the agent needs Docker (or a rootless or Kaniko-style builder if you cannot run a daemon), QEMU registered for the arm64 variant (this needs privileged access at least once on the agent host; be deliberate about that, see week 2), network access to the vulnerability database or a mirror, and a registry credential held in a variable group or service connection. Use the templates from week 2: one `image-build` template parameterised by name and platforms.
- **Run it on the Pi:** `docker run` or `ctr` on the Pi pulls the arm64 variant of the same tag. Note: the Pi's k3s uses containerd, not Docker, and that is next week.
- **Check:** same tag, two platforms, scan passed, SBOM stored, digest recorded.

## Deliverable

A Blazor app image that runs on both the PC (amd64) and the Pi (arm64), non-root, scanned with Trivy and with an SBOM from Syft, built and pushed by a pipeline with an immutable tag, with the Dockerfile and pipeline YAML in your lab repo.

## What you should be able to explain at the end of the week

- Why a multi-stage build is smaller and safer, and how layer order affects caching.
- What the final image contains, which user it runs as and how it is configured.
- What a manifest list is and how an amd64 and an arm64 build of one tag coexist.
- The difference between a tag and a digest, and which one you deploy by.
- What a vulnerability scan and an SBOM tell you and what they do not.

---

[Overview](../../README.md) | [My notes](week-05-notes.md) | [Exercises](week-05-exercises.md) | [← Week 4](../week-04/week-04-linux-internals-for-containers.md) | [Week 6 →](../week-06/week-06-k3s-and-the-kubernetes-basics.md)
