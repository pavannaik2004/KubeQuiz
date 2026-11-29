# KubeQuiz on Linux: run, use and demo

This guide takes a fresh **Ubuntu 22.04 / 24.04** or **Linux Mint 21.x / 22.x** machine to a running KubeQuiz cluster, then walks through using the app and a demo that covers each part of the assignment.

| Assignment item | Where it is shown in the demo |
|---|---|
| **Docker**: quiz application containers | [Demo step 1](#demo-step-1-docker) |
| **Kubernetes**: multiple application replicas | [Demo step 2](#demo-step-2-kubernetes-replicas) |
| **Ansible**: automated deployment | [Demo step 3](#demo-step-3-ansible) |
| **Extension**: horizontal scaling with simulated users | [Demo step 4](#demo-step-4-horizontal-scaling-with-simulated-users) |

---

## 0. What you need

| | Minimum | Recommended |
|---|---|---|
| OS | Ubuntu 22.04+ or Linux Mint 21+ (64-bit) | Ubuntu 24.04 / Mint 22 |
| CPU | 4 cores | 6+ cores |
| RAM | 8 GB | 16 GB |
| Free disk | 20 GB | 30 GB |
| Network | Internet for the first run (tools, base images, Helm chart) | |

> On a laptop with only 2 cores or less than 8 GB RAM it still works, but with a smaller cluster: see [Small machines](#small-machines).

Do **not** run anything in this guide with `sudo` unless the command shows it. minikube refuses to run as root with the Docker driver.

---

## 1. One-time setup

### 1.1 Base packages

```bash
sudo apt update
sudo apt install -y git curl ca-certificates procps
```

### 1.2 Docker Engine (with buildx and compose)

The Ansible build step uses `docker build --provenance=false`, which needs the **buildx** plugin, so install Docker from Docker's own apt repository. These commands also work on Linux Mint, because they read Mint's Ubuntu base codename (`UBUNTU_CODENAME`).

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu \
$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# let your user run docker without sudo
sudo usermod -aG docker "$USER"
```

**Log out and log back in** (or reboot) so the `docker` group takes effect. Then check:

```bash
docker run --rm hello-world     # works without sudo
docker buildx version
docker compose version
```

> Alternative using Ubuntu's own packages: `sudo apt install -y docker.io docker-buildx docker-compose-v2`, then the same `usermod` and re-login.

### 1.3 Get the project

The GitHub repository is private, so either clone it while logged in to GitHub, or copy the project folder from a USB drive.

```bash
cd ~
git clone https://github.com/pavannaik2004/KubeQuiz.git
cd ~/KubeQuiz
```

Keep the project in your home directory (an ext4 file system). Don't run it from a mounted NTFS/exFAT USB drive: file permissions there break Ansible and the scripts.

### 1.4 Bootstrap the Ansible control node

```bash
bash scripts/bootstrap.sh
```

This installs into `~/.local` **without sudo**: `uv`, then `ansible-core 2.18` with the Python Kubernetes client, then the `kubernetes.core` Ansible collection. It checks that Docker and buildx work first.

Put `~/.local/bin` on your PATH so you can also use `kubectl`, `minikube` and `helm` directly (Ansible installs these three in the next step):

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

---

## 2. Quick check with Docker only (optional, 2 minutes)

This runs one container of the app, with no Kubernetes, to confirm the image builds and works.

```bash
cd ~/KubeQuiz
docker compose up --build             # app on http://localhost:8080 (admin password: admin)
```

Open http://localhost:8080 and take a quiz. To add the load generator as well:

```bash
docker compose --profile load up      # + Locust UI on http://localhost:8089
```

Stop with `Ctrl+C`, then clean up: `docker compose --profile load down -v`.

---

## 3. Full deployment with Ansible

```bash
cd ~/KubeQuiz
bash scripts/run-playbook.sh site.yml
```

The first run downloads minikube, kubectl, Helm, the Kubernetes node image and the monitoring chart, so it takes several minutes. It runs six roles in order:

| Role | What it does |
|---|---|
| `prereqs` | Checks Docker; downloads pinned **minikube v1.39.0, kubectl v1.37.0, Helm v3.22.1** (checksum-verified) into `~/.local/bin` |
| `cluster` | `minikube start` (Docker driver, 4 CPUs, 4600 MB, Kubernetes v1.37.0) if not running; enables **metrics-server** |
| `build` | Builds the image `kubequiz:1.0.0` and loads it into minikube (no registry needed) |
| `deploy` | Namespace, Secret, ConfigMap, PVC, db-init Job (seeds 3 sample quizzes), Deployment, Service, **HPA**; waits for 3 ready pods |
| `monitoring` | Prometheus + Grafana (kube-prometheus-stack via Helm) and the KubeQuiz dashboard |
| `loadtest` | Locust master + 2 workers inside the cluster |

It ends with `PLAY RECAP ... failed=0`.

**Idempotency check:** run the same command again. Every task now reports `ok` and the recap shows **`changed=0`**. Nothing is redeployed because nothing changed.

Useful variants:

```bash
bash scripts/run-playbook.sh site.yml --tags deploy                 # rebuild + redeploy only the app
bash scripts/run-playbook.sh site.yml -e enable_monitoring=false    # skip Prometheus/Grafana (lighter)
```

### Small machines

Lower the cluster size on the command line (the HPA demo then reaches fewer pods, because fewer fit on the node):

```bash
bash scripts/run-playbook.sh site.yml -e minikube_cpus=2 -e minikube_memory_mb=3500 -e enable_monitoring=false
```

If minikube was already started with other sizes, delete it first: `minikube delete`.

### Check that it is running

```bash
kubectl -n kubequiz get deploy,pods,svc,hpa
```

You should see `quiz-app` with **3/3** pods ready, the `quiz-app` Service of type `NodePort` (port `30080`), the HPA with `MINPODS 3  MAXPODS 10` and a CPU target of `50%`, plus the Locust master and workers. If the HPA shows `<unknown>/50%`, metrics-server is still warming up; wait about a minute.

---

## 4. Open the app and the dashboards

**Option A: straight to the NodePort (best for showing load balancing).** On native Linux the minikube node is reachable from your machine:

```bash
minikube service quiz-app -n kubequiz --url      # prints e.g. http://192.168.49.2:30080
```

**Option B: everything on localhost.** In a separate terminal (leave it running):

```bash
bash scripts/port-forward.sh
```

| What | URL | Login |
|---|---|---|
| Quiz app | http://localhost:8080 (or the NodePort URL) | admin password **`admin123`** |
| Locust | http://localhost:8089 | |
| Grafana | http://localhost:3000 | `admin` / `admin` |
| Prometheus | http://localhost:9090 | |

> `kubectl port-forward` tunnels to **one** pod. Through localhost:8080 you will always see the same pod name. To show traffic spread over pods, use the NodePort URL from Option A with `curl` (see demo step 2).

---

## 5. Using the application

**As a student**

1. Open the home page. It lists the quizzes (Kubernetes, Docker, DevOps/Ansible), each with its question count and time limit.
2. Enter a display name (2 to 32 characters) and start a quiz.
3. Answer the multiple-choice questions before the countdown ends. At zero the page submits by itself, and the server also rejects late submissions (they score 0).
4. The result page shows your score, the time taken and a review of each question (your answer and the correct answer).
5. Open the **leaderboard** for the quiz: the top 10, ranked by score and then by fastest time.

The footer of every page shows **which pod served it**.

**As an admin**

1. Go to `/admin` and log in with `admin123` (set in `ansible/group_vars/all.yml`, stored in a Kubernetes Secret).
2. Create, edit or delete quizzes; add questions with 2 to 6 options and mark the correct one; delete questions.
3. The dashboard shows totals for quizzes, questions and attempts.

**JSON endpoints** (handy with `curl`): `/api/info` (which pod answered), `/api/quizzes`, `/api/stats`, `/healthz`, `/readyz`, `/metrics`.

---

## 6. Demo script (about 10 to 12 minutes)

Before presenting: run `site.yml` once (so everything is up), open three terminals in `~/KubeQuiz`, and log in to Grafana once so the dashboard opens fast.

```bash
URL=$(minikube service quiz-app -n kubequiz --url)    # in every terminal you use for curl
```

### Demo step 1: Docker

*Point:* the quiz app is packaged as a container image.

```bash
cat app/Dockerfile                                   # multi-stage, python:3.12-slim, non-root UID 10001, HEALTHCHECK
docker images kubequiz                               # the built image (about 206 MB)
minikube image ls | grep kubequiz                    # the same image loaded into the cluster
kubectl -n kubequiz exec deploy/quiz-app -- id       # uid=10001: runs as non-root
```

### Demo step 2: Kubernetes replicas

*Point:* several identical replicas behind one Service, load-balanced and self-healing.

```bash
kubectl -n kubequiz get deploy,pods,svc,hpa -o wide

# load balancing: each curl opens a new connection, so different pods answer
for i in $(seq 10); do curl -s "$URL/api/info"; echo; done
```

Each line shows a `"pod": "quiz-app-..."` name, and you will see several different pods.

Self-healing (terminal 2 watches, terminal 1 deletes a pod):

```bash
kubectl -n kubequiz get pods -l app.kubernetes.io/component=web -w           # terminal 2

kubectl -n kubequiz delete pod \
  "$(kubectl -n kubequiz get pod -l app.kubernetes.io/component=web -o name | head -1 | cut -d/ -f2)"   # terminal 1
for i in $(seq 5); do curl -s -o /dev/null -w "%{http_code}\n" "$URL/"; done     # still 200 while it is replaced
```

The deleted pod goes to `Terminating`, and a new one is created and becomes `Running` / `1/1` within seconds.

Also open the app in a browser (`$URL`), take a quiz and show the pod name in the footer.

### Demo step 3: Ansible

*Point:* the whole environment is deployed by one idempotent playbook.

```bash
cat ansible/site.yml                         # the six roles
ls ansible/roles
bash scripts/run-playbook.sh site.yml        # second run: PLAY RECAP shows changed=0
```

Optional: change a word in a template (for example `app/kubequiz/templates/index.html`), then run `bash scripts/run-playbook.sh site.yml --tags deploy`. Ansible rebuilds the image and Kubernetes does a rolling update with no downtime. Revert the change afterwards.

### Demo step 4: Horizontal scaling with simulated users

*Point:* the HPA adds pods when simulated students load the system and removes them afterwards.

Terminal 1 (live view of the HPA, pod CPU and pods):

```bash
bash scripts/watch-scaling.sh
```

Terminal 2 (200 simulated students for 5 minutes):

```bash
bash scripts/run-playbook.sh scale-demo.yml
# bigger: bash scripts/run-playbook.sh scale-demo.yml -e demo_users=300 -e demo_duration=6m
```

Browser: Grafana, dashboard **"KubeQuiz: scaling overview"** (replicas, requests/s per pod, CPU vs the 50% target, p50/p95 latency, errors).

What to point out while it runs:

1. Locust starts and ramps up to 200 students (10 new per second). Each one logs in, opens random quizzes, answers, submits and sometimes opens the leaderboard.
2. CPU goes above the 50% target, and **the HPA adds pods** (measured: **3 → 7 within about 20 s**).
3. CPU settles back at about 50% while the load continues: the extra pods share it.
4. The playbook prints the Locust totals (in the measured run: 53,310 requests, **0 failures**) and the **number of quiz submissions graded by each pod**, which proves the new pods really served traffic.
5. After the load stops, the HPA waits its 60 s stabilisation window and **scales back to 3**. The playbook waits for this and prints `Replicas back to 3`.

Alternative, driven by hand: open Locust at http://localhost:8089 (needs `port-forward.sh`), enter 200 users and spawn rate 10, press Start, and stop it whenever you like.

### Likely questions

| Question | Short answer |
|---|---|
| Why does the Deployment have no `replicas:`? | The HPA owns the replica count; a fixed value would be reset on every apply and fight the autoscaler. |
| How do all pods share data? | One PersistentVolume with the SQLite database (WAL mode). Valid on single-node minikube; multi-node would need PostgreSQL. |
| How can any pod serve any step of a quiz? | Pods are stateless: the name and start time are in a signed session cookie, and every pod has the same `SECRET_KEY` from the Secret. |
| Why 200m CPU and 50%? | Measured about 3.6 millicores per request, so roughly one pod per 30 students: about 7 pods for 200. |
| Why did the first scaling test leave new pods idle? | A Service balances per TCP connection, and keep-alive connections stayed on the first 3 pods. The load generator now reconnects per quiz attempt, like an idle browser. |

---

## 7. Tear down

```bash
bash scripts/run-playbook.sh teardown.yml                            # remove the app and monitoring
bash scripts/run-playbook.sh teardown.yml -e destroy_cluster=true    # delete the whole minikube cluster
```

To pause instead of deleting: `minikube stop` (and `minikube start`, then `site.yml`, to resume).

---

## 8. Running the tests (optional)

```bash
sudo apt install -y python3-venv
cd ~/KubeQuiz/app
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest              # 22 tests
.venv/bin/python -m flake8 kubequiz tests
```

---

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `permission denied while trying to connect to the Docker daemon socket` | You are not in the `docker` group yet: `sudo usermod -aG docker $USER`, then log out and in |
| `The "docker" driver should not be used with root privileges` | Don't use `sudo` for the scripts or playbooks |
| `RSRC_INSUFFICIENT_CORES` or a memory error from `minikube start` | Use the [small machine](#small-machines) settings |
| `unknown flag: --provenance` during the build | buildx is missing: `sudo apt install docker-buildx-plugin` (or `docker-buildx`) |
| `ansible-playbook: command not found` | Run `bash scripts/bootstrap.sh` first; use `scripts/run-playbook.sh`, which sets the PATH |
| A download times out on the first run | Re-run the same command; downloads retry and already-installed tools are skipped |
| HPA `TARGETS` shows `<unknown>` | metrics-server is still starting; wait about a minute |
| New pods stay `Pending` during the scale demo | The node is out of CPU (common with 2 CPUs); the demo still shows scaling up to what fits |
| `port-forward.sh` says the address is already in use | Another program uses 8080/8089/3000/9090; stop it, or close an old `port-forward.sh` |
| Browser always shows the same pod | Expected through port-forward, and browsers keep connections open; use the `curl` loop on the NodePort URL |

---

## 10. Screenshots for the report

Take these during a run; the process report has a placeholder for each:

1. `docker images kubequiz` and the compose app in the browser
2. `kubectl -n kubequiz get deploy,pods,svc,hpa -o wide` with 3/3 ready
3. The `curl ... /api/info` loop showing different pods
4. Self-healing: the deleted pod and its replacement
5. `site.yml` first run recap, and the second run with `changed=0`
6. The app: home page with the pod name in the footer, a quiz, the result, the leaderboard, admin
7. `watch-scaling.sh` during the scale-out (HPA at 6 or 7 replicas)
8. Grafana "KubeQuiz: scaling overview" during the scale-out
9. Locust statistics, and the `scale-demo.yml` output with submissions per pod
