# KubeQuiz: Kubernetes-Based Online Quiz System.

A scalable online examination platform, built as **DevOps Project 7**:

| Requirement | How KubeQuiz does it |
|---|---|
| **Docker**: quiz application containers | Flask app in a multi-stage, non-root image (`app/Dockerfile`), plus `docker-compose.yml` for local development |
| **Kubernetes**: multiple application replicas | Deployment with **3 to 10 replicas** behind a Service; shared SQLite volume; health probes; rolling updates |
| **Ansible**: automated deployment | `ansible/site.yml` installs the tools, starts minikube, builds the image, and deploys the app, monitoring and the load generator; idempotent |
| **Extension**: horizontal scaling with simulated users | HorizontalPodAutoscaler (50% CPU) + **Locust** simulated students; `ansible/scale-demo.yml` shows the scale-out and scale-in; Grafana dashboard |

**Run it on Linux (Ubuntu / Mint): [docs/LINUX_RUN_GUIDE.md](docs/LINUX_RUN_GUIDE.md)**: setup, usage and a demo script.

Project documents: [PRD](docs/PRD.md) · [progress log](CONTEXT.md) · [design decisions](DECISIONS.md)

---

## Architecture

```mermaid
flowchart LR
    subgraph HOST["Linux host: Ubuntu / Mint (Ansible control node)"]
        A[ansible-playbook site.yml]
    end
    subgraph MK["minikube (Docker driver)"]
        subgraph NS["namespace: kubequiz"]
            SVC[Service quiz-app<br/>NodePort 30080]
            HPA[HPA 3..10<br/>CPU 50%]
            subgraph DEP[Deployment quiz-app]
                P1[pod] --- P2[pod] --- P3[pod ...]
            end
            PVC[(PVC quiz-data<br/>SQLite WAL)]
            JOB[Job db-init]
            LM[Locust master] --> LW[Locust workers]
        end
        subgraph MON["namespace: monitoring"]
            PROM[Prometheus] --> GRAF[Grafana]
        end
        MS[metrics-server]
    end
    U((Students / browser)) --> SVC
    LW -- simulated students --> SVC
    SVC --> DEP
    DEP --> PVC
    JOB --> PVC
    MS -- CPU --> HPA
    HPA -- scales --> DEP
    PROM -- scrape /metrics --> DEP
    A -- builds image + applies manifests --> MK
```

**Request flow:** the Service load-balances every request to any ready pod. Pods are **stateless**: the student's name and quiz start time live in a signed session cookie, and all pods share one `SECRET_KEY`. Any replica can therefore serve any step of a quiz, and each page footer shows which pod served it.

**Data:** every replica mounts the same PersistentVolume holding `quiz.db`. SQLite runs in WAL mode with a busy timeout. This works because minikube is a single node; a multi-node cluster would need Postgres (see [D-002](DECISIONS.md)).

## Features

- **Students:** enter a name, take a timed multiple-choice quiz (auto-submit at 0; the time limit is also enforced on the server), see the score with a per-question review, and see the leaderboard.
- **Admin** (`/admin`, password from a Kubernetes Secret): create, edit and delete quizzes; add and delete questions; see totals. Forms are CSRF-protected.
- **Ops endpoints:** `/healthz` (liveness), `/readyz` (readiness, checks the DB), `/metrics` (Prometheus), `/api/info` (shows which pod answered), `/api/stats`, `/api/quizzes`.

## Repository layout

```
app/                Flask application, tests, Dockerfile, gunicorn config
loadtest/           locustfile.py (simulated students), used by compose, K8s and CI
k8s/                Plain Kubernetes manifests (kubectl-apply-able)
  locust/           Locust master/workers + headless load-test Job
  monitoring/       ServiceMonitor for Prometheus
monitoring/         kube-prometheus-stack values + Grafana dashboard JSON
ansible/            site.yml, teardown.yml, scale-demo.yml, roles/
scripts/            bootstrap, playbook runner, port-forward, watch, e2e smoke test
.github/workflows/  CI: lint, tests, manifest/Ansible validation, kind E2E, GHCR publish
```

---

## 1. Quick start with Docker only

```bash
docker compose up --build                 # app on http://localhost:8080
docker compose --profile load up          # + Locust UI on http://localhost:8089
```
Admin password: `admin`.

## 2. Full Kubernetes deployment (Linux: Ubuntu / Mint)

