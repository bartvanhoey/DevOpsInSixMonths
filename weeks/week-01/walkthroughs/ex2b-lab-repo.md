[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md) | [Exercises](../week-01-exercises.md#exercise-2-tools-in-wsl2-and-the-lab-repo) | [Tools in WSL2](ex2a-wsl2-tools.md)

# Week 1 - The `devops-platform-lab` repo

My write-up of part 2 of [Exercise 2](../week-01-exercises.md#exercise-2-tools-in-wsl2-and-the-lab-repo): the `devops-platform-lab` repo, with its folder layout, a README that says what each folder is for, and a first commit.

The repo lives in `~/src/MyGitHubRepos/devops-platform-lab`, next to this one.

## Step 1: create the folder and initialise Git

```bash
mkdir -p ~/src/MyGitHubRepos/devops-platform-lab
cd ~/src/MyGitHubRepos/devops-platform-lab
git init -b main
```

**Output:**

_Paste here._

**Why:**

- `git init` creates an empty repo (the hidden `.git/` folder). `-b main` names the first branch `main`, whatever Git's default is.

## Step 2: create the folder layout

```bash
mkdir terraform ansible k8s apps observability runbooks docs
for d in terraform ansible k8s apps observability runbooks docs; do touch "$d/.gitkeep"; done
find . -path ./.git -prune -o -print | sort
```

**Output:**

_Paste here._

**Why:**

- Git tracks files, not folders, so an empty folder never reaches a commit. An empty `.gitkeep` file is a convention to keep the folder. Once a folder gets real files, I can delete its `.gitkeep`.
- `find` lists everything except `.git/`, so I can check the layout.

## Step 3: write the README

```bash
cat > README.md <<'EOF'
# devops-platform-lab

Everything I build in my six-month DevOps and SRE plan, in one repo.

| Folder | What goes in it |
|---|---|
| `terraform/` | Infrastructure as code: the Hetzner VPS, DNS, and later modules and remote state |
| `ansible/` | Playbooks and roles that configure the Pi and the VPS over SSH |
| `k8s/` | Kubernetes manifests, Helm values and Kustomize overlays for the k3s cluster |
| `apps/` | The applications I deploy, such as the Blazor app, with their Dockerfiles |
| `observability/` | Prometheus, Grafana, Loki and OpenTelemetry configuration, dashboards and alerts |
| `runbooks/` | Step-by-step procedures: restore, rebuild, incident response |
| `docs/` | Reports and records: the DORA baseline, tool versions, postmortems |
EOF
```

**Why:**

- `<<'EOF'` is a heredoc. The quotes around `EOF` stop the shell from expanding anything, so backticks and `$` are written to the file exactly as typed.
- The exercise only asks that each folder's purpose is stated; the wording is mine to change.

## Step 4: add a `.gitignore` before the first commit

```bash
cat > .gitignore <<'EOF'
# Terraform: provider downloads, state (may contain secrets), variable files with tokens
.terraform/
*.tfstate
*.tfstate.*
*.tfvars
!*.tfvars.example

# Secrets and local files
.env
*.pem
*.key
kubeconfig*
EOF
```

**Why:**

- The Hetzner API token must never go into Git. Terraform state and `.tfvars` files are where tokens most often leak. Ignoring them from the first commit means `git add .` can't add them by accident.
- `!*.tfvars.example` makes an exception, so I can commit a template without real values.

## Step 5: first commit and check "Done when"

```bash
git config user.name; git config user.email
git add .
git status
git commit -m "Initial layout, README and .gitignore"
git log --oneline
git status
```

**Output:**

_Paste here._

**Why:**

- The first line checks that Git knows who I am. If it prints nothing, set the values with `git config --global user.name "..."` and `git config --global user.email "..."`.
- `git status` before the commit shows exactly what is staged: 7 `.gitkeep` files, `README.md` and `.gitignore`.
- The last two commands are the exercise's "Done when" check: at least one commit, and "nothing to commit, working tree clean".

## Step 6 (optional): put it on GitHub

```bash
gh repo create devops-platform-lab --private --source=. --push
```

**Output:**

_Paste here._

**Why:**

- This creates the GitHub repo, adds it as `origin` and pushes `main`.
- `--private` to start with. In week 26 the portfolio README is meant to be readable by strangers, so I can make the repo public then, after checking that nothing sensitive is in it.
