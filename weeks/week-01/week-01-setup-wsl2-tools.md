[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](week-01-notes.md) | [Exercises](week-01-exercises.md#exercise-2-tools-in-wsl2-and-the-lab-repo)

# Week 1 - Tools in WSL2 and the lab repo

My write-up of [Exercise 2](week-01-exercises.md#exercise-2-tools-in-wsl2-and-the-lab-repo): the CLI tools installed in WSL2, and the `devops-platform-lab` repo.

## 1. Check first already installed tools

```bash
for t in kubectl helm terraform tofu ansible jq yq shellcheck az; do
printf '%-11s ' "$t"; command -v "$t" || echo "missing"
done
lsb_release -ds
```

- The loop checks each tool. command -v prints the tool's path if it's on your PATH, and otherwise the line says "missing".
- lsb_release -ds shows your Ubuntu version in WSL2. Some install instructions (the apt repos for az and terraform) depend on it.

## 2. Install the tools in WSL2

### Step 1: download and install latest packages

```bash
sudo apt update
sudo apt upgrade -y
```

**Why:**

- `sudo apt update` downloads the latest package lists, so apt knows which versions exist now. It installs nothing. Without it, apt may install an old version or fail with "404 Not Found".
- `sudo apt upgrade -y` upgrades the installed packages to those versions, including `curl`, `gpg` and `ca-certificates`, which the other tools' install steps use. `-y` answers "yes" to the prompt.

### Step 2: install jq and shellcheck

```bash
sudo apt install -y jq shellcheck
jq --version
shellcheck --version
```

**Why:**

- `jq` is a command-line JSON processor. It filters, extracts and reshapes JSON from APIs and CLIs, for example `az ... | jq '.[].name'` to get just the names. I'll use it on the Azure DevOps REST output in exercise 3.
- `shellcheck` is a linter for shell scripts. It catches bugs like unquoted variables, typos and non-portable syntax before the script runs. I'll run it on `scripts/check-tools.sh` in the stretch task.

### Step 3: install yq

```bash
# Check your CPU architecture
uname -m
# x86_64 means you need yq_linux_amd64. aarch64 means you need yq_linux_arm64. On a normal Windows PC, it's x86_64

# ask for the latest release and use jq (which you just installed) to pull out the tag
YQ_VERSION=$(curl -fsSL https://api.github.com/repos/mikefarah/yq/releases/latest | jq -r .tag_name)
# for example v4.47.1.
echo "$YQ_VERSION"

# download and install the binary for linux_amd64, which is your WSL2 machine (x86-64).
curl -fsSL -o /tmp/yq "https://github.com/mikefarah/yq/releases/download/${YQ_VERSION}/yq_linux_amd64"
sudo install -m 0755 /tmp/yq /usr/local/bin/yq
rm /tmp/yq
yq --version
```

**Why:**

- `yq` does for YAML what `jq` does for JSON: it reads, queries and edits YAML from the command line. I'll use it on Kubernetes manifests, Helm values and Ansible files, for example `yq '.spec.replicas' deployment.yaml`.
- I install the mikefarah/yq binary from GitHub, not with `apt install yq`, because Ubuntu's `yq` package is a different tool (a Python wrapper around `jq`) with other syntax.
- Asking the API for the tag shows the exact version, so I can record it in `docs/tool-versions.md`. `install -m 0755` copies the binary and makes it executable in one step. `/usr/local/bin` is the standard place for software installed by hand, outside apt's folders.

### Step 4: install kubectl

```bash
# work in /tmp, so the downloads don't clutter the home folder
cd /tmp

# ask for the latest stable release, for example v1.xx.y
KUBECTL_VERSION=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
echo "$KUBECTL_VERSION" # v1.37.3

# download the binary for linux/amd64 and its official checksum
curl -fsSLO "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl"
curl -fsSLO "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl.sha256"

# check the binary against the checksum; continue only if this prints: kubectl: OK
echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check # kubectl: OK

# install it, clean up and check the result
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
rm kubectl kubectl.sha256
cd ~
kubectl version --client  # Client Version: v1.37.3; Kustomize Version: v5.8.1
```

**Why:**

- Kubernetes is a system that runs containers across one or more machines and keeps them running the way I described: it restarts them when they crash, scales them up or down, and routes network traffic to them.

- `kubectl` is the command-line client for Kubernetes. From WSL2, it talks to the k3s cluster on the Pi (week 6) over the Kubernetes API, to deploy, inspect and debug workloads.
- This is the official binary install from the Kubernetes docs, the same approach as `yq`: the exact version is visible, so I can record it in `docs/tool-versions.md`.
- The checksum check proves the download is complete and untampered. `sha256sum` needs two spaces between the hash and the file name. If it prints `FAILED`, the install line still runs when the lines are pasted one by one, so I stop there.
- `kubectl version --client` shows only the client version, because there's no cluster yet. kubectl should stay within one minor version of k3s, so I'll compare versions in week 6.

### Step 5: install helm

```bash
# work in /tmp, so the downloads don't clutter the home folder
cd /tmp

# ask GitHub for the latest release and use jq to pull out the tag, for example v4.x.y
HELM_VERSION=$(curl -fsSL https://api.github.com/repos/helm/helm/releases/latest | jq -r .tag_name)
echo "$HELM_VERSION" # v4.3.2 

# download the archive for linux/amd64 and its official checksum
curl -fsSLO "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz"
curl -fsSLO "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz.sha256sum"

# check the archive against the checksum; continue only if this prints: helm-....tar.gz: OK
sha256sum --check "helm-${HELM_VERSION}-linux-amd64.tar.gz.sha256sum"  # helm-v4.3.2-linux-amd64.tar.gz: OK

# unpack, install only the helm binary, clean up and check the result
tar -xzf "helm-${HELM_VERSION}-linux-amd64.tar.gz"
sudo install -o root -g root -m 0755 linux-amd64/helm /usr/local/bin/helm
rm -rf linux-amd64 "helm-${HELM_VERSION}-linux-amd64.tar.gz"*
cd ~
helm version
# version.BuildInfo{Version:"v4.3.2", GitCommit:"8346aaa55e7161f7c547212d0a87f01367976727", GitTreeState:"clean", GoVersion:"go1.27.4", KubeClientVersion:"v1.37"}
```

**Why:**

- Helm is the package manager for Kubernetes. A Helm chart bundles all the manifests an application needs, with settings I can change in a values file. I'll use it to install apps and the observability stack on k3s, instead of applying dozens of YAML files by hand.
- Like `kubectl`, it runs in WSL2 and talks to the cluster through the kubeconfig. It's the official binary from `get.helm.sh`, and the version comes from the GitHub API, so I can record it in `docs/tool-versions.md`.
- Helm's `.sha256sum` file already contains `<hash>  <file name>`, so `sha256sum --check` reads it directly. If it prints `FAILED`, the next lines still run when pasted one by one, so I stop there.
- The download is a `.tar.gz` archive with the binary, a license and a README in `linux-amd64/`. I install only the binary, and `rm` removes the folder, the archive and the checksum file.

### Step 6: install terraform from HashiCorp's apt repo

```bash
# download HashiCorp's signing key and save it in the binary format apt reads
curl -fsSL https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg

# add HashiCorp's apt repo for this architecture (amd64) and Ubuntu codename, trusted only with that key
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list

# read the new repo, install terraform and check the result
sudo apt update
sudo apt install -y terraform
terraform version #Terraform v1.17.3 on linux_amd64
```

**Why:**

- Terraform is an infrastructure-as-code tool: I describe infrastructure (servers, networks, DNS) in `.tf` files, and Terraform creates or changes it through the provider's API. I'll use it for the Hetzner VPS; it can't provision the physical Pi.
- I install it from HashiCorp's own apt repo, so `apt upgrade` keeps it up to date. The signing key lets apt check every package, and `signed-by=` trusts that key for this repo only.
- `sudo tee` writes the repo file with root rights; `sudo echo ... > file` wouldn't, because the redirect runs as my user. The `echo ... | sudo tee` must be on one line.
- `$(lsb_release -cs)` fills in my Ubuntu codename. If HashiCorp has no repo for it, `apt update` fails with "does not have a Release file", and I'd use the latest LTS codename (`noble`) instead.
- The exercise allows Terraform or OpenTofu. Terraform uses the Business Source License since 1.6, which is fine for a personal lab; OpenTofu is the open-source fork with the same commands.

### Step 7: install ansible

```bash
# pipx itself comes from apt
sudo apt install -y pipx

# add ~/.local/bin (where pipx puts the tools' commands) to the PATH in ~/.bashrc
pipx ensurepath

# restart the shell so it reads the new PATH (opening a new terminal does the same)
exec $SHELL -l

# install the ansible bundle and put the ansible-core commands on the PATH too
pipx install --include-deps ansible
ansible --version

# to update it later
# pipx upgrade --include-injected ansible
```

**Why:**

- Ansible is an agentless configuration tool: it connects over SSH and puts machines in the state my playbooks describe (packages, files, users, services). I'll use it for the Pi and the VPS; the targets only need SSH and Python.
- Ansible is written in Python, and pipx is the install method the official Ansible docs recommend. It installs a Python tool into its own isolated virtual environment and puts only its commands on my PATH, so I get the latest version without touching the system Python.
- Not `apt install ansible`: Ubuntu freezes the version at release, so on an LTS it slowly falls behind. Not `pip install ansible`: Ubuntu 26.04 blocks it with an `externally-managed-environment` error (PEP 668), to protect the system Python that apt depends on.
- `--include-deps` is needed because the `ansible` package is a bundle: `ansible-core` (the engine, with `ansible`, `ansible-playbook` and so on) plus community collections, such as modules for Docker, Kubernetes and Hetzner. The commands live in `ansible-core`, a dependency, and `--include-deps` puts them on the PATH as well.
- In the `ansible --version` output, `ansible [core 2.xx.x]` is the core version, and the Python and executable paths point into `~/.local/...`, which shows Ansible runs from the pipx environment and not the system Python.

### Step 8: the Linux az from Microsoft's apt repo

```bash
# download Microsoft's signing key, save it in binary format and make it readable for apt
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor | sudo tee /etc/apt/keyrings/microsoft.gpg > /dev/null
sudo chmod go+r /etc/apt/keyrings/microsoft.gpg

# add the Azure CLI repo in deb822 format (the field lines must not start with spaces)
echo "Types: deb
URIs: https://packages.microsoft.com/repos/azure-cli/
Suites: $(lsb_release -cs)
Components: main
Architectures: $(dpkg --print-architecture)
Signed-by: /etc/apt/keyrings/microsoft.gpg" | sudo tee /etc/apt/sources.list.d/azure-cli.sources

# read the new repo and install az
sudo apt update
sudo apt install -y azure-cli

# forget the remembered location of az, then check that the Linux az is the one found
hash -r
command -v az
az version
```

**Why:**

- `az` is the Azure CLI. I'll use its Azure DevOps commands and REST calls to get the DORA numbers from my Azure DevOps Server in exercise 3.
- It's the same method as Terraform, a signing key plus a repo definition, so `apt upgrade` keeps it up to date. Two differences: the key goes in `/etc/apt/keyrings/`, the current recommended place for third-party keys, and the repo file uses apt's newer deb822 format (`.sources`), with one field per line instead of a single `deb [...]` line. `Suites` becomes my Ubuntu codename, `resolute`.
- `gpg --dearmor | sudo tee ... > /dev/null` does the same as `gpg --dearmor -o` for Terraform: `tee` writes the file as root, and `> /dev/null` keeps the binary key off the screen. `chmod go+r` makes the key readable for apt's unprivileged download process.
- I install the Linux `az` because the Windows one was showing up in WSL2 through the appended Windows PATH (`/mnt/c/...`). `hash -r` makes bash forget where it last found `az`, and `command -v az` must now print `/usr/bin/az`: Linux folders come before the Windows folders in the PATH, so the Linux `az` wins.
- If `apt update` reports an error for `packages.microsoft.com` because `resolute` isn't supported yet, I change `Suites` to `noble` in `/etc/apt/sources.list.d/azure-cli.sources`.
- Optional, for later: setting `appendWindowsPath = false` in the `[interop]` section of `/etc/wsl.conf` (then `wsl --shutdown` from Windows) removes the Windows PATH completely. The downside is that `code .` and `explorer.exe .` then need their full path. Not needed now.

## 3. Create the `devops-platform-lab` repo

The full write-up, with every command, its output and why it is needed, is in [week-01-setup-devops-platform-lab.md](week-01-setup-devops-platform-lab.md).

## 4. Record the tool versions in `docs/tool-versions.md`

````bash
cd ~/src/MyGitHubRepos/devops-platform-lab
{
  echo "# Tool versions"
  echo
  echo "Recorded on $(date +%F) in WSL2."
  echo
  echo '```'
  kubectl version --client
  echo "helm $(helm version --short)"
  terraform version
  PYTHONWARNINGS=ignore ansible --version | head -1
  jq --version
  yq --version
  echo "shellcheck $(shellcheck --version | grep '^version')"
  az version
  echo '```'
} > docs/tool-versions.md 2>&1
cat docs/tool-versions.md
git add docs/tool-versions.md
git commit -m "Record tool versions"
````

**Output:**

````markdown
# Tool versions

Recorded on 2026-12-06 in WSL2.

```
Client Version: v1.37.3
Kustomize Version: v5.8.1
helm v4.3.2+g8346aaa
Terraform v1.17.3
on linux_amd64
ansible [core 2.22.1]
jq-1.8.1
yq (https://github.com/mikefarah/yq/) version v4.54.3
shellcheck version: 0.11.0
{
  "azure-cli": "2.94.0",
  "azure-cli-core": "2.94.0",
  "azure-cli-telemetry": "1.1.0",
  "extensions": {}
}
```
````

**Why:**

- Step 3 of Exercise 2 asks for a `docs/tool-versions.md` with the output of each tool's version command. It goes in the `devops-platform-lab` repo, in the `docs/` folder for reports and records.
- It's a dated record of my toolchain. When a chart, provider or playbook breaks later, I can see which versions I started with, and `git log docs/tool-versions.md` shows when they changed.
- The commands between `{` and `}` run as a group, and their output goes into one file in one redirect. `2>&1` also sends errors to the file, so a missing tool shows up there instead of disappearing.
- The `` echo '```' `` lines wrap the output in a code block, so it keeps its layout on GitHub.
- `head -1` and `grep '^version'` keep only the version line of `ansible` and `shellcheck`, which print several lines. `helm version --short` drops the build details.
- `head -1` only sees stdout. Ansible also prints a `CryptographyDeprecationWarning` about DSA keys on stderr, which `2>&1` would put in the file. It comes from the `cryptography` library Ansible uses and is harmless. `PYTHONWARNINGS=ignore` in front of the command turns off Python warnings for that one command, while a real error, such as `command not found`, still reaches the file.
- `helm` and `shellcheck` don't print their own name, so `echo` puts it in front. `$( )` runs the command inside it and puts its output in its place, so `echo "helm $(helm version --short)"` prints `helm v4.x.x`. If a tool is missing, its `command not found` error still goes to the file through `2>&1`.
- `cat` shows the file, so I can check that every tool printed a version before I commit it. That's also the first "Done when" check below.

## 5. Check "Done when"

- [x] Every tool prints a version.
- [x] `git log` in `devops-platform-lab` shows at least one commit, and `git status` is clean.

## Stretch: `scripts/check-tools.sh`

```bash
cd ~/src/MyGitHubRepos/devops-platform-lab
mkdir -p scripts
cat > scripts/check-tools.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

tools=(kubectl helm terraform ansible jq yq shellcheck az)
missing=0

for tool in "${tools[@]}"; do
  if command -v "$tool" > /dev/null; then
    echo "OK       $tool"
  else
    echo "MISSING  $tool"
    missing=$((missing + 1))
  fi
done

if [ "$missing" -gt 0 ]; then
  echo "$missing tool(s) missing"
  exit 1
fi
echo "All tools present"
EOF
chmod +x scripts/check-tools.sh
./scripts/check-tools.sh; echo "exit code: $?"
shellcheck scripts/check-tools.sh
git add scripts/check-tools.sh
git commit -m "Add check-tools script"
```

**Output:**

_Paste here._

**Why:**

- The stretch goal of Exercise 2 asks for a script that exits non-zero when a tool is missing, written with `set -euo pipefail` and checked with `shellcheck`. It turns the "Every tool prints a version" check into something I can rerun after a reinstall, on a new laptop, or later in a pipeline.
- `set -euo pipefail` is bash's strict mode. `-e` stops the script at the first failing command, `-u` makes an unset variable an error, and `-o pipefail` makes a pipeline fail when any command in it fails, not only the last one.
- `command -v` prints where a command is found and fails if it isn't. It runs inside an `if`, so with `set -e` a missing tool doesn't stop the script. The loop checks every tool, and only then does the script decide the exit code.
- The exit code is what scripts and pipelines look at: `0` means success, anything else means failure. `exit 1` when something is missing makes the failure visible to them, not only to me reading the screen. `echo "exit code: $?"` shows the code of the command just run.
- `chmod +x` makes the script executable, and the `#!/usr/bin/env bash` line on top tells Linux to run it with bash.
- `shellcheck` prints nothing when it finds no problems. To test the failure path, I add a fake tool such as `nosuchtool` to the list: the script must print `MISSING  nosuchtool` and `exit code: 1`.
- `scripts/` isn't one of the seven folders from the lab repo's layout, so `mkdir -p` creates it. `-p` gives no error if it already exists.