**You need:** Docker Engine with the buildx plugin, your user in the `docker` group, 4 CPU cores and 8 GB RAM. Step-by-step setup: [docs/LINUX_RUN_GUIDE.md](docs/LINUX_RUN_GUIDE.md). (WSL2 Ubuntu with Docker Desktop's WSL integration also works.)

```bash
cd ~/KubeQuiz

# one-time: installs uv, ansible-core and the kubernetes.core collection into ~/.local (no sudo)
bash scripts/bootstrap.sh

# everything else: minikube, kubectl, helm, cluster, image, app, monitoring, Locust
bash scripts/run-playbook.sh site.yml
```
Run `site.yml` a second time: every task reports `ok`, nothing `changed`. That is idempotency.

Useful variants:
```bash
bash scripts/run-playbook.sh site.yml --tags deploy               # rebuild + redeploy only the app
bash scripts/run-playbook.sh site.yml -e enable_monitoring=false  # lighter, no Prometheus/Grafana
```

Open the UIs on localhost (or use the NodePort directly: `minikube service quiz-app -n kubequiz --url`):
```bash
bash scripts/port-forward.sh
```
| What | URL | Login |
|---|---|---|
| Quiz app | http://localhost:8080 | admin password `admin123` |
| Locust | http://localhost:8089 | |
| Grafana | http://localhost:3000 | `admin` / `admin` |
| Prometheus | http://localhost:9090 | |

> `scripts/run-playbook.sh` sets `ANSIBLE_CONFIG` and the PATH. Under WSL it is required: a repo on `/mnt/<drive>` is world-writable, and Ansible then ignores an `ansible.cfg` in the current directory.

### What `site.yml` does

| Role | Steps |
|---|---|
| `prereqs` | Checks Docker; downloads pinned **minikube v1.39.0, kubectl v1.37.0, helm v3.22.1** (checksum-verified) into `~/.local/bin` |
| `cluster` | `minikube start` (4 CPUs, 4600 MB, Kubernetes v1.37.0) if not running; enables **metrics-server**; waits for the node |
| `build` | Builds `kubequiz:1.0.0` with the host's Docker and loads it into minikube (no registry); reports `changed` only if the image ID changed |
| `deploy` | Namespace → Secret (from `group_vars`) → ConfigMap + PVC → **db-init Job** (once) → Deployment + Service + HPA → stamps the image ID on the pod template (rolls pods only when the image changed) → waits for 3 ready replicas |
| `monitoring` | Helm installs **kube-prometheus-stack 93.1.0** (slim values), the Grafana dashboard ConfigMap and the ServiceMonitor |
| `loadtest` | locustfile ConfigMap (from `loadtest/locustfile.py`), Locust master + 2 workers |

Settings live in [`ansible/group_vars/all.yml`](ansible/group_vars/all.yml). For real deployments, encrypt the secrets with `ansible-vault encrypt_string`.

## 3. The scaling demo (the "extension")

Terminal 1:
```bash
bash scripts/watch-scaling.sh        # live: HPA, pod CPU, pods
```
Terminal 2:
```bash
bash scripts/run-playbook.sh scale-demo.yml
# or with your own numbers:
bash scripts/run-playbook.sh scale-demo.yml -e demo_users=500 -e demo_duration=8m
```
What happens:
1. The playbook writes the load profile (default **200 simulated students, +10/s, 5 minutes**) and starts the headless Locust Job.
2. Each simulated student logs in, opens random quizzes, answers, submits, and checks the leaderboard.
3. Pod CPU rises above 50% of the 200m request, and the **HPA adds pods** (up to +4 per 15 s, max 10). The playbook waits until at least 5 replicas are running. As measured, one request costs about 3.6 millicores of CPU, so expect roughly **one pod per 30 simulated students**: about 7 pods for 200 users, and the 10-pod cap from about 300.
4. The playbook prints the Locust summary (requests, failures, latency).
5. When the load stops, the HPA **scales back to 3** after a 60 s stabilization window.

You can also drive it by hand from the Locust UI (http://localhost:8089) and watch the Grafana dashboard **"KubeQuiz: scaling overview"**: replicas (current, desired, max), CPU per pod against the target, requests per second per pod, p50/p95 latency, 5xx errors and quiz submissions per minute.

Other things worth showing:
```bash
# load balancing: different pods answer (use the NodePort; port-forward pins one pod)
URL=$(minikube service quiz-app -n kubequiz --url)
for i in $(seq 10); do curl -s "$URL/api/info"; echo; done

# self-healing: delete a pod, the Deployment replaces it, no downtime
kubectl -n kubequiz delete --wait=false \
  "$(kubectl -n kubequiz get pod -l app.kubernetes.io/component=web -o name | head -1)"
kubectl -n kubequiz get pods -w
```

### Measured results (live minikube, 2026-11-09)

200 simulated students for 5 minutes (`scale-demo.yml`), minikube with 4 CPUs, pods requesting 200m CPU, HPA target 50%:

| | Run 1: keep-alive connections | Run 2: reconnect per quiz attempt |
|---|---|---|
| Replicas | 3 → 6 → 3 | 3 → **7** → 3 |
| Pods that actually served traffic | **3 of 6** | **7 of 7** |
| Requests / failures | 52,362 / 0 | 53,310 / **0** |
| Throughput | 174.7 req/s | 177.9 req/s |
| Median / p95 / p99 / max latency | 8 / 78 / 1100 / 3200 ms | 10 / 97 / **470** / **1754** ms |

Timelines (replicas and CPU sampled every 20 s with `scripts/record-scaling.sh`) are in [`docs/results/`](docs/results/). Run 2 is textbook HPA behaviour: CPU spikes to **129%**, the HPA goes **3 → 7 within ~20 s**, average CPU then **settles at exactly the 50% target** for the rest of the load, and when the load ends it scales in **7 → 6 → 3** (limited to 50% per 30 s after the 60 s stabilization window).

**Lesson from run 1:** the HPA scaled out correctly (CPU hit 91%), but the new pods received **no traffic**. A Kubernetes Service balances per TCP *connection*, and every simulated student had opened a keep-alive connection to one of the original 3 pods before the scale-out. Average CPU sat at about 54% only because 3 pods ran at ~108% while 3 sat idle. Making each student reconnect at the start of a quiz attempt, as a browser does after being idle, spread the load over all 7 pods and more than halved the tail latency. In production the same problem is solved with shorter keep-alive timeouts or L7 (ingress/service-mesh) load balancing. See [D-035](DECISIONS.md).

## 4. Tear down

```bash
bash scripts/run-playbook.sh teardown.yml                          # remove app + monitoring
bash scripts/run-playbook.sh teardown.yml -e destroy_cluster=true  # delete minikube entirely
```

---

## Testing and CI

```bash
cd app
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest            # 22 tests
.venv/bin/python -m flake8 kubequiz tests
```

The tests cover scoring, the full quiz flow, late submission, **statelessness** (a second app instance, standing in for another pod, accepts the first one's session), admin CRUD + CSRF, health, the API and metrics.

[GitHub Actions](.github/workflows/ci.yml) runs these jobs on every push and PR:

| Job | What it checks |
|---|---|
| `test` | flake8 + pytest |
| `infra-lint` | kubeconform (strict) on `k8s/`, `ansible-playbook --syntax-check`, ansible-lint, shellcheck, dashboard JSON |
| `e2e` | Builds the image, creates a **kind** cluster, runs [`scripts/e2e-smoke.sh`](scripts/e2e-smoke.sh): seed Job, 3 ready replicas, in-cluster requests spread over ≥2 pods, a 30 s Locust run with **0 failures**, attempts stored in the shared DB |
| `publish` | On `main` only: pushes `ghcr.io/<owner>/kubequiz:{1.0.0, sha-…, latest}` |

## Kubernetes design notes

- **The HPA owns the replica count.** The Deployment has no `replicas:` field; otherwise every `apply` would reset it and fight the autoscaler.
- **Probes:** a `startupProbe` and `livenessProbe` on `/healthz`, plus a `readinessProbe` on `/readyz`. A pod whose DB is unreachable is taken out of the Service without being restarted.
- **Zero-downtime updates:** `maxUnavailable: 0`, `maxSurge: 1`, a `preStop` sleep and gunicorn's graceful timeout.
- **Hardening:** runs as non-root UID 10001, read-only root filesystem, all capabilities dropped, no privilege escalation; secrets come only from a Secret.
- **Resource requests** (cpu 200m / mem 128Mi) are what the HPA's CPU percentage is calculated against.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `docker info` fails / permission denied | Linux: `sudo usermod -aG docker $USER`, then log out and in. WSL: start Docker Desktop and enable WSL integration |
| HPA `TARGETS` shows `<unknown>` | metrics-server is still starting; wait about 1 minute (`kubectl -n kube-system get deploy metrics-server`) |
| `minikube start` fails on CPUs/memory | `-e minikube_cpus=2 -e minikube_memory_mb=3500` (and `minikube delete` first if it exists) |
| Grafana/Prometheus too heavy | `-e enable_monitoring=false` |
| Ansible ignores `ansible.cfg` | Use `scripts/run-playbook.sh` (see above) |

## Known limitations

- SQLite on a shared single-node volume: correct on minikube, not for multi-node clusters (use Postgres there).
- Student identity is just a display name, and the demo secrets in `group_vars` are plaintext (use Ansible Vault in real use).

## Screenshots

_Add for the report: app home page with the pod name in the footer · `kubectl get hpa -w` during the demo · Grafana dashboard during scale-out · Locust UI · Ansible `site.yml` recap._
