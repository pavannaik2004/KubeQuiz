This file is a merged representation of the entire codebase, combined into a single document by Repomix.
The content has been processed where security check has been disabled.

# File Summary

## Purpose
This file contains a packed representation of the entire repository's contents.
It is designed to be easily consumable by AI systems for analysis, code review,
or other automated processes.

## File Format
The content is organized as follows:
1. This summary section
2. Repository information
3. Directory structure
4. Repository files (if enabled)
5. Multiple file entries, each consisting of:
  a. A header with the file path (## File: path/to/file)
  b. The full contents of the file in a code block

## Usage Guidelines
- This file should be treated as read-only. Any changes should be made to the
  original repository files, not this packed version.
- When processing this file, use the file path to distinguish
  between different files in the repository.
- Be aware that this file may contain sensitive information. Handle it with
  the same level of security as you would the original repository.

## Notes
- Some files may have been excluded based on .gitignore rules and Repomix's configuration
- Binary files are not included in this packed representation. Please refer to the Repository Structure section for a complete list of file paths, including binary files
- Files matching patterns in .gitignore are excluded
- Files matching default ignore patterns are excluded
- Security check has been disabled - content may contain sensitive information
- Files are sorted by Git change count (files with more changes are at the bottom)

# Directory Structure
````
.github/
  workflows/
    ci.yml
ansible/
  group_vars/
    all.yml
  roles/
    build/
      tasks/
        main.yml
    cluster/
      tasks/
        main.yml
    deploy/
      tasks/
        main.yml
    loadtest/
      tasks/
        locustfile.yml
        main.yml
    monitoring/
      tasks/
        main.yml
      templates/
        dashboard-configmap.yaml.j2
    prereqs/
      tasks/
        main.yml
  ansible.cfg
  inventory.ini
  requirements.yml
  scale-demo.yml
  site.yml
  teardown.yml
app/
  kubequiz/
    routes/
      __init__.py
      admin.py
      api.py
      health.py
      quiz.py
    static/
      style.css
      timer.js
    templates/
      admin/
        dashboard.html
        edit_quiz.html
        login.html
      base.html
      index.html
      leaderboard.html
      quiz.html
      result.html
    __init__.py
    db.py
    metrics.py
    schema.sql
    scoring.py
    seed.py
  tests/
    conftest.py
    test_admin.py
    test_health_api.py
    test_quiz_flow.py
    test_scoring.py
  .dockerignore
  .flake8
  Dockerfile
  gunicorn.conf.py
  pytest.ini
  requirements-dev.txt
  requirements.txt
docs/
  results/
    run1-keepalive-pinned.csv
    run2-reconnect-balanced.csv
  PRD.md
k8s/
  locust/
    demo-settings.yaml
    headless-job.yaml
    locust.yaml
  monitoring/
    servicemonitor.yaml
  configmap.yaml
  db-init-job.yaml
  deployment.yaml
  hpa.yaml
  namespace.yaml
  pvc.yaml
  secret.example.yaml
  service.yaml
loadtest/
  locustfile.py
monitoring/
  dashboard-kubequiz.json
  values.yaml
scripts/
  e2e-smoke.sh
  port-forward.sh
  record-scaling.sh
  run-playbook.sh
  watch-scaling.sh
  wsl-bootstrap.sh
.gitattributes
.gitignore
CONTEXT.md
DECISIONS.md
docker-compose.yml
README.md
````

# Files

## File: .github/workflows/ci.yml
````yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

env:
  IMAGE_NAME: kubequiz
  APP_VERSION: "1.0.0"

jobs:
  test:
    name: Lint & unit tests
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: app
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: app/requirements-dev.txt
      - run: pip install -r requirements-dev.txt
      - run: flake8 kubequiz tests
      - run: pytest -v

  infra-lint:
    name: Validate K8s / Ansible / shell
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - name: kubeconform (strict, K8s schemas)
        run: |
          curl -sSL https://github.com/yannh/kubeconform/releases/download/v0.6.7/kubeconform-linux-amd64.tar.gz | tar xz
          ./kubeconform -summary -strict -skip ServiceMonitor k8s/
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - name: Ansible syntax check + lint
        env:
          ANSIBLE_CONFIG: ${{ github.workspace }}/ansible/ansible.cfg
        run: |
          pip install ansible-core==2.18.20 kubernetes==37.0.2 ansible-lint
          ansible-galaxy collection install -r ansible/requirements.yml
          cd ansible
          for p in site.yml teardown.yml scale-demo.yml; do ansible-playbook --syntax-check "$p"; done
          ansible-lint --offline site.yml teardown.yml scale-demo.yml roles
      - name: shellcheck
        run: shellcheck scripts/*.sh
      - name: Grafana dashboard is valid JSON
        run: python -m json.tool monitoring/dashboard-kubequiz.json >/dev/null

  e2e:
    name: E2E on a kind cluster
    needs: [test, infra-lint]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - name: Build image
        run: docker build --build-arg "APP_VERSION=${APP_VERSION}" -t "kubequiz:${APP_VERSION}" app
      - name: Create kind cluster
        uses: helm/kind-action@v1
        with:
          cluster_name: kubequiz
      - name: Load image into kind
        run: kind load docker-image "kubequiz:${APP_VERSION}" --name kubequiz
      - name: Smoke test
        run: bash scripts/e2e-smoke.sh

  publish:
    name: Build & push image (GHCR)
    needs: [e2e]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v7
      - uses: docker/setup-buildx-action@v4
      - uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/${{ github.repository_owner }}/${{ env.IMAGE_NAME }}
          tags: |
            type=raw,value=${{ env.APP_VERSION }}
            type=sha,prefix=sha-
            type=raw,value=latest
      - uses: docker/build-push-action@v7
        with:
          context: app
          push: true
          build-args: APP_VERSION=${{ env.APP_VERSION }}
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
````

## File: ansible/group_vars/all.yml
````yaml
---
# ---- paths -------------------------------------------------------------------
repo_dir: "{{ playbook_dir | dirname }}"
k8s_dir: "{{ repo_dir }}/k8s"
local_bin: "{{ ansible_env.HOME }}/.local/bin"
tools_dir: "{{ ansible_env.HOME }}/.local/share/kubequiz-tools"

# ---- tool versions (pinned for reproducible runs, D-027) -----------------------
minikube_version: v1.39.0
kubectl_version: v1.37.0
helm_version: v3.22.1            # Helm 3 line: kubernetes.core.helm targets Helm 3
kubernetes_version: v1.37.0      # minikube v1.39.0 default

# ---- minikube --------------------------------------------------------------------
# The Docker Desktop VM has ~8 GB; leave room for Docker itself (D-028).
minikube_profile: minikube
minikube_driver: docker
minikube_cpus: 4
minikube_memory_mb: 4600

# ---- application -------------------------------------------------------------
app_namespace: kubequiz
app_version: "1.0.0"
app_image: "kubequiz:{{ app_version }}"   # must match k8s/deployment.yaml & db-init-job.yaml

# Secrets: fine for a local demo. For anything real, move these into an
# encrypted file:  ansible-vault encrypt_string 'value' --name 'admin_password'
admin_password: admin123
flask_secret_key: kubequiz-demo-secret-change-me-0f3a9c

# ---- optional components -------------------------------------------------------
enable_monitoring: true
enable_loadtest: true

monitoring_namespace: monitoring
monitoring_release: monitoring
kps_chart_version: "93.1.0"          # prometheus-community/kube-prometheus-stack
grafana_admin_password: admin

# ---- scale demo (scale-demo.yml) -------------------------------------------------
demo_users: 200                       # ~1 pod per 30 users at 200m/50% (D-032)
demo_spawn_rate: 10
demo_duration: 5m
demo_expect_replicas: 5               # playbook waits until the HPA reaches this
````

## File: ansible/roles/build/tasks/main.yml
````yaml
---
# Build the app image with the host's Docker (Docker Desktop) and load it into
# minikube, so no registry is needed (D-012). minikube v1.39 uses containerd,
# where `minikube docker-env` is unsupported, hence build-then-load.
#
# Idempotency (D-034): the image ID is stable across cached rebuilds (no
# provenance/SBOM attestations). The image is (re)loaded into minikube only
# when the ID differs from the one the running Deployment was stamped with,
# or the cluster does not have the tag at all.

- name: Read the image ID the running Deployment was built from
  kubernetes.core.k8s_info:
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: quiz-app
  register: build_current_deploy

- name: Build the app image and load it into minikube as {{ app_image }}
  ansible.builtin.shell: |
    set -euo pipefail
    # No provenance/SBOM attestations: they embed a build timestamp, which
    # gives a new image ID on every build and breaks idempotency.
    docker build --quiet --provenance=false --sbom=false \
      --build-arg APP_VERSION={{ app_version }} \
      -t {{ app_image }} {{ repo_dir }}/app >/dev/null
    id="$(docker images -q --no-trunc {{ app_image }})"
    echo "IMAGE_ID=${id}"
    if [ "$id" != "{{ build_deployed_id }}" ] || \
       ! minikube -p {{ minikube_profile }} image ls | grep -Fxq "docker.io/library/{{ app_image }}"; then
      minikube -p {{ minikube_profile }} image load --overwrite=true {{ app_image }}
      echo "CHANGED"
    fi
  args:
    executable: /bin/bash
  vars:
    build_deployed_id: >-
      {{ (build_current_deploy.resources | first | default({}))
         .get('spec', {}).get('template', {}).get('metadata', {})
         .get('annotations', {}).get('kubequiz/image-id', 'none') }}
  register: build_result
  changed_when: "'CHANGED' in build_result.stdout_lines"

- name: Remember the image ID (used to roll pods when the image changes)
  ansible.builtin.set_fact:
    build_image_id: "{{ build_result.stdout_lines | select('match', '^IMAGE_ID=') | first | regex_replace('^IMAGE_ID=', '') }}"
````

## File: ansible/roles/cluster/tasks/main.yml
````yaml
---
# Start (or reuse) the minikube cluster and make sure metrics-server, which
# feeds the HorizontalPodAutoscaler, is running.

- name: Read minikube status
  ansible.builtin.command: minikube status -p {{ minikube_profile }} -o json
  register: cluster_status
  changed_when: false
  failed_when: false

- name: Decide whether the cluster is already up
  ansible.builtin.set_fact:
    cluster_running: >-
      {{ cluster_status.rc == 0 and
         (cluster_status.stdout | from_json).get('APIServer') == 'Running' }}

- name: Start minikube with Kubernetes {{ kubernetes_version }}
  ansible.builtin.command: >-
    minikube start
    -p {{ minikube_profile }}
    --driver={{ minikube_driver }}
    --cpus={{ minikube_cpus }}
    --memory={{ minikube_memory_mb }}
    --kubernetes-version={{ kubernetes_version }}
    --addons=metrics-server
    --wait=all
  when: not cluster_running
  changed_when: true

- name: List minikube addons
  ansible.builtin.command: minikube addons list -p {{ minikube_profile }} -o json
  register: cluster_addons
  changed_when: false

- name: Enable metrics-server addon
  ansible.builtin.command: minikube addons enable metrics-server -p {{ minikube_profile }}
  when: (cluster_addons.stdout | from_json)['metrics-server']['Status'] != 'enabled'
  changed_when: true

- name: Wait for the node to be Ready
  kubernetes.core.k8s_info:
    kind: Node
    wait: true
    wait_condition: {type: Ready, status: "True"}
    wait_timeout: 300

- name: Wait for metrics-server to be available
  kubernetes.core.k8s_info:
    kind: Deployment
    namespace: kube-system
    name: metrics-server
    wait: true
    wait_condition: {type: Available, status: "True"}
    wait_timeout: 300
````

## File: ansible/roles/deploy/tasks/main.yml
````yaml
---
# Apply the manifests in k8s/ in dependency order and wait until the app is
# actually serving. Every step is declarative, so re-runs report "ok".

- name: Namespace
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/namespace.yaml"
    apply: true

- name: Secret (from group_vars, never stored in k8s/)
  kubernetes.core.k8s:
    apply: true
    definition:
      apiVersion: v1
      kind: Secret
      metadata:
        name: quiz-secret
        namespace: "{{ app_namespace }}"
        labels: {app.kubernetes.io/name: kubequiz}
      type: Opaque
      stringData:
        SECRET_KEY: "{{ flask_secret_key }}"
        ADMIN_PASSWORD: "{{ admin_password }}"
  no_log: true

- name: ConfigMap and PersistentVolumeClaim
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/{{ item }}"
    apply: true
  loop:
    - configmap.yaml
    - pvc.yaml

# Job pod templates are immutable and the seed only has to happen once per
# volume, so the Job is created only if it does not exist yet (D-023).
- name: Look for an existing db-init Job
  kubernetes.core.k8s_info:
    kind: Job
    namespace: "{{ app_namespace }}"
    name: quiz-db-init
  register: deploy_db_init_job

- name: Create db-init Job (schema + sample quizzes)
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/db-init-job.yaml"
    state: present
  when: deploy_db_init_job.resources | length == 0

- name: Wait for db-init Job to complete
  kubernetes.core.k8s_info:
    kind: Job
    namespace: "{{ app_namespace }}"
    name: quiz-db-init
    wait: true
    wait_condition: {type: Complete, status: "True"}
    wait_timeout: 240

- name: Deployment, Service and HorizontalPodAutoscaler
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/{{ item }}"
    apply: true
  loop:
    - deployment.yaml
    - service.yaml
    - hpa.yaml

# The tag stays the same (kubequiz:1.0.0) across rebuilds, so stamp the pod
# template with the image ID: a new build changes the annotation, which makes
# Kubernetes do a rolling update. Same build -> no change (D-022).
- name: Roll pods when the image content changed
  kubernetes.core.k8s:
    state: patched
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: quiz-app
    definition:
      spec:
        template:
          metadata:
            annotations:
              kubequiz/image-id: "{{ build_image_id | default('unknown') }}"

- name: Wait for the rollout to finish
  kubernetes.core.k8s_info:
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: quiz-app
    wait: true
    wait_condition: {type: Available, status: "True"}
    wait_timeout: 300
  register: deploy_app

- name: Wait until the HPA has brought replicas up to its minimum
  kubernetes.core.k8s_info:
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: quiz-app
  register: deploy_app
  until: (deploy_app.resources[0].status.readyReplicas | default(0)) >= 3
  retries: 30
  delay: 5

- name: Summary
  ansible.builtin.debug:
    msg: >-
      quiz-app ready replicas:
      {{ deploy_app.resources[0].status.readyReplicas | default(0) }}
      (image {{ app_image }}, id {{ (build_image_id | default('?'))[7:19] }})
````

## File: ansible/roles/loadtest/tasks/locustfile.yml
````yaml
---
# Shared by the loadtest role and scale-demo.yml.
- name: Locustfile ConfigMap from loadtest/locustfile.py
  kubernetes.core.k8s:
    apply: true
    definition:
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: locustfile
        namespace: "{{ app_namespace }}"
        labels: {app.kubernetes.io/name: locust}
      data:
        locustfile.py: "{{ lookup('ansible.builtin.file', repo_dir + '/loadtest/locustfile.py') }}"
````

## File: ansible/roles/loadtest/tasks/main.yml
````yaml
---
# Locust master (web UI) + workers inside the cluster. The locustfile is read
# from loadtest/locustfile.py so there is a single copy of it (D-024).

- name: Locustfile ConfigMap
  ansible.builtin.include_tasks: locustfile.yml

- name: Locust master, service and workers
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/locust/locust.yaml"
    apply: true

# Pods only read the ConfigMap at start-up, so restart them if the script changed.
- name: Restart Locust when the locustfile changed
  kubernetes.core.k8s:
    state: patched
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: "{{ item }}"
    definition:
      spec:
        template:
          metadata:
            annotations:
              kubequiz/locustfile-sha: "{{ lookup('ansible.builtin.file', repo_dir + '/loadtest/locustfile.py') | hash('sha1') }}"
  loop: [locust-master, locust-worker]

- name: Wait for Locust master
  kubernetes.core.k8s_info:
    kind: Deployment
    namespace: "{{ app_namespace }}"
    name: locust-master
    wait: true
    wait_condition: {type: Available, status: "True"}
    wait_timeout: 300
````

## File: ansible/roles/monitoring/tasks/main.yml
````yaml
---
# Prometheus + Grafana via the kube-prometheus-stack Helm chart, a
# ServiceMonitor for the app and the KubeQuiz Grafana dashboard.

# The chart is pulled from the OCI registry on ghcr.io rather than the classic
# Helm repo, whose tarballs are GitHub release assets (they returned 504 /
# connection resets during the first live run, see D-033).
- name: Install kube-prometheus-stack {{ kps_chart_version }}
  kubernetes.core.helm:
    name: "{{ monitoring_release }}"
    chart_ref: oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack
    chart_version: "{{ kps_chart_version }}"
    release_namespace: "{{ monitoring_namespace }}"
    create_namespace: true
    # Passed inline (not values_files): with values_files the module cannot
    # tell "no change" without the helm-diff plugin and upgrades every run.
    values: >-
      {{ lookup('ansible.builtin.file', repo_dir + '/monitoring/values.yaml') | from_yaml
         | combine({'grafana': {'adminPassword': grafana_admin_password}}, recursive=true) }}
    wait: true
    timeout: 10m
  register: monitoring_helm
  until: monitoring_helm is succeeded
  retries: 4
  delay: 10

# Rendered through a template (YAML block scalar) on purpose: passing JSON
# text through a plain "{{ }}" value makes Ansible turn it into a dict.
- name: KubeQuiz Grafana dashboard (picked up by the Grafana sidecar)
  kubernetes.core.k8s:
    apply: true
    template: dashboard-configmap.yaml.j2

- name: ServiceMonitor for quiz-app
  kubernetes.core.k8s:
    src: "{{ k8s_dir }}/monitoring/servicemonitor.yaml"
    apply: true
````

## File: ansible/roles/monitoring/templates/dashboard-configmap.yaml.j2
````jinja
apiVersion: v1
kind: ConfigMap
metadata:
  name: kubequiz-dashboard
  namespace: {{ monitoring_namespace }}
  labels:
    grafana_dashboard: "1"
data:
  kubequiz.json: |
    {{ lookup('ansible.builtin.file', repo_dir + '/monitoring/dashboard-kubequiz.json') | indent(4) }}
````

## File: ansible/roles/prereqs/tasks/main.yml
````yaml
---
# Install minikube, kubectl and helm into ~/.local/bin without sudo (D-020).
# Each binary is downloaded to a versioned file and symlinked, so changing a
# version in group_vars installs the new one and re-runs are no-ops.

- name: Map CPU architecture to release naming
  ansible.builtin.set_fact:
    prereqs_arch: "{{ {'x86_64': 'amd64', 'aarch64': 'arm64'}[ansible_architecture] }}"

- name: Docker must be reachable (Docker Desktop + WSL integration)
  ansible.builtin.command: docker info --format '{{ "{{" }}.ServerVersion{{ "}}" }}'
  register: prereqs_docker_info
  changed_when: false
  failed_when: prereqs_docker_info.rc != 0

- name: Create tool directories
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    mode: "0755"
  loop:
    - "{{ local_bin }}"
    - "{{ tools_dir }}"

# Each versioned binary is checksum-verified when it is first downloaded
# (get_url writes to a temp file and only moves it into place on success).
# Skip the download entirely when it already exists: with a checksum URL,
# get_url would otherwise re-fetch the checksum on every run, so a re-run
# would need the network (D-033).
- name: Check which tool versions are already installed
  ansible.builtin.stat:
    path: "{{ tools_dir }}/{{ item }}"
  loop:
    - "minikube-{{ minikube_version }}"
    - "kubectl-{{ kubectl_version }}"
  register: prereqs_installed

- name: Download minikube {{ minikube_version }}
  when: not prereqs_installed.results[0].stat.exists
  ansible.builtin.get_url:
    url: "https://github.com/kubernetes/minikube/releases/download/{{ minikube_version }}/minikube-linux-{{ prereqs_arch }}"
    checksum: "sha256:https://github.com/kubernetes/minikube/releases/download/{{ minikube_version }}/minikube-linux-{{ prereqs_arch }}.sha256"
    dest: "{{ tools_dir }}/minikube-{{ minikube_version }}"
    mode: "0755"
    timeout: 60
  register: prereqs_minikube_dl
  until: prereqs_minikube_dl is succeeded
  retries: 5
  delay: 5

- name: Download kubectl {{ kubectl_version }}
  when: not prereqs_installed.results[1].stat.exists
  ansible.builtin.get_url:
    url: "https://dl.k8s.io/release/{{ kubectl_version }}/bin/linux/{{ prereqs_arch }}/kubectl"
    checksum: "sha256:https://dl.k8s.io/release/{{ kubectl_version }}/bin/linux/{{ prereqs_arch }}/kubectl.sha256"
    dest: "{{ tools_dir }}/kubectl-{{ kubectl_version }}"
    mode: "0755"
    timeout: 60
  register: prereqs_kubectl_dl
  until: prereqs_kubectl_dl is succeeded
  retries: 5
  delay: 5

- name: Create helm version directory
  ansible.builtin.file:
    path: "{{ tools_dir }}/helm-{{ helm_version }}"
    state: directory
    mode: "0755"

- name: Download and unpack helm {{ helm_version }}
  ansible.builtin.unarchive:
    src: "https://get.helm.sh/helm-{{ helm_version }}-linux-{{ prereqs_arch }}.tar.gz"
    dest: "{{ tools_dir }}/helm-{{ helm_version }}"
    remote_src: true
    extra_opts: ["--strip-components=1"]
    creates: "{{ tools_dir }}/helm-{{ helm_version }}/helm"
  register: prereqs_helm_dl
  until: prereqs_helm_dl is succeeded
  retries: 5
  delay: 5

- name: Link tools into {{ local_bin }}
  ansible.builtin.file:
    src: "{{ item.src }}"
    dest: "{{ local_bin }}/{{ item.name }}"
    state: link
    force: true
  loop:
    - {name: minikube, src: "{{ tools_dir }}/minikube-{{ minikube_version }}"}
    - {name: kubectl, src: "{{ tools_dir }}/kubectl-{{ kubectl_version }}"}
    - {name: helm, src: "{{ tools_dir }}/helm-{{ helm_version }}/helm"}

- name: Report tool versions
  ansible.builtin.command: "{{ item }}"
  loop:
    - minikube version --short
    - kubectl version --client
    - helm version --short
  register: prereqs_tool_versions
  changed_when: false

- name: Tool versions
  ansible.builtin.debug:
    msg: "{{ prereqs_tool_versions.results | map(attribute='stdout') | list }}"
````

## File: ansible/ansible.cfg
````ini
[defaults]
inventory = inventory.ini
roles_path = roles
collections_path = ~/.ansible/collections
stdout_callback = default
callback_result_format = yaml
retry_files_enabled = False
interpreter_python = auto_silent
host_key_checking = False
nocows = True

[inventory]
enable_plugins = ini
````

## File: ansible/inventory.ini
````ini
# The control node and the target are the same WSL machine: Ansible drives
# minikube/Kubernetes through the local kubeconfig, so no SSH is involved.
# ansible_playbook_python = the uv-managed venv that has the kubernetes client.
[local]
localhost ansible_connection=local ansible_python_interpreter="{{ ansible_playbook_python }}"
````

## File: ansible/requirements.yml
````yaml
collections:
  - name: kubernetes.core
    version: ">=6.6.0,<7.0.0"
````

## File: ansible/scale-demo.yml
````yaml
---
# The "extension" demo: simulate many students and watch the HPA add pods.
#   bash scripts/run-playbook.sh scale-demo.yml
#   bash scripts/run-playbook.sh scale-demo.yml -e demo_users=500 -e demo_duration=8m
# Tip: run  bash scripts/watch-scaling.sh  in a second terminal while it runs.
- name: Horizontal scaling demo with simulated users
  hosts: local
  gather_facts: true
  environment:
    PATH: "{{ local_bin }}:{{ ansible_env.PATH }}"

  tasks:
    - name: Make sure the locustfile ConfigMap is current
      ansible.builtin.include_role:
        name: loadtest
        tasks_from: locustfile.yml

    - name: Baseline replica count
      kubernetes.core.k8s_info:
        kind: HorizontalPodAutoscaler
        namespace: "{{ app_namespace }}"
        name: quiz-app
      register: hpa_before

    - name: Note the newest quiz attempt before the load starts
      ansible.builtin.command: >-
        kubectl -n {{ app_namespace }} exec deploy/quiz-app -- python -c
        "import sqlite3; print(sqlite3.connect('/data/quiz.db').execute('select coalesce(max(id),0) from attempts').fetchone()[0])"
      register: demo_first_attempt
      changed_when: false

    - name: Remove a previous load-test Job
      kubernetes.core.k8s:
        kind: Job
        namespace: "{{ app_namespace }}"
        name: locust-headless
        state: absent
        delete_options: {propagationPolicy: Foreground}
        wait: true

    - name: Set the number of simulated users to {{ demo_users }}
      kubernetes.core.k8s:
        apply: true
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: locust-demo
            namespace: "{{ app_namespace }}"
            labels: {app.kubernetes.io/name: locust}
          data:
            LOCUST_HOST: "http://quiz-app.{{ app_namespace }}.svc.cluster.local"
            LOCUST_USERS: "{{ demo_users | string }}"
            LOCUST_SPAWN_RATE: "{{ demo_spawn_rate | string }}"
            LOCUST_RUN_TIME: "{{ demo_duration }}"

    - name: Start the simulated students
      kubernetes.core.k8s:
        src: "{{ k8s_dir }}/locust/headless-job.yaml"
        state: present

    - name: Wait for the HPA to scale out to at least {{ demo_expect_replicas }}
      kubernetes.core.k8s_info:
        kind: HorizontalPodAutoscaler
        namespace: "{{ app_namespace }}"
        name: quiz-app
      register: hpa
      until: (hpa.resources[0].status.currentReplicas | default(0)) >= demo_expect_replicas | int
      retries: 40
      delay: 15

    - name: Scaled out
      ansible.builtin.debug:
        msg:
          - "Replicas before: {{ hpa_before.resources[0].status.currentReplicas | default('?') }}"
          - "Replicas now:    {{ hpa.resources[0].status.currentReplicas }} (desired {{ hpa.resources[0].status.desiredReplicas }})"
          - "CPU utilisation: {{ hpa_cpu }} (target 50%)"
      vars:
        hpa_metrics: "{{ hpa.resources[0].status.currentMetrics | default([], true) }}"
        hpa_cpu: >-
          {{ (hpa_metrics[0].resource.current.averageUtilization | string) + '%'
             if hpa_metrics else 'n/a (HPA recomputing right after scaling)' }}

    - name: Wait for the load test to finish
      kubernetes.core.k8s_info:
        kind: Job
        namespace: "{{ app_namespace }}"
        name: locust-headless
        wait: true
        wait_condition: {type: Complete, status: "True"}
        wait_timeout: 1200

    - name: Fetch the Locust summary
      ansible.builtin.command: >-
        kubectl -n {{ app_namespace }} logs job/locust-headless
      register: locust_summary
      changed_when: false

    - name: Locust totals (requests, failures, latency, req/s)
      ansible.builtin.debug:
        msg: "{{ locust_summary.stdout_lines | select('search', 'Aggregated|Type +Name') | map('regex_replace', ' +', ' ') | list }}"

    # Proves the load was spread over the new pods, not only the original ones.
    - name: Count quiz submissions graded by each pod during this run
      ansible.builtin.command: >-
        kubectl -n {{ app_namespace }} exec deploy/quiz-app -- python -c
        "import sqlite3; c=sqlite3.connect('/data/quiz.db');
        [print(p, n) for p, n in c.execute('select served_by, count(*) from attempts where id > ? group by served_by order by 2 desc',
        ({{ demo_first_attempt.stdout | int }},))]"
      register: demo_per_pod
      changed_when: false

    - name: Submissions per pod
      ansible.builtin.debug:
        msg: "{{ demo_per_pod.stdout_lines }} ({{ demo_per_pod.stdout_lines | length }} pods served this run)"

    - name: Wait for the HPA to scale back in (takes a couple of minutes)
      kubernetes.core.k8s_info:
        kind: HorizontalPodAutoscaler
        namespace: "{{ app_namespace }}"
        name: quiz-app
      register: hpa_after
      until: hpa_after.resources[0].status.currentReplicas == hpa_after.resources[0].spec.minReplicas
      retries: 40
      delay: 15

    - name: Back to baseline
      ansible.builtin.debug:
        msg: "Replicas back to {{ hpa_after.resources[0].status.currentReplicas }}"
````

## File: ansible/site.yml
````yaml
---
# Full deployment of KubeQuiz on a local minikube cluster.
#   bash scripts/run-playbook.sh site.yml
#   bash scripts/run-playbook.sh site.yml --tags deploy     # only (re)deploy the app
#   bash scripts/run-playbook.sh site.yml -e enable_monitoring=false
- name: Deploy KubeQuiz to minikube
  hosts: local
  gather_facts: true
  environment:
    PATH: "{{ local_bin }}:{{ ansible_env.PATH }}"

  roles:
    - role: prereqs
      tags: [prereqs]
    - role: cluster
      tags: [cluster]
    - role: build
      tags: [build, deploy]
    - role: deploy
      tags: [deploy]
    - role: monitoring
      tags: [monitoring]
      when: enable_monitoring | bool
    - role: loadtest
      tags: [loadtest]
      when: enable_loadtest | bool

  post_tasks:
    - name: Show how to reach everything
      ansible.builtin.debug:
        msg:
          - "Deployment finished. Open the tunnels with:  bash scripts/port-forward.sh"
          - "App:     http://localhost:8080   (admin password: {{ admin_password }})"
          - "Locust:  http://localhost:8089{{ '' if enable_loadtest | bool else '  (disabled)' }}"
          - "Grafana: http://localhost:3000   (admin / {{ grafana_admin_password }}){{ '' if enable_monitoring | bool else '  (disabled)' }}"
          - "Watch scaling:  bash scripts/watch-scaling.sh"
      tags: [always]
````

## File: ansible/teardown.yml
````yaml
---
# Remove KubeQuiz from the cluster.
#   bash scripts/run-playbook.sh teardown.yml                          # app + monitoring
#   bash scripts/run-playbook.sh teardown.yml -e destroy_cluster=true  # also delete minikube
- name: Tear down KubeQuiz
  hosts: local
  gather_facts: true
  environment:
    PATH: "{{ local_bin }}:{{ ansible_env.PATH }}"
  vars:
    destroy_cluster: false

  tasks:
    - name: Uninstall kube-prometheus-stack
      kubernetes.core.helm:
        name: "{{ monitoring_release }}"
        release_namespace: "{{ monitoring_namespace }}"
        state: absent
        wait: true
      when: not destroy_cluster | bool

    - name: Delete namespaces (this also deletes the PVC and its data)
      kubernetes.core.k8s:
        kind: Namespace
        name: "{{ item }}"
        state: absent
        wait: true
        wait_timeout: 300
      loop:
        - "{{ app_namespace }}"
        - "{{ monitoring_namespace }}"
      when: not destroy_cluster | bool

    - name: Delete the whole minikube cluster
      ansible.builtin.command: minikube delete -p {{ minikube_profile }}
      when: destroy_cluster | bool
      changed_when: true
````

## File: app/kubequiz/routes/__init__.py
````python

````

## File: app/kubequiz/routes/admin.py
````python
"""Admin pages: log in with the admin password and manage quizzes and questions."""
import functools
import hmac
import secrets

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, session, url_for)

from .. import db

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


@bp.app_context_processor
def inject_csrf():
    return {"csrf_token": _csrf_token}


@bp.before_request
def check_csrf():
    if request.method == "POST":
        expected = session.get("csrf")
        sent = request.form.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, "invalid CSRF token")


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if hmac.compare_digest(password, current_app.config["ADMIN_PASSWORD"]):
            session["is_admin"] = True
            target = request.form.get("next") or ""
            # Only allow local redirects.
            if not target.startswith("/admin"):
                target = url_for("admin.dashboard")
            return redirect(target)
        flash("Wrong password.", "error")
    return render_template("admin/login.html", next=request.args.get("next", ""))


@bp.post("/logout")
def logout():
    session.pop("is_admin", None)
    return redirect(url_for("quiz.index"))


@bp.get("/")
@admin_required
def dashboard():
    conn = db.get_db()
    return render_template("admin/dashboard.html",
                           quizzes=db.list_quizzes(conn), stats=db.stats(conn))


def _quiz_form():
    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    try:
        limit = int(request.form.get("time_limit_seconds") or 0)
    except ValueError:
        limit = 0
    errors = []
    if not 1 <= len(title) <= 120:
        errors.append("Title must be 1-120 characters.")
    if not 30 <= limit <= 7200:
        errors.append("Time limit must be between 30 and 7200 seconds.")
    return title, description, limit, errors


@bp.post("/quizzes")
@admin_required
def create_quiz():
    title, description, limit, errors = _quiz_form()
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("admin.dashboard"))
    quiz_id = db.create_quiz(db.get_db(), title, description, limit)
    flash("Quiz created. Now add some questions.", "ok")
    return redirect(url_for("admin.edit_quiz", quiz_id=quiz_id))


@bp.get("/quizzes/<int:quiz_id>")
@admin_required
def edit_quiz(quiz_id):
    conn = db.get_db()
    quiz = db.get_quiz(conn, quiz_id) or abort(404)
    return render_template("admin/edit_quiz.html", quiz=quiz,
                           questions=db.get_questions(conn, quiz_id))


@bp.post("/quizzes/<int:quiz_id>")
@admin_required
def update_quiz(quiz_id):
    conn = db.get_db()
    db.get_quiz(conn, quiz_id) or abort(404)
    title, description, limit, errors = _quiz_form()
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        db.update_quiz(conn, quiz_id, title, description, limit)
        flash("Quiz saved.", "ok")
    return redirect(url_for("admin.edit_quiz", quiz_id=quiz_id))


@bp.post("/quizzes/<int:quiz_id>/delete")
@admin_required
def delete_quiz(quiz_id):
    db.delete_quiz(db.get_db(), quiz_id)
    flash("Quiz deleted.", "ok")
    return redirect(url_for("admin.dashboard"))


@bp.post("/quizzes/<int:quiz_id>/questions")
@admin_required
def add_question(quiz_id):
    conn = db.get_db()
    db.get_quiz(conn, quiz_id) or abort(404)
    text = (request.form.get("text") or "").strip()
    options = [o.strip() for o in request.form.getlist("option") if o.strip()]
    try:
        correct = int(request.form.get("correct", -1))
    except ValueError:
        correct = -1
    if not text:
        flash("Question text is required.", "error")
    elif not 2 <= len(options) <= 6:
        flash("Give between 2 and 6 options.", "error")
    elif not 0 <= correct < len(options):
        flash("Pick which option is correct.", "error")
    else:
        db.add_question(conn, quiz_id, text, options, correct)
        flash("Question added.", "ok")
    return redirect(url_for("admin.edit_quiz", quiz_id=quiz_id))


@bp.post("/questions/<int:question_id>/delete")
@admin_required
def delete_question(question_id):
    conn = db.get_db()
    row = conn.execute("SELECT quiz_id FROM questions WHERE id = ?",
                       (question_id,)).fetchone() or abort(404)
    db.delete_question(conn, question_id)
    flash("Question deleted.", "ok")
    return redirect(url_for("admin.edit_quiz", quiz_id=row["quiz_id"]))
````

## File: app/kubequiz/routes/api.py
````python
"""Small JSON API, handy for curl-based demos of load balancing."""
from flask import Blueprint, current_app, jsonify

from .. import db

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.get("/info")
def info():
    """Which pod answered? `for i in $(seq 10); do curl -s .../api/info; done`"""
    return jsonify(pod=current_app.config["POD_NAME"], version=current_app.config["APP_VERSION"])


@bp.get("/quizzes")
def quizzes():
    rows = db.list_quizzes(db.get_db())
    return jsonify([dict(r) for r in rows])


@bp.get("/stats")
def stats():
    data = db.stats(db.get_db())
    data["pod"] = current_app.config["POD_NAME"]
    return jsonify(data)
````

## File: app/kubequiz/routes/health.py
````python
"""Kubernetes probes.

/healthz  liveness:  the process is up and answering HTTP.
/readyz   readiness: the shared database is reachable, so it is safe to
          send traffic here. A pod that fails this is taken out of the
          Service's endpoints but is not restarted.
"""
import sqlite3

from flask import Blueprint, current_app, jsonify

from .. import db

bp = Blueprint("health", __name__)


@bp.get("/healthz")
def healthz():
    return jsonify(status="ok", pod=current_app.config["POD_NAME"])


@bp.get("/readyz")
def readyz():
    try:
        db.get_db().execute("SELECT 1 FROM quizzes LIMIT 1").fetchall()
    except sqlite3.Error as exc:
        current_app.logger.error("readiness check failed: %s", exc)
        return jsonify(status="unavailable", error=str(exc)), 503
    return jsonify(status="ready", pod=current_app.config["POD_NAME"])
````

## File: app/kubequiz/routes/quiz.py
````python
"""Exam-taker pages: choose a quiz, take it against a timer, see the result."""
import json
import re
import sqlite3
import time

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, session, url_for)

from .. import db, metrics
from ..scoring import parse_answers, score_answers

bp = Blueprint("quiz", __name__)

USERNAME_RE = re.compile(r"^[\w .-]{2,32}$")


@bp.get("/")
def index():
    quizzes = db.list_quizzes(db.get_db())
    return render_template("index.html", quizzes=quizzes, username=session.get("username"))


@bp.post("/login")
def login():
    name = (request.form.get("username") or "").strip()
    if not USERNAME_RE.match(name):
        flash("Name must be 2-32 characters: letters, digits, space, dot, dash or underscore.",
              "error")
        return redirect(url_for("quiz.index"))
    session["username"] = name
    return redirect(request.form.get("next") or url_for("quiz.index"))


@bp.post("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("quiz.index"))


@bp.get("/quiz/<int:quiz_id>")
def take(quiz_id):
    if "username" not in session:
        flash("Enter your name before starting a quiz.", "error")
        return redirect(url_for("quiz.index"))
    conn = db.get_db()
    quiz = db.get_quiz(conn, quiz_id) or abort(404)
    questions = db.get_questions(conn, quiz_id)
    if not questions:
        flash("This quiz has no questions yet.", "error")
        return redirect(url_for("quiz.index"))

    # The start time lives in the signed session cookie, so the submit can be
    # handled by a different replica than the one that served this page.
    started = session.setdefault("started", {})
    started[str(quiz_id)] = int(time.time())
    session.modified = True
    metrics.get().attempts_started.labels(quiz_id=str(quiz_id)).inc()

    public_questions = [{k: q[k] for k in ("id", "text", "options")} for q in questions]
    return render_template("quiz.html", quiz=quiz, questions=public_questions)


@bp.post("/quiz/<int:quiz_id>/submit")
def submit(quiz_id):
    username = session.get("username")
    if not username:
        return redirect(url_for("quiz.index"))
    conn = db.get_db()
    quiz = db.get_quiz(conn, quiz_id) or abort(404)
    questions = db.get_questions(conn, quiz_id)

    started_at = session.get("started", {}).pop(str(quiz_id), None)
    session.modified = True
    now = int(time.time())
    duration = now - started_at if started_at else quiz["time_limit_seconds"]
    limit = quiz["time_limit_seconds"] + current_app.config["TIME_GRACE_SECONDS"]

    answers = parse_answers(request.form, questions)
    if duration > limit:
        # Late submission: only the time limit counts, answers are discarded.
        answers = {qid: None for qid in answers}
        flash("Time was up before you submitted, so no answers were counted.", "error")
    score, total, _ = score_answers(questions, answers)

    try:
        attempt_id = db.record_attempt(
            conn, quiz_id, username, score, total, min(duration, limit), answers,
            current_app.config["POD_NAME"],
        )
    except sqlite3.OperationalError:
        metrics.get().db_errors.inc()
        current_app.logger.exception("could not save attempt")
        abort(503)

    m = metrics.get()
    m.submissions.labels(quiz_id=str(quiz_id)).inc()
    m.score_ratio.observe(score / total if total else 0)
    return redirect(url_for("quiz.result", attempt_id=attempt_id))


@bp.get("/result/<int:attempt_id>")
def result(attempt_id):
    conn = db.get_db()
    attempt = db.get_attempt(conn, attempt_id) or abort(404)
    questions = db.get_questions(conn, attempt["quiz_id"])
    saved = {int(k): v for k, v in json.loads(attempt["answers"]).items()}
    _, _, review = score_answers(questions, saved)
    return render_template("result.html", attempt=attempt, review=review)


@bp.get("/leaderboard/<int:quiz_id>")
def leaderboard(quiz_id):
    conn = db.get_db()
    quiz = db.get_quiz(conn, quiz_id) or abort(404)
    return render_template("leaderboard.html", quiz=quiz, rows=db.leaderboard(conn, quiz_id))
````

## File: app/kubequiz/static/style.css
````css
:root {
  --bg: #f6f7f9;
  --surface: #ffffff;
  --text: #1b1f24;
  --muted: #5d6673;
  --border: #dde1e6;
  --accent: #326ce5;          /* Kubernetes blue */
  --accent-text: #ffffff;
  --good: #1a7f37;
  --bad: #c62828;
  --good-bg: #e7f5ec;
  --bad-bg: #fdecec;
  --radius: 10px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1216;
    --surface: #171b21;
    --text: #e6e9ed;
    --muted: #9aa4b1;
    --border: #2a3039;
    --accent: #5b8cff;
    --good: #4cc26f;
    --bad: #ff6b6b;
    --good-bg: #13281b;
    --bad-bg: #2e1616;
  }
}

* { box-sizing: border-box; }
body {
  margin: 0;
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
a { color: var(--accent); }
code { font-family: ui-monospace, Consolas, monospace; font-size: .9em; }

.topbar {
  display: flex; justify-content: space-between; align-items: center;
  padding: 12px 20px; background: var(--surface); border-bottom: 1px solid var(--border);
}
.brand { font-weight: 700; font-size: 1.2rem; text-decoration: none; color: var(--text); }
.brand span { color: var(--accent); }
.topbar nav { display: flex; gap: 14px; align-items: center; }
.who { color: var(--muted); }

.container { width: 100%; max-width: 860px; margin: 0 auto; padding: 24px 16px; flex: 1; }
.footer { text-align: center; color: var(--muted); font-size: .85rem; padding: 16px; border-top: 1px solid var(--border); }
.footer .pod { color: var(--accent); }

h1 { font-size: 1.6rem; margin: 0 0 12px; }
h2 { font-size: 1.2rem; margin: 24px 0 10px; }
.muted { color: var(--muted); }
.hero { margin-bottom: 20px; }

.card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 18px; margin-bottom: 14px;
}
.card h2 { margin-top: 0; }
.narrow { max-width: 380px; margin: 40px auto; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.quiz-card { display: flex; flex-direction: column; margin: 0; }
.quiz-card p { margin: 4px 0; }
.meta { font-size: .9rem; color: var(--muted); }
.actions { display: flex; gap: 14px; align-items: center; margin-top: auto; padding-top: 12px; }

label { display: block; font-weight: 600; margin: 10px 0 4px; }
input:not([type=radio]) {
  width: 100%; padding: 9px 11px; font: inherit; color: var(--text);
  background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
}
input:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
.row { display: flex; gap: 10px; align-items: center; }
.option-row { margin: 6px 0; }
.name-form .row input { flex: 1; }

.btn {
  display: inline-block; padding: 9px 18px; border: 0; border-radius: 8px;
  background: var(--accent); color: var(--accent-text); font: inherit; font-weight: 600;
  text-decoration: none; cursor: pointer; margin-top: 10px;
}
.actions .btn { margin-top: 0; }
.btn:hover { filter: brightness(1.08); }
.btn.disabled { background: var(--border); color: var(--muted); cursor: default; }
.btn-lg { padding: 12px 26px; font-size: 1.05rem; }
.btn-danger { background: var(--bad); }
button.link { background: none; border: 0; color: var(--accent); font: inherit; cursor: pointer; padding: 0; }
.link.danger { color: var(--bad); }
form.inline { display: inline; margin: 0; }

.flash { padding: 10px 14px; border-radius: 8px; margin-bottom: 14px; }
.flash-error { background: var(--bad-bg); color: var(--bad); }
.flash-ok { background: var(--good-bg); color: var(--good); }

.quiz-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.timer {
  font: 700 1.4rem ui-monospace, Consolas, monospace; padding: 6px 14px;
  border: 2px solid var(--accent); border-radius: 8px; color: var(--accent);
  position: sticky; top: 8px; background: var(--surface);
}
.timer.warn { border-color: var(--bad); color: var(--bad); }
.question { border: 1px solid var(--border); }
.question legend { font-weight: 600; padding: 0 6px; }
.qnum {
  display: inline-block; min-width: 1.7em; text-align: center; border-radius: 6px;
  background: var(--accent); color: var(--accent-text); font-size: .85rem; margin-right: 4px;
}
.option {
  display: flex; gap: 10px; align-items: center; font-weight: 400;
  padding: 8px 10px; border-radius: 8px; cursor: pointer;
}
.option:hover { background: var(--bg); }

.result { text-align: center; }
.score { font-size: 3rem; font-weight: 800; }
.score.good { color: var(--good); }
.score.bad { color: var(--bad); }
.result .actions { justify-content: center; }
.review.right { border-left: 4px solid var(--good); }
.review.wrong { border-left: 4px solid var(--bad); }
.review ul { margin: 6px 0; padding-left: 20px; }
.is-correct { color: var(--good); font-weight: 600; }
.is-chosen { color: var(--bad); text-decoration: line-through; }
.tag { font-size: .75rem; border: 1px solid currentColor; border-radius: 4px; padding: 0 5px; margin-left: 6px; }

.table { width: 100%; border-collapse: collapse; }
.table th, .table td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
.table .right { text-align: right; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.stat { text-align: center; color: var(--muted); }
.stat span { display: block; font-size: 2rem; font-weight: 800; color: var(--text); }
.danger-zone { border-color: var(--bad); }

@media (max-width: 520px) {
  .table th:nth-child(5), .table td:nth-child(5) { display: none; }
  .score { font-size: 2.4rem; }
}
````

## File: app/kubequiz/static/timer.js
````javascript
// Countdown for the quiz page. The server enforces the limit too, so this is
// only for the student's convenience: it auto-submits the form at 0.
(function () {
  var el = document.getElementById("timer");
  var form = document.getElementById("quiz-form");
  if (!el || !form) return;

  var deadline = Date.now() + parseInt(el.dataset.seconds, 10) * 1000;
  var submitted = false;
  form.addEventListener("submit", function () { submitted = true; });

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  function tick() {
    var left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
    el.textContent = pad(Math.floor(left / 60)) + ":" + pad(left % 60);
    el.classList.toggle("warn", left <= 30);
    if (left === 0) {
      if (!submitted) { submitted = true; form.submit(); }
      return;
    }
    setTimeout(tick, 250);
  }
  tick();
})();
````

## File: app/kubequiz/templates/admin/dashboard.html
````html
{% extends "base.html" %}
{% block title %}Admin · KubeQuiz{% endblock %}
{% block content %}
<div class="quiz-head">
  <h1>Admin</h1>
  <form method="post" action="{{ url_for('admin.logout') }}" class="inline">
    <input type="hidden" name="csrf" value="{{ csrf_token() }}">
    <button class="link">Log out</button>
  </form>
</div>

<section class="stats">
  <div class="card stat"><span>{{ stats.quizzes }}</span>quizzes</div>
  <div class="card stat"><span>{{ stats.questions }}</span>questions</div>
  <div class="card stat"><span>{{ stats.attempts }}</span>attempts</div>
</section>

<div class="card">
  <table class="table">
    <thead><tr><th>Title</th><th>Questions</th><th>Time limit</th><th></th></tr></thead>
    <tbody>
      {% for q in quizzes %}
      <tr>
        <td>{{ q.title }}</td>
        <td>{{ q.question_count }}</td>
        <td>{{ q.time_limit_seconds }} s</td>
        <td class="right"><a class="link" href="{{ url_for('admin.edit_quiz', quiz_id=q.id) }}">Edit</a></td>
      </tr>
      {% else %}
      <tr><td colspan="4" class="muted">No quizzes yet.</td></tr>
      {% endfor %}
    </tbody>
  </table>
</div>

<form class="card" method="post" action="{{ url_for('admin.create_quiz') }}">
  <h2>New quiz</h2>
  <input type="hidden" name="csrf" value="{{ csrf_token() }}">
  <label for="title">Title</label>
  <input id="title" name="title" required maxlength="120">
  <label for="description">Description</label>
  <input id="description" name="description" maxlength="300">
  <label for="time_limit_seconds">Time limit (seconds)</label>
  <input id="time_limit_seconds" name="time_limit_seconds" type="number" min="30" max="7200" value="300" required>
  <button class="btn">Create quiz</button>
</form>
{% endblock %}
````

## File: app/kubequiz/templates/admin/edit_quiz.html
````html
{% extends "base.html" %}
{% block title %}Edit {{ quiz.title }} · KubeQuiz{% endblock %}
{% block content %}
<p><a class="link" href="{{ url_for('admin.dashboard') }}">← Admin</a></p>

<form class="card" method="post" action="{{ url_for('admin.update_quiz', quiz_id=quiz.id) }}">
  <h1>Edit quiz</h1>
  <input type="hidden" name="csrf" value="{{ csrf_token() }}">
  <label for="title">Title</label>
  <input id="title" name="title" value="{{ quiz.title }}" required maxlength="120">
  <label for="description">Description</label>
  <input id="description" name="description" value="{{ quiz.description }}" maxlength="300">
  <label for="time_limit_seconds">Time limit (seconds)</label>
  <input id="time_limit_seconds" name="time_limit_seconds" type="number" min="30" max="7200"
         value="{{ quiz.time_limit_seconds }}" required>
  <button class="btn">Save</button>
</form>

<h2>Questions ({{ questions | length }})</h2>
{% for q in questions %}
<div class="card review">
  <div class="quiz-head">
    <p><strong>{{ loop.index }}.</strong> {{ q.text }}</p>
    <form method="post" action="{{ url_for('admin.delete_question', question_id=q.id) }}" class="inline"
          onsubmit="return confirm('Delete this question?')">
      <input type="hidden" name="csrf" value="{{ csrf_token() }}">
      <button class="link danger">Delete</button>
    </form>
  </div>
  <ul>
    {% for opt in q.options %}
    <li class="{{ 'is-correct' if loop.index0 == q.correct_index }}">{{ opt }}</li>
    {% endfor %}
  </ul>
</div>
{% endfor %}

<form class="card" method="post" action="{{ url_for('admin.add_question', quiz_id=quiz.id) }}">
  <h2>Add question</h2>
  <input type="hidden" name="csrf" value="{{ csrf_token() }}">
  <label for="text">Question</label>
  <input id="text" name="text" required>
  <p class="muted">Fill in 2 to 6 options and select the correct one.</p>
  {% for i in range(4) %}
  <div class="row option-row">
    <input type="radio" name="correct" value="{{ i }}" {{ 'checked' if i == 0 }} aria-label="Option {{ i + 1 }} is correct">
    <input name="option" placeholder="Option {{ i + 1 }}" {{ 'required' if i < 2 }}>
  </div>
  {% endfor %}
  <button class="btn">Add question</button>
</form>

<form class="card danger-zone" method="post" action="{{ url_for('admin.delete_quiz', quiz_id=quiz.id) }}"
      onsubmit="return confirm('Delete this quiz and all its attempts?')">
  <input type="hidden" name="csrf" value="{{ csrf_token() }}">
  <button class="btn btn-danger">Delete quiz</button>
</form>
{% endblock %}
````

## File: app/kubequiz/templates/admin/login.html
````html
{% extends "base.html" %}
{% block title %}Admin login · KubeQuiz{% endblock %}
{% block content %}
<form class="card narrow" method="post" action="{{ url_for('admin.login') }}">
  <h1>Admin login</h1>
  <input type="hidden" name="csrf" value="{{ csrf_token() }}">
  <input type="hidden" name="next" value="{{ next }}">
  <label for="password">Password</label>
  <input id="password" type="password" name="password" required autofocus>
  <button class="btn">Log in</button>
</form>
{% endblock %}
````

## File: app/kubequiz/templates/base.html
````html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}KubeQuiz{% endblock %}</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="{{ url_for('quiz.index') }}">Kube<span>Quiz</span></a>
    <nav>
      {% if session.get('username') %}
        <span class="who">{{ session['username'] }}</span>
        <form method="post" action="{{ url_for('quiz.logout') }}" class="inline">
          <button class="link">Change name</button>
        </form>
      {% endif %}
      {% if session.get('is_admin') %}
        <a href="{{ url_for('admin.dashboard') }}">Admin</a>
      {% else %}
        <a href="{{ url_for('admin.login') }}">Admin</a>
      {% endif %}
    </nav>
  </header>

  <main class="container">
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% for category, message in messages %}
        <div class="flash flash-{{ category }}">{{ message }}</div>
      {% endfor %}
    {% endwith %}
    {% block content %}{% endblock %}
  </main>

  <footer class="footer">
    Served by pod <code class="pod">{{ pod_name }}</code> · v{{ app_version }}
  </footer>
  {% block scripts %}{% endblock %}
</body>
</html>
````

## File: app/kubequiz/templates/index.html
````html
{% extends "base.html" %}
{% block content %}
<section class="hero">
  <h1>Online exams that scale with the crowd</h1>
  <p class="muted">Pick a quiz, beat the clock, climb the leaderboard.</p>
</section>

{% if not username %}
<form class="card name-form" method="post" action="{{ url_for('quiz.login') }}">
  <label for="username">Your name</label>
  <div class="row">
    <input id="username" name="username" required minlength="2" maxlength="32"
           placeholder="e.g. Asha" autocomplete="nickname">
    <button class="btn">Continue</button>
  </div>
</form>
{% endif %}

<section class="grid">
  {% for q in quizzes %}
  <article class="card quiz-card">
    <h2>{{ q.title }}</h2>
    <p class="muted">{{ q.description }}</p>
    <p class="meta">{{ q.question_count }} questions · {{ (q.time_limit_seconds // 60) }} min {{ q.time_limit_seconds % 60 }} s</p>
    <div class="actions">
      {% if username and q.question_count %}
        <a class="btn" href="{{ url_for('quiz.take', quiz_id=q.id) }}">Start</a>
      {% else %}
        <span class="btn disabled">{{ 'Enter your name' if not username else 'No questions yet' }}</span>
      {% endif %}
      <a class="link" href="{{ url_for('quiz.leaderboard', quiz_id=q.id) }}">Leaderboard</a>
    </div>
  </article>
  {% else %}
  <p class="muted">No quizzes yet. An admin can add some.</p>
  {% endfor %}
</section>
{% endblock %}
````

## File: app/kubequiz/templates/leaderboard.html
````html
{% extends "base.html" %}
{% block title %}Leaderboard · {{ quiz.title }}{% endblock %}
{% block content %}
<h1>Leaderboard: {{ quiz.title }}</h1>
<div class="card">
  <table class="table">
    <thead><tr><th>#</th><th>Name</th><th>Score</th><th>Time</th><th>When (UTC)</th></tr></thead>
    <tbody>
      {% for r in rows %}
      <tr>
        <td>{{ loop.index }}</td>
        <td>{{ r.username }}</td>
        <td>{{ r.score }} / {{ r.total }}</td>
        <td>{{ r.duration_seconds }} s</td>
        <td class="muted">{{ r.submitted_at }}</td>
      </tr>
      {% else %}
      <tr><td colspan="5" class="muted">No attempts yet. Be the first!</td></tr>
      {% endfor %}
    </tbody>
  </table>
</div>
<p><a class="link" href="{{ url_for('quiz.index') }}">← All quizzes</a></p>
{% endblock %}
````

## File: app/kubequiz/templates/quiz.html
````html
{% extends "base.html" %}
{% block title %}{{ quiz.title }} · KubeQuiz{% endblock %}
{% block content %}
<div class="quiz-head">
  <h1>{{ quiz.title }}</h1>
  <div class="timer" id="timer" data-seconds="{{ quiz.time_limit_seconds }}" aria-live="polite">
    --:--
  </div>
</div>

<form id="quiz-form" method="post" action="{{ url_for('quiz.submit', quiz_id=quiz.id) }}">
  {% for q in questions %}
  <fieldset class="card question">
    <legend><span class="qnum">{{ loop.index }}</span> {{ q.text }}</legend>
    {% for opt in q.options %}
    <label class="option">
      <input type="radio" name="q{{ q.id }}" value="{{ loop.index0 }}">
      <span>{{ opt }}</span>
    </label>
    {% endfor %}
  </fieldset>
  {% endfor %}
  <button class="btn btn-lg" type="submit">Submit answers</button>
</form>
{% endblock %}
{% block scripts %}
<script src="{{ url_for('static', filename='timer.js') }}"></script>
{% endblock %}
````

## File: app/kubequiz/templates/result.html
````html
{% extends "base.html" %}
{% block title %}Result · KubeQuiz{% endblock %}
{% block content %}
{% set pct = (100 * attempt.score / attempt.total) | round | int if attempt.total else 0 %}
<section class="card result">
  <p class="muted">{{ attempt.quiz_title }}</p>
  <div class="score {{ 'good' if pct >= 60 else 'bad' }}">{{ attempt.score }} / {{ attempt.total }}</div>
  <p>{{ pct }}% · finished in {{ attempt.duration_seconds }} s · graded by pod <code>{{ attempt.served_by }}</code></p>
  <div class="actions">
    <a class="btn" href="{{ url_for('quiz.leaderboard', quiz_id=attempt.quiz_id) }}">Leaderboard</a>
    <a class="link" href="{{ url_for('quiz.index') }}">All quizzes</a>
  </div>
</section>

<h2>Review</h2>
{% for r in review %}
<div class="card review {{ 'right' if r.correct else 'wrong' }}">
  <p><strong>{{ loop.index }}.</strong> {{ r.text }}</p>
  <ul>
    {% for opt in r.options %}
    <li class="{% if loop.index0 == r.correct_index %}is-correct{% elif loop.index0 == r.chosen %}is-chosen{% endif %}">
      {{ opt }}
      {% if loop.index0 == r.correct_index %}<span class="tag">correct</span>{% endif %}
      {% if loop.index0 == r.chosen and not r.correct %}<span class="tag">your answer</span>{% endif %}
    </li>
    {% endfor %}
  </ul>
  {% if r.chosen is none %}<p class="muted">Not answered</p>{% endif %}
</div>
{% endfor %}
{% endblock %}
````

## File: app/kubequiz/__init__.py
````python
"""KubeQuiz: a small online quiz platform built to run as many replicas on Kubernetes."""
import logging
import os
import socket

from flask import Flask

from . import db, metrics

__version__ = "1.0.0"

DEV_SECRET_KEY = "dev-only-change-me"


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        # Every replica MUST share the same SECRET_KEY: the login session is a
        # signed cookie, so a request can land on any pod and still be valid.
        SECRET_KEY=os.environ.get("SECRET_KEY", DEV_SECRET_KEY),
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD", "admin"),
        DB_PATH=os.environ.get("DB_PATH", os.path.join(app.instance_path, "quiz.db")),
        DEFAULT_TIME_LIMIT=_env_int("QUIZ_TIME_LIMIT", 300),
        TIME_GRACE_SECONDS=_env_int("QUIZ_TIME_GRACE", 10),
        POD_NAME=os.environ.get("POD_NAME") or socket.gethostname(),
        APP_VERSION=os.environ.get("APP_VERSION", __version__),
        AUTO_SEED=os.environ.get("AUTO_SEED", "false").lower() == "true",
        METRICS_ENABLED=os.environ.get("METRICS_ENABLED", "true").lower() == "true",
    )
    if test_config:
        app.config.update(test_config)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    if app.config["SECRET_KEY"] == DEV_SECRET_KEY and not app.testing:
        app.logger.warning("SECRET_KEY not set: using the insecure development key")

    db.init_app(app)
    with app.app_context():
        conn = db.get_db()
        db.init_schema(conn)
        if app.config["AUTO_SEED"]:
            from .seed import seed_if_empty
            seed_if_empty(conn)

    from .routes import admin, api, health, quiz

    app.register_blueprint(health.bp)
    app.register_blueprint(quiz.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(api.bp)

    metrics.init_app(app)

    @app.context_processor
    def inject_pod_info():
        return {
            "pod_name": app.config["POD_NAME"],
            "app_version": app.config["APP_VERSION"],
        }

    return app
````

## File: app/kubequiz/db.py
````python
"""SQLite access layer.

All replicas share one database file on a PersistentVolume. WAL mode lets
readers and a writer work at the same time, and busy_timeout makes writers
wait for the lock instead of failing immediately.
"""
import json
import os
import sqlite3
from importlib import resources

from flask import current_app, g


def connect(path):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_schema(conn):
    schema = resources.files("kubequiz").joinpath("schema.sql").read_text()
    conn.executescript(schema)
    conn.commit()


def init_app(app):
    app.teardown_appcontext(close_db)


# ---- queries -------------------------------------------------------------

def list_quizzes(db):
    return db.execute(
        """SELECT q.id, q.title, q.description, q.time_limit_seconds,
                  COUNT(qs.id) AS question_count
           FROM quizzes q LEFT JOIN questions qs ON qs.quiz_id = q.id
           GROUP BY q.id ORDER BY q.id"""
    ).fetchall()


def get_quiz(db, quiz_id):
    return db.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()


def get_questions(db, quiz_id):
    rows = db.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY id", (quiz_id,)
    ).fetchall()
    return [
        {
            "id": r["id"],
            "text": r["text"],
            "options": json.loads(r["options"]),
            "correct_index": r["correct_index"],
        }
        for r in rows
    ]


def create_quiz(db, title, description, time_limit_seconds):
    cur = db.execute(
        "INSERT INTO quizzes (title, description, time_limit_seconds) VALUES (?, ?, ?)",
        (title, description, time_limit_seconds),
    )
    db.commit()
    return cur.lastrowid


def update_quiz(db, quiz_id, title, description, time_limit_seconds):
    db.execute(
        "UPDATE quizzes SET title = ?, description = ?, time_limit_seconds = ? WHERE id = ?",
        (title, description, time_limit_seconds, quiz_id),
    )
    db.commit()


def delete_quiz(db, quiz_id):
    db.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
    db.commit()


def add_question(db, quiz_id, text, options, correct_index):
    cur = db.execute(
        "INSERT INTO questions (quiz_id, text, options, correct_index) VALUES (?, ?, ?, ?)",
        (quiz_id, text, json.dumps(options), correct_index),
    )
    db.commit()
    return cur.lastrowid


def delete_question(db, question_id):
    db.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    db.commit()


def record_attempt(db, quiz_id, username, score, total, duration_seconds, answers, served_by):
    cur = db.execute(
        """INSERT INTO attempts
               (quiz_id, username, score, total, duration_seconds, answers, served_by)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (quiz_id, username, score, total, duration_seconds,
         json.dumps({str(k): v for k, v in answers.items()}), served_by),
    )
    db.commit()
    return cur.lastrowid


def get_attempt(db, attempt_id):
    return db.execute(
        """SELECT a.*, q.title AS quiz_title FROM attempts a
           JOIN quizzes q ON q.id = a.quiz_id WHERE a.id = ?""",
        (attempt_id,),
    ).fetchone()


def leaderboard(db, quiz_id, limit=10):
    return db.execute(
        """SELECT username, score, total, duration_seconds, submitted_at
           FROM attempts WHERE quiz_id = ?
           ORDER BY score DESC, duration_seconds ASC, id ASC LIMIT ?""",
        (quiz_id, limit),
    ).fetchall()


def stats(db):
    row = db.execute(
        """SELECT (SELECT COUNT(*) FROM quizzes) AS quizzes,
                  (SELECT COUNT(*) FROM questions) AS questions,
                  (SELECT COUNT(*) FROM attempts) AS attempts"""
    ).fetchone()
    return dict(row)
````

## File: app/kubequiz/metrics.py
````python
"""Prometheus metrics.

prometheus_flask_exporter adds request count/latency metrics for every route
and serves them on /metrics. On top of that we track quiz-specific counters.

Each app gets its own CollectorRegistry, so tests can build many apps without
"duplicated timeseries" errors.
"""
from flask import current_app
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram
from prometheus_flask_exporter import PrometheusMetrics


class QuizMetrics:
    def __init__(self, registry):
        self.attempts_started = Counter(
            "kubequiz_attempts_started_total",
            "Quizzes opened by a user",
            ["quiz_id"],
            registry=registry,
        )
        self.submissions = Counter(
            "kubequiz_submissions_total",
            "Quiz answer sheets submitted",
            ["quiz_id"],
            registry=registry,
        )
        self.score_ratio = Histogram(
            "kubequiz_score_ratio",
            "Score as a fraction of the maximum (0..1)",
            buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
            registry=registry,
        )
        self.db_errors = Counter(
            "kubequiz_db_errors_total",
            "Database operations that failed (e.g. lock timeouts)",
            registry=registry,
        )
        self.up = Gauge(
            "kubequiz_up",
            "1 while this replica is serving",
            registry=registry,
        )
        self.up.set(1)


class _NoopMetric:
    def labels(self, *_a, **_k):
        return self

    def inc(self, *_a, **_k):
        pass

    def observe(self, *_a, **_k):
        pass

    def set(self, *_a, **_k):
        pass


class _NoopQuizMetrics:
    attempts_started = submissions = score_ratio = db_errors = up = _NoopMetric()


def init_app(app):
    if not app.config.get("METRICS_ENABLED", True):
        app.extensions["kubequiz_metrics"] = _NoopQuizMetrics()
        return
    registry = CollectorRegistry(auto_describe=True)
    exporter = PrometheusMetrics(
        app,
        registry=registry,
        group_by="url_rule",            # /quiz/<int:quiz_id>, not one series per id
        excluded_paths=["/healthz", "/readyz", "/metrics", "/static"],
    )
    exporter.info(
        "kubequiz_app_info",
        "Application build info",
        version=app.config["APP_VERSION"],
        pod=app.config["POD_NAME"],
    )
    app.extensions["kubequiz_metrics"] = QuizMetrics(registry)


def get():
    return current_app.extensions["kubequiz_metrics"]
````

## File: app/kubequiz/schema.sql
````sql
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    time_limit_seconds INTEGER NOT NULL DEFAULT 300,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    options TEXT NOT NULL,          -- JSON array of strings
    correct_index INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    username TEXT NOT NULL,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    answers TEXT NOT NULL DEFAULT '{}',   -- JSON {question_id: chosen_index}
    served_by TEXT NOT NULL DEFAULT '',
    submitted_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_questions_quiz ON questions(quiz_id);
CREATE INDEX IF NOT EXISTS idx_attempts_quiz_score ON attempts(quiz_id, score DESC);
````

## File: app/kubequiz/scoring.py
````python
"""Pure scoring logic, kept separate from Flask so it is easy to unit test."""


def score_answers(questions, answers):
    """Return (score, total, per-question results).

    questions: list of dicts with "id", "options" and "correct_index"
    answers:   mapping of question id (int) -> chosen option index (int or None)
    """
    results = []
    score = 0
    for q in questions:
        chosen = answers.get(q["id"])
        correct = chosen is not None and chosen == q["correct_index"]
        if correct:
            score += 1
        results.append(
            {
                "id": q["id"],
                "text": q["text"],
                "options": q["options"],
                "chosen": chosen,
                "correct_index": q["correct_index"],
                "correct": correct,
            }
        )
    return score, len(questions), results


def parse_answers(form, questions):
    """Read q<id> fields from a submitted form; ignore invalid values."""
    answers = {}
    for q in questions:
        raw = form.get(f"q{q['id']}")
        try:
            idx = int(raw)
        except (TypeError, ValueError):
            idx = None
        if idx is not None and not 0 <= idx < len(q["options"]):
            idx = None
        answers[q["id"]] = idx
    return answers
````

## File: app/kubequiz/seed.py
````python
"""Create the schema and load sample quizzes if the database is empty.

Kubernetes runs this once as the db-init Job:  python -m kubequiz.seed
"""
import json
import logging
import os
import sys

from . import db

log = logging.getLogger("kubequiz.seed")

SAMPLE_QUIZZES = [
    {
        "title": "Kubernetes Basics",
        "description": "Pods, Deployments, Services and scaling.",
        "time_limit_seconds": 300,
        "questions": [
            ("What is the smallest deployable unit in Kubernetes?",
             ["Container", "Pod", "Node", "ReplicaSet"], 1),
            ("Which object keeps a desired number of identical Pods running?",
             ["Service", "ConfigMap", "Deployment", "Namespace"], 2),
            ("Which Service type exposes a port on every node's IP?",
             ["ClusterIP", "NodePort", "ExternalName", "Headless"], 1),
            ("What does the HorizontalPodAutoscaler change?",
             ["CPU limits of a Pod", "Number of nodes", "Number of Pod replicas",
              "Container image tag"], 2),
            ("Which component provides the CPU metrics the HPA reads?",
             ["kube-proxy", "metrics-server", "etcd", "CoreDNS"], 1),
            ("A failing readiness probe causes Kubernetes to...",
             ["Restart the container", "Delete the Deployment",
              "Stop sending Service traffic to the Pod", "Evict the node"], 2),
            ("Where is the cluster state stored?",
             ["etcd", "kubelet", "The container registry", "A ConfigMap"], 0),
        ],
    },
    {
        "title": "Docker Fundamentals",
        "description": "Images, containers and Dockerfiles.",
        "time_limit_seconds": 240,
        "questions": [
            ("Which Dockerfile instruction sets the default command?",
             ["RUN", "CMD", "FROM", "COPY"], 1),
            ("Each RUN instruction in a Dockerfile creates a new...",
             ["Container", "Volume", "Image layer", "Network"], 2),
            ("Why put `COPY requirements.txt` before `COPY . .`?",
             ["Smaller image", "Better layer caching", "Required by pip",
              "It runs faster at runtime"], 1),
            ("Which command lists running containers?",
             ["docker images", "docker ps", "docker logs", "docker inspect"], 1),
            ("What does a multi-stage build mainly reduce?",
             ["Build time only", "Final image size", "Number of containers",
              "Network usage at runtime"], 1),
        ],
    },
    {
        "title": "DevOps & Ansible",
        "description": "Automation, idempotency and CI/CD.",
        "time_limit_seconds": 240,
        "questions": [
            ("Ansible connects to managed Linux hosts using...",
             ["An agent daemon", "SSH", "SNMP", "RDP"], 1),
            ("An idempotent playbook run a second time should...",
             ["Fail", "Change nothing if the state already matches",
              "Reinstall everything", "Delete the inventory"], 1),
            ("Which file lists the hosts Ansible manages?",
             ["playbook.yml", "ansible.cfg", "Inventory", "requirements.yml"], 2),
            ("Reusable, structured bundles of Ansible tasks are called...",
             ["Roles", "Modules", "Facts", "Handlers"], 0),
            ("CI stands for...",
             ["Container Integration", "Continuous Integration",
              "Cluster Inspection", "Code Isolation"], 1),
            ("Which Ansible feature runs a task only when notified of a change?",
             ["Tags", "Handlers", "Loops", "Vault"], 1),
        ],
    },
]


def seed_if_empty(conn):
    count = conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0]
    if count:
        log.info("database already has %d quizzes, skipping seed", count)
        return False
    # BEGIN IMMEDIATE takes the write lock up front, so two seeders started at
    # the same moment cannot both insert the sample data.
    conn.execute("BEGIN IMMEDIATE")
    try:
        if conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0]:
            conn.rollback()
            return False
        for quiz in SAMPLE_QUIZZES:
            cur = conn.execute(
                "INSERT INTO quizzes (title, description, time_limit_seconds) VALUES (?, ?, ?)",
                (quiz["title"], quiz["description"], quiz["time_limit_seconds"]),
            )
            for text, options, correct in quiz["questions"]:
                conn.execute(
                    "INSERT INTO questions (quiz_id, text, options, correct_index) "
                    "VALUES (?, ?, ?, ?)",
                    (cur.lastrowid, text, json.dumps(options), correct),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    log.info("seeded %d sample quizzes", len(SAMPLE_QUIZZES))
    return True


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    path = os.environ.get("DB_PATH", "instance/quiz.db")
    log.info("initialising database at %s", path)
    conn = db.connect(path)
    conn.isolation_level = None  # manage transactions explicitly (BEGIN IMMEDIATE)
    db.init_schema(conn)
    seed_if_empty(conn)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
````

## File: app/tests/conftest.py
````python
import re

import pytest

from kubequiz import create_app


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "ADMIN_PASSWORD": "s3cret",
        "DB_PATH": str(tmp_path / "quiz.db"),
        "AUTO_SEED": True,
        "POD_NAME": "test-pod",
    })
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_from(html):
    m = re.search(r'name="csrf" value="([^"]+)"', html)
    assert m, "no csrf token in page"
    return m.group(1)


@pytest.fixture
def admin_client(client):
    page = client.get("/admin/login").get_data(as_text=True)
    resp = client.post("/admin/login", data={"password": "s3cret", "csrf": csrf_from(page)})
    assert resp.status_code == 302
    return client


@pytest.fixture
def student(client):
    client.post("/login", data={"username": "Asha"})
    return client
````

## File: app/tests/test_admin.py
````python
from conftest import csrf_from


def test_admin_requires_login(client):
    resp = client.get("/admin/")
    assert resp.status_code == 302
    assert "/admin/login" in resp.headers["Location"]


def test_wrong_password(client):
    page = client.get("/admin/login").get_data(as_text=True)
    resp = client.post("/admin/login", data={"password": "nope", "csrf": csrf_from(page)})
    assert resp.status_code == 200
    assert "Wrong password" in resp.get_data(as_text=True)


def test_post_without_csrf_rejected(client):
    resp = client.post("/admin/login", data={"password": "s3cret"})
    assert resp.status_code == 400


def test_create_quiz_add_question_and_take_it(admin_client):
    page = admin_client.get("/admin/").get_data(as_text=True)
    token = csrf_from(page)
    resp = admin_client.post("/admin/quizzes", data={
        "csrf": token, "title": "Helm", "description": "charts", "time_limit_seconds": "120",
    })
    assert resp.status_code == 302
    edit_url = resp.headers["Location"]
    quiz_id = int(edit_url.rstrip("/").split("/")[-1])

    resp = admin_client.post(f"/admin/quizzes/{quiz_id}/questions", data={
        "csrf": token, "text": "Helm packages are called?",
        "option": ["charts", "pods", "", ""], "correct": "0",
    })
    assert resp.status_code == 302
    html = admin_client.get(edit_url).get_data(as_text=True)
    assert "Helm packages are called?" in html

    # The new quiz is playable.
    admin_client.post("/login", data={"username": "Teacher"})
    assert admin_client.get(f"/quiz/{quiz_id}").status_code == 200


def test_invalid_question_rejected(admin_client):
    token = csrf_from(admin_client.get("/admin/").get_data(as_text=True))
    admin_client.post("/admin/quizzes/1/questions", data={
        "csrf": token, "text": "only one option", "option": ["a"], "correct": "0",
    })
    html = admin_client.get("/admin/quizzes/1").get_data(as_text=True)
    assert "only one option" not in html


def test_delete_quiz(admin_client):
    token = csrf_from(admin_client.get("/admin/").get_data(as_text=True))
    admin_client.post("/admin/quizzes/3/delete", data={"csrf": token})
    assert admin_client.get("/admin/quizzes/3").status_code == 404
````

## File: app/tests/test_health_api.py
````python
def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json["pod"] == "test-pod"


def test_readyz(client):
    assert client.get("/readyz").status_code == 200


def test_readyz_fails_when_db_unusable(app, client, tmp_path):
    app.config["DB_PATH"] = str(tmp_path / "missing-dir" / "sub" / "x.db")
    # Fresh DB without schema -> "no such table" -> not ready.
    assert client.get("/readyz").status_code == 503


def test_api_info_and_stats(client):
    assert client.get("/api/info").json["pod"] == "test-pod"
    stats = client.get("/api/stats").json
    assert stats["quizzes"] == 3
    assert stats["questions"] > 0


def test_metrics_endpoint(client):
    client.get("/")
    body = client.get("/metrics").get_data(as_text=True)
    assert "flask_http_request_total" in body
    assert "kubequiz_app_info" in body
````

## File: app/tests/test_quiz_flow.py
````python
import time

from kubequiz import db


def _questions(app, quiz_id=1):
    with app.app_context():
        return db.get_questions(db.get_db(), quiz_id)


def test_home_lists_seeded_quizzes(client):
    html = client.get("/").get_data(as_text=True)
    assert "Kubernetes Basics" in html
    assert "Docker Fundamentals" in html
    assert "test-pod" in html  # pod name in footer


def test_bad_username_rejected(client):
    client.post("/login", data={"username": "x"})
    with client.session_transaction() as s:
        assert "username" not in s


def test_quiz_requires_name(client):
    resp = client.get("/quiz/1")
    assert resp.status_code == 302


def test_quiz_page_hides_answers(app, student):
    html = student.get("/quiz/1").get_data(as_text=True)
    assert "correct_index" not in html
    assert 'name="q' in html


def test_full_attempt_perfect_score(app, student):
    student.get("/quiz/1")
    qs = _questions(app)
    form = {f"q{q['id']}": str(q["correct_index"]) for q in qs}
    resp = student.post("/quiz/1/submit", data=form)
    assert resp.status_code == 302
    html = student.get(resp.headers["Location"]).get_data(as_text=True)
    assert f"{len(qs)} / {len(qs)}" in html

    board = student.get("/leaderboard/1").get_data(as_text=True)
    assert "Asha" in board


def test_late_submission_scores_zero(app, student):
    student.get("/quiz/1")
    with student.session_transaction() as s:
        s["started"] = {"1": int(time.time()) - 10_000}
    qs = _questions(app)
    form = {f"q{q['id']}": str(q["correct_index"]) for q in qs}
    resp = student.post("/quiz/1/submit", data=form)
    html = student.get(resp.headers["Location"]).get_data(as_text=True)
    assert f"0 / {len(qs)}" in html


def test_submit_works_without_session_cookie_from_same_pod(app, student):
    """Stateless: a second app instance (another 'pod') with the same SECRET_KEY
    accepts the session cookie issued by the first."""
    from kubequiz import create_app
    student.get("/quiz/1")
    other = create_app({**{k: app.config[k] for k in ("SECRET_KEY", "DB_PATH")},
                        "TESTING": True, "POD_NAME": "other-pod"})
    other_client = other.test_client()
    cookie = student.get_cookie("session")
    other_client.set_cookie("session", cookie.value)
    resp = other_client.post("/quiz/1/submit", data={})
    assert resp.status_code == 302
    html = other_client.get(resp.headers["Location"]).get_data(as_text=True)
    assert "other-pod" in html


def test_unknown_quiz_404(student):
    assert student.get("/quiz/999").status_code == 404
````

## File: app/tests/test_scoring.py
````python
from kubequiz.scoring import parse_answers, score_answers

QUESTIONS = [
    {"id": 1, "text": "a", "options": ["x", "y"], "correct_index": 0},
    {"id": 2, "text": "b", "options": ["x", "y", "z"], "correct_index": 2},
    {"id": 3, "text": "c", "options": ["x", "y"], "correct_index": 1},
]


def test_all_correct():
    score, total, _ = score_answers(QUESTIONS, {1: 0, 2: 2, 3: 1})
    assert (score, total) == (3, 3)


def test_unanswered_and_wrong():
    score, total, results = score_answers(QUESTIONS, {1: 1, 2: None})
    assert (score, total) == (0, 3)
    assert [r["correct"] for r in results] == [False, False, False]
    assert results[2]["chosen"] is None


def test_parse_answers_rejects_out_of_range_and_garbage():
    form = {"q1": "0", "q2": "7", "q3": "abc"}
    assert parse_answers(form, QUESTIONS) == {1: 0, 2: None, 3: None}
````

## File: app/.dockerignore
````
.venv
__pycache__
*.pyc
.pytest_cache
tests
instance
*.db*
.flake8
pytest.ini
requirements-dev.txt
Dockerfile
.dockerignore
````

## File: app/.flake8
````
[flake8]
max-line-length = 100
exclude = .venv,__pycache__
````

## File: app/Dockerfile
````dockerfile
# syntax=docker/dockerfile:1

# ---- build stage: install dependencies into a virtualenv -----------------
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install -r requirements.txt

# ---- runtime stage: only the venv and the app code -----------------------
FROM python:3.12-slim
ARG APP_VERSION=1.0.0
LABEL org.opencontainers.image.title="kubequiz" \
      org.opencontainers.image.description="Scalable online quiz platform" \
      org.opencontainers.image.version="${APP_VERSION}"

ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    DB_PATH=/data/quiz.db \
    PORT=8080

# Fixed non-root UID/GID so Kubernetes securityContext/fsGroup can match it.
RUN groupadd --gid 10001 app \
 && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /data && chown app:app /data

COPY --from=build /venv /venv
WORKDIR /srv
COPY gunicorn.conf.py .
COPY kubequiz ./kubequiz

USER 10001
VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2); sys.exit(0)"

CMD ["gunicorn", "-c", "gunicorn.conf.py", "kubequiz:create_app()"]
````

## File: app/gunicorn.conf.py
````python
"""Gunicorn settings (see DECISIONS.md D-009).

One worker process with several threads: Prometheus metrics stay simple (no
multiprocess mode) and the pod's CPU use maps cleanly onto the HPA target.
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8080')}"
workers = int(os.environ.get("GUNICORN_WORKERS", "1"))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
timeout = 30
graceful_timeout = 20       # finish in-flight requests when Kubernetes sends SIGTERM
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info")
````

## File: app/pytest.ini
````ini
[pytest]
pythonpath = .
testpaths = tests
addopts = -q
````

## File: app/requirements-dev.txt
````
-r requirements.txt
pytest==8.3.3
flake8==7.1.1
````

## File: app/requirements.txt
````
Flask==3.0.3
gunicorn==22.0.0
prometheus-flask-exporter==0.23.1
````

## File: docs/results/run1-keepalive-pinned.csv
````
elapsed_s,current_replicas,desired_replicas,cpu_utilization_pct,ready_pods
1,3,3,0,3
21,3,3,1,3
42,3,3,1,3
62,3,3,1,3
83,3,6,91,6
103,6,6,91,6
124,6,6,91,6
145,6,6,91,6
165,6,6,107,6
186,6,6,107,6
206,6,6,54,6
227,6,6,54,6
247,6,6,54,6
269,6,6,54,6
290,6,6,54,6
310,6,6,54,6
330,6,6,53,6
351,6,6,53,6
371,6,6,2,6
392,6,6,2,6
413,6,3,2,3
433,3,3,1,3
453,3,3,1,3
474,3,3,1,3
494,3,3,1,3
515,3,3,1,3
````

## File: docs/results/run2-reconnect-balanced.csv
````
elapsed_s,current_replicas,desired_replicas,cpu_utilization_pct,ready_pods
0,3,3,1,3
21,3,3,1,3
41,3,3,1,3
62,3,3,27,3
82,3,3,27,3
104,3,7,129,3
125,7,7,129,7
146,7,7,129,7
166,7,7,70,7
187,7,7,70,7
207,7,7,70,7
227,7,7,50,7
248,7,7,50,7
268,7,7,50,7
289,7,7,50,7
309,7,7,50,7
330,7,7,50,7
350,7,7,36,7
370,7,7,36,7
391,7,6,36,6
411,6,6,0,6
431,6,6,0,6
452,6,3,0,3
472,3,3,1,3
492,3,3,1,3
513,3,3,1,3
533,3,3,0,3
554,3,3,0,3
574,3,3,0,3
594,3,3,1,3
````

## File: docs/PRD.md
````markdown
# KubeQuiz: Product Requirements Document

| | |
|---|---|
| Project | DevOps Project 7: Kubernetes-Based Online Quiz System |
| Version | 1.0 |
| Date | 2026-11-09 |
| Status | In development |

## 1. Problem statement
In an online exam, many students tend to log in at the same moment, for example when the exam opens. A platform sized for average load slows down or fails at that point, while one sized for the peak wastes resources the rest of the time. We need a quiz platform that:
- runs as several identical copies, so that one failure does not take it down
- adds copies automatically when load rises and removes them when it falls
- can be deployed again from nothing with a single command

## 2. Goals
| # | Goal | Requirement it covers |
|---|------|------------------------|
| G1 | Package the quiz application as a Docker container image | Docker |
| G2 | Run the app on Kubernetes with several replicas behind one Service | Kubernetes |
| G3 | Automate the whole deployment (cluster, image, app, monitoring) with Ansible | Ansible |
| G4 | Scale replicas automatically (HPA) under load from simulated users | Extension |
| G5 | Make the scaling visible: live dashboards and the pod that served each request | Demo / evaluation |

## 3. Non-goals
- Production-grade multi-node storage. SQLite on a shared volume is acceptable on single-node minikube; see DECISIONS.md.
- Real user accounts, passwords for students, email or SSO. Students enter only a display name.
- Question types other than single-choice MCQ.
- Proctoring and anti-cheating beyond a server-side time limit.
- Cloud deployment (EKS/GKE). Local minikube only.

## 4. Users
| Persona | Needs |
|---------|-------|
| Student (exam taker) | Enter a name, pick a quiz, answer within the time limit, see the score and the correct answers, see the leaderboard |
| Admin (teacher) | Log in with a password; create, edit and delete quizzes; add and delete questions; see totals |
| Operator (DevOps engineer, i.e. us) | Deploy with one command, watch health and scaling, run load tests, tear everything down |

## 5. Functional requirements

### 5.1 Quiz application
| ID | Requirement |
|----|-------------|
| F1 | The home page lists every quiz with its question count and time limit |
| F2 | A student enters a display name (2-32 characters) before starting a quiz |
| F3 | The quiz page shows all questions with a countdown timer and submits automatically at zero |
| F4 | The server enforces the time limit (plus a short grace period), so a late submission scores 0 |
| F5 | The result page shows the score, the time taken and a review of each question (chosen vs correct) |
| F6 | Each quiz has a leaderboard of the top 10, ranked by score and then by fastest time |
| F7 | Every page footer shows the pod that served it, to demonstrate load balancing |
| F8 | Admin login is protected by a password from a Kubernetes Secret; admin forms are CSRF-protected |
| F9 | The admin can create, edit and delete quizzes and add or delete questions (2-6 options, one correct) |
| F10 | JSON API: `/api/info` (serving pod), `/api/quizzes`, `/api/stats` |
| F11 | Sample quizzes are seeded on first deployment (Kubernetes, Docker, DevOps/Ansible) |

### 5.2 Platform and DevOps
| ID | Requirement |
|----|-------------|
| D1 | Docker image: slim Python base, runs as a non-root user, has a HEALTHCHECK, served by gunicorn |
| D2 | docker-compose for local development (app + Locust) |
| D3 | Kubernetes resources: Namespace, ConfigMap, Secret, PVC, a db-init Job, a Deployment (3 replicas), a Service and an HPA |
| D4 | Liveness probe `/healthz` and readiness probe `/readyz` (checks that the DB is reachable) |
| D5 | Each pod declares resource requests and limits, which the HPA needs for its CPU math |
| D6 | HPA: minimum 2, maximum 10 replicas, 50% CPU target, fast scale-down for the demo |
| D7 | Ansible playbook `site.yml` installs the prerequisites, starts minikube, builds the image, deploys the app, monitoring and Locust; it is idempotent |
| D8 | Ansible playbooks `teardown.yml` (clean up) and `scale-demo.yml` (runs the load ramp) |
| D9 | Locust simulates students (open a quiz, answer, submit, view the leaderboard) and runs inside the cluster |
| D10 | Prometheus scrapes `/metrics`; a Grafana dashboard shows replicas, CPU per pod, request rate, p95 latency and errors |
| D11 | GitHub Actions CI: lint, unit tests, image build, Kubernetes manifest validation, push to GHCR on main |

## 6. Non-functional requirements
| ID | Requirement |
|----|-------------|
| N1 | Stateless pods: any replica can serve any request, because sessions are signed cookies shared via SECRET_KEY |
| N2 | No downtime when a pod is killed (at least 2 replicas at all times, readiness gating) |
| N3 | Under about 200 simulated users, the HPA scales up within about 2 minutes and the error rate stays under 1% |
| N4 | A full deployment from a clean WSL install finishes with one bootstrap script plus one playbook |
| N5 | Secrets are never baked into the image; they are injected through a Kubernetes Secret |

## 7. Architecture (summary)
```
Browser ─► Service (NodePort) ─► quiz-app pods (2..10, HPA) ─► PVC (SQLite, WAL)
Locust master/workers ─► Service          Prometheus ─► /metrics ─► Grafana
Ansible (WSL, local connection) ─► minikube: builds the image and applies everything
```
The full design is in the README.

## 8. Success criteria (demo checklist)
1. `ansible-playbook site.yml` runs green twice; the second run changes nothing in the deploy role.
2. `kubectl get pods` shows 3 healthy replicas, and refreshing the page shows different pod names.
3. Deleting a pod causes no user-visible outage, and Kubernetes recreates it.
4. A Locust ramp to 200 users scales replicas from 3 to at least 5 (about 7 expected), and this shows in `kubectl get hpa -w` and in Grafana.
5. When the load stops, replicas return to 3.
6. CI is green on GitHub.

## 9. Milestones
| # | Milestone |
|---|-----------|
| M1 | Flask app, tests passing locally |
| M2 | Docker image and docker-compose |
| M3 | Kubernetes manifests running on minikube |
| M4 | Ansible automation from start to finish |
| M5 | HPA and Locust, scaling demonstrated |
| M6 | Prometheus/Grafana dashboard |
| M7 | GitHub Actions CI |
| M8 | README, demo guide and report material |

## 10. Risks
| Risk | Mitigation |
|------|------------|
| SQLite write contention under load | WAL mode, busy_timeout, short transactions, a metric counting DB errors |
| Laptop RAM too small for the monitoring stack | Slimmed Helm values; `enable_monitoring: false` toggle |
| HPA shows `<unknown>` targets | Enable metrics-server and set CPU requests on the pods |
| Windows/WSL networking quirks | Port-forward script binding to 0.0.0.0, reachable from Windows via localhost |
````

## File: k8s/locust/demo-settings.yaml
````yaml
# Load profile for the headless Job (Locust reads LOCUST_* env vars).
apiVersion: v1
kind: ConfigMap
metadata:
  name: locust-demo
  namespace: kubequiz
  labels: {app.kubernetes.io/name: locust}
data:
  LOCUST_HOST: http://quiz-app.kubequiz.svc.cluster.local
  LOCUST_USERS: "200"
  LOCUST_SPAWN_RATE: "10"
  LOCUST_RUN_TIME: 5m
````

## File: k8s/locust/headless-job.yaml
````yaml
# One-shot, unattended load test: ramps simulated students up, holds, then
# exits. The numbers come from the "locust-demo" ConfigMap as LOCUST_*
# environment variables, so this file never changes (ansible/scale-demo.yml
# just rewrites the ConfigMap).
# Manual:  kubectl apply -f k8s/locust/demo-settings.yaml -f k8s/locust/headless-job.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: locust-headless
  namespace: kubequiz
  labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: headless}
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: headless}
    spec:
      restartPolicy: Never
      containers:
        - name: locust
          image: locustio/locust:2.31.8
          args: ["-f", "/mnt/locust/locustfile.py", "--headless", "--only-summary"]
          envFrom:
            - configMapRef:
                name: locust-demo
          resources:
            requests: {cpu: 200m, memory: 128Mi}
            limits: {cpu: "1500m", memory: 512Mi}
          volumeMounts:
            - {name: locustfile, mountPath: /mnt/locust}
      volumes:
        - name: locustfile
          configMap: {name: locustfile}
````

## File: k8s/locust/locust.yaml
````yaml
# Distributed Locust: one master (web UI on :8089) + workers that generate
# the simulated students. The locustfile comes from the "locustfile"
# ConfigMap, which is built from loadtest/locustfile.py:
#   kubectl -n kubequiz create configmap locustfile --from-file=loadtest/locustfile.py
# (Ansible does this automatically in the loadtest role.)
apiVersion: apps/v1
kind: Deployment
metadata:
  name: locust-master
  namespace: kubequiz
  labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: master}
spec:
  replicas: 1
  selector:
    matchLabels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: master}
  template:
    metadata:
      labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: master}
    spec:
      containers:
        - name: locust
          image: locustio/locust:2.31.8
          args:
            - -f
            - /mnt/locust/locustfile.py
            - --master
            - --host
            - http://quiz-app.kubequiz.svc.cluster.local
          ports:
            - {name: web, containerPort: 8089}
            - {name: comm, containerPort: 5557}
          resources:
            requests: {cpu: 50m, memory: 96Mi}
            limits: {cpu: 500m, memory: 256Mi}
          volumeMounts:
            - {name: locustfile, mountPath: /mnt/locust}
      volumes:
        - name: locustfile
          configMap: {name: locustfile}
---
apiVersion: v1
kind: Service
metadata:
  name: locust-master
  namespace: kubequiz
  labels: {app.kubernetes.io/name: locust}
spec:
  selector: {app.kubernetes.io/name: locust, app.kubernetes.io/component: master}
  ports:
    - {name: web, port: 8089, targetPort: web}
    - {name: comm, port: 5557, targetPort: comm}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: locust-worker
  namespace: kubequiz
  labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: worker}
spec:
  replicas: 2
  selector:
    matchLabels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: worker}
  template:
    metadata:
      labels: {app.kubernetes.io/name: locust, app.kubernetes.io/component: worker}
    spec:
      containers:
        - name: locust
          image: locustio/locust:2.31.8
          args:
            - -f
            - /mnt/locust/locustfile.py
            - --worker
            - --master-host
            - locust-master
          resources:
            requests: {cpu: 100m, memory: 96Mi}
            limits: {cpu: "1", memory: 256Mi}
          volumeMounts:
            - {name: locustfile, mountPath: /mnt/locust}
      volumes:
        - name: locustfile
          configMap: {name: locustfile}
````

## File: k8s/monitoring/servicemonitor.yaml
````yaml
# Tells Prometheus (kube-prometheus-stack) to scrape /metrics on every
# quiz-app pod behind the Service. Requires the monitoring stack's CRDs.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: quiz-app
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: kubequiz
      app.kubernetes.io/component: web
  namespaceSelector:
    matchNames: ["kubequiz"]
  endpoints:
    - port: http
      path: /metrics
      interval: 15s
````

## File: k8s/configmap.yaml
````yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: quiz-config
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
data:
  DB_PATH: /data/quiz.db
  QUIZ_TIME_LIMIT: "300"
  QUIZ_TIME_GRACE: "10"
  GUNICORN_THREADS: "4"
  LOG_LEVEL: info
  METRICS_ENABLED: "true"
````

## File: k8s/db-init-job.yaml
````yaml
# Creates the schema and loads the sample quizzes exactly once, before the
# app pods start (so replicas never race to seed). Safe to re-run.
apiVersion: batch/v1
kind: Job
metadata:
  name: quiz-db-init
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
    app.kubernetes.io/component: db-init
spec:
  backoffLimit: 3
  template:
    metadata:
      labels:
        app.kubernetes.io/name: kubequiz
        app.kubernetes.io/component: db-init
    spec:
      restartPolicy: OnFailure
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: seed
          image: kubequiz:1.0.0
          imagePullPolicy: IfNotPresent
          command: ["python", "-m", "kubequiz.seed"]
          envFrom:
            - configMapRef:
                name: quiz-config
          resources:
            requests: {cpu: 50m, memory: 64Mi}
            limits: {cpu: 500m, memory: 128Mi}
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: data
              mountPath: /data
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: quiz-data
````

## File: k8s/deployment.yaml
````yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quiz-app
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
    app.kubernetes.io/component: web
spec:
  # No "replicas" here on purpose: the HorizontalPodAutoscaler (hpa.yaml)
  # owns the replica count (min 3, max 10). A fixed value here would be
  # reset on every re-apply and fight the autoscaler. See D-011.
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app.kubernetes.io/name: kubequiz
      app.kubernetes.io/component: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0       # never drop below the current capacity during an update
      maxSurge: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: kubequiz
        app.kubernetes.io/component: web
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: kubequiz:1.0.0
          imagePullPolicy: IfNotPresent   # image is built inside minikube, see D-012
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: quiz-config
            - secretRef:
                name: quiz-secret
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          resources:
            # The HPA computes CPU utilisation relative to this request.
            # Measured ~3.6m CPU per request, so 200m @ 50% target is ~1 pod
            # per ~30 simulated students (D-032).
            requests:
              cpu: 200m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet: {path: /healthz, port: http}
            periodSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet: {path: /healthz, port: http}
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet: {path: /readyz, port: http}
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              # Give the Service a moment to remove this pod from its
              # endpoints before gunicorn starts shutting down.
              exec:
                command: ["sleep", "5"]
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: data
              mountPath: /data
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: quiz-data
        - name: tmp
          emptyDir: {}
````

## File: k8s/hpa.yaml
````yaml
# Scale quiz-app between 3 and 10 replicas to keep average CPU near 50% of
# the pods' request (200m). metrics-server provides the CPU numbers.
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: quiz-app
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: quiz-app
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Percent
          value: 100
          periodSeconds: 15
        - type: Pods
          value: 4
          periodSeconds: 15
    scaleDown:
      # Default is 300s; shortened so the demo shows scale-down within minutes.
      stabilizationWindowSeconds: 60
      policies:
        - type: Percent
          value: 50
          periodSeconds: 30
````

## File: k8s/namespace.yaml
````yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kubequiz
  labels:
    app.kubernetes.io/part-of: kubequiz
````

## File: k8s/pvc.yaml
````yaml
# One volume shared by every replica (SQLite file). minikube is a single
# node, so a ReadWriteOnce hostPath volume can be mounted by all pods.
# See DECISIONS.md D-002.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: quiz-data
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: standard
  resources:
    requests:
      storage: 1Gi
````

## File: k8s/secret.example.yaml
````yaml
# Example only. Ansible creates the real Secret from ansible/group_vars/all.yml,
# so real values never live in this directory.
# Manual use:  kubectl apply -f k8s/secret.example.yaml
apiVersion: v1
kind: Secret
metadata:
  name: quiz-secret
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
type: Opaque
stringData:
  # Must be identical for every replica (signed session cookies), see D-005.
  SECRET_KEY: change-me-to-a-long-random-string
  ADMIN_PASSWORD: admin123
````

## File: k8s/service.yaml
````yaml
apiVersion: v1
kind: Service
metadata:
  name: quiz-app
  namespace: kubequiz
  labels:
    app.kubernetes.io/name: kubequiz
    app.kubernetes.io/component: web
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: kubequiz
    app.kubernetes.io/component: web
  ports:
    - name: http
      port: 80
      targetPort: http
      nodePort: 30080
````

## File: loadtest/locustfile.py
````python
"""Simulated exam takers for KubeQuiz.

Each virtual user picks a name, then keeps taking random quizzes: open the
quiz, "think", submit random answers, look at the result and sometimes the
leaderboard. This is the load that drives the HorizontalPodAutoscaler.

Local:      locust -f loadtest/locustfile.py --host http://localhost:8080
Headless:   locust -f loadtest/locustfile.py --host ... --headless -u 200 -r 20 -t 5m
"""
import random
import re
import uuid

from locust import HttpUser, between, task

QUESTION_RE = re.compile(r'name="q(\d+)" value="(\d+)"')


class QuizTaker(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.client.post(
            "/login",
            data={"username": f"bot-{uuid.uuid4().hex[:8]}"},
            name="/login",
        )
        self.quiz_ids = self._load_quiz_ids()

    def _load_quiz_ids(self):
        with self.client.get("/api/quizzes", name="/api/quizzes", catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"status {r.status_code}")
                return []
            return [q["id"] for q in r.json() if q["question_count"] > 0]

    @task(1)
    def browse_home(self):
        self.client.get("/", name="/")

    @task(4)
    def take_quiz(self):
        if not self.quiz_ids:
            self.quiz_ids = self._load_quiz_ids()
            if not self.quiz_ids:
                return
        quiz_id = random.choice(self.quiz_ids)

        # A Kubernetes Service balances per TCP *connection*. With keep-alive,
        # every simulated student stays pinned to the pod it first reached, so
        # pods added by the HPA would get no traffic (measured in the first
        # live demo: 6 replicas, only 3 served requests). Drop the pooled
        # connection at the start of each attempt, like a browser that went
        # idle; the session cookie (login) is kept.
        self.client.close()

        page = self.client.get(f"/quiz/{quiz_id}", name="/quiz/[id]")
        if page.status_code != 200:
            return

        # Collect the radio options per question and answer randomly.
        options = {}
        for qid, idx in QUESTION_RE.findall(page.text):
            options.setdefault(qid, []).append(idx)
        answers = {f"q{qid}": random.choice(idxs) for qid, idxs in options.items()}

        # Following the redirect also loads /result/<id>.
        self.client.post(f"/quiz/{quiz_id}/submit", data=answers, name="/quiz/[id]/submit")

        if random.random() < 0.3:
            self.client.get(f"/leaderboard/{quiz_id}", name="/leaderboard/[id]")

    @task(1)
    def which_pod(self):
        self.client.get("/api/info", name="/api/info")
````

## File: monitoring/dashboard-kubequiz.json
````json
{
  "uid": "kubequiz",
  "title": "KubeQuiz: scaling overview",
  "tags": ["kubequiz"],
  "timezone": "browser",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "5s",
  "time": {"from": "now-30m", "to": "now"},
  "panels": [
    {
      "id": 1, "type": "stat", "title": "Ready replicas",
      "gridPos": {"x": 0, "y": 0, "w": 4, "h": 5},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "expr": "sum(kube_deployment_status_replicas_available{namespace=\"kubequiz\", deployment=\"quiz-app\"})"}],
      "options": {"colorMode": "background", "graphMode": "area", "reduceOptions": {"calcs": ["lastNotNull"]}},
      "fieldConfig": {"defaults": {"color": {"mode": "fixed", "fixedColor": "blue"}}}
    },
    {
      "id": 2, "type": "stat", "title": "Requests / s",
      "gridPos": {"x": 4, "y": 0, "w": 4, "h": 5},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "expr": "sum(rate(flask_http_request_total{namespace=\"kubequiz\"}[1m]))"}],
      "options": {"graphMode": "area", "reduceOptions": {"calcs": ["lastNotNull"]}},
      "fieldConfig": {"defaults": {"unit": "reqps", "decimals": 1}}
    },
    {
      "id": 3, "type": "stat", "title": "Avg CPU vs request (HPA target 50%)",
      "gridPos": {"x": 8, "y": 0, "w": 5, "h": 5},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "expr": "kube_horizontalpodautoscaler_status_target_metric{namespace=\"kubequiz\", horizontalpodautoscaler=\"quiz-app\", metric_target_type=\"utilization\"}"}],
      "options": {"graphMode": "area", "reduceOptions": {"calcs": ["lastNotNull"]}},
      "fieldConfig": {"defaults": {"unit": "percent", "thresholds": {"mode": "absolute", "steps": [
        {"color": "green", "value": null}, {"color": "orange", "value": 50}, {"color": "red", "value": 90}]}}}
    },
    {
      "id": 4, "type": "stat", "title": "Quiz submissions / min",
      "gridPos": {"x": 13, "y": 0, "w": 5, "h": 5},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "expr": "sum(rate(kubequiz_submissions_total{namespace=\"kubequiz\"}[1m])) * 60"}],
      "options": {"graphMode": "area", "reduceOptions": {"calcs": ["lastNotNull"]}},
      "fieldConfig": {"defaults": {"decimals": 0}}
    },
    {
      "id": 5, "type": "stat", "title": "5xx errors / s",
      "gridPos": {"x": 18, "y": 0, "w": 6, "h": 5},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "expr": "sum(rate(flask_http_request_total{namespace=\"kubequiz\", status=~\"5..\"}[1m])) or vector(0)"}],
      "options": {"colorMode": "background", "reduceOptions": {"calcs": ["lastNotNull"]}},
      "fieldConfig": {"defaults": {"unit": "reqps", "decimals": 2, "thresholds": {"mode": "absolute", "steps": [
        {"color": "green", "value": null}, {"color": "red", "value": 0.1}]}}}
    },
    {
      "id": 6, "type": "timeseries", "title": "Replicas: current vs desired (HPA)",
      "gridPos": {"x": 0, "y": 5, "w": 12, "h": 9},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [
        {"refId": "A", "legendFormat": "current", "expr": "kube_horizontalpodautoscaler_status_current_replicas{namespace=\"kubequiz\", horizontalpodautoscaler=\"quiz-app\"}"},
        {"refId": "B", "legendFormat": "desired", "expr": "kube_horizontalpodautoscaler_status_desired_replicas{namespace=\"kubequiz\", horizontalpodautoscaler=\"quiz-app\"}"},
        {"refId": "C", "legendFormat": "max", "expr": "kube_horizontalpodautoscaler_spec_max_replicas{namespace=\"kubequiz\", horizontalpodautoscaler=\"quiz-app\"}"}
      ],
      "fieldConfig": {"defaults": {"min": 0, "decimals": 0, "custom": {"lineWidth": 2, "lineInterpolation": "stepAfter"}},
        "overrides": [{"matcher": {"id": "byName", "options": "max"}, "properties": [
          {"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [6, 6]}}, {"id": "color", "value": {"mode": "fixed", "fixedColor": "gray"}}]}]}
    },
    {
      "id": 7, "type": "timeseries", "title": "CPU per pod (% of 200m request)",
      "gridPos": {"x": 12, "y": 5, "w": 12, "h": 9},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "legendFormat": "{{pod}}", "expr": "100 * sum by (pod) (rate(container_cpu_usage_seconds_total{namespace=\"kubequiz\", container=\"app\"}[1m])) / on (pod) sum by (pod) (kube_pod_container_resource_requests{namespace=\"kubequiz\", container=\"app\", resource=\"cpu\"})"}],
      "fieldConfig": {"defaults": {"unit": "percent", "min": 0, "custom": {"lineWidth": 1}}}
    },
    {
      "id": 8, "type": "timeseries", "title": "Requests / s per pod",
      "gridPos": {"x": 0, "y": 14, "w": 12, "h": 9},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [{"refId": "A", "legendFormat": "{{pod}}", "expr": "sum by (pod) (rate(flask_http_request_total{namespace=\"kubequiz\"}[1m]))"}],
      "fieldConfig": {"defaults": {"unit": "reqps", "min": 0, "custom": {"stacking": {"mode": "normal"}, "fillOpacity": 30}}}
    },
    {
      "id": 9, "type": "timeseries", "title": "Latency (p50 / p95)",
      "gridPos": {"x": 12, "y": 14, "w": 12, "h": 9},
      "datasource": {"type": "prometheus", "uid": "prometheus"},
      "targets": [
        {"refId": "A", "legendFormat": "p50", "expr": "histogram_quantile(0.50, sum by (le) (rate(flask_http_request_duration_seconds_bucket{namespace=\"kubequiz\"}[1m])))"},
        {"refId": "B", "legendFormat": "p95", "expr": "histogram_quantile(0.95, sum by (le) (rate(flask_http_request_duration_seconds_bucket{namespace=\"kubequiz\"}[1m])))"}
      ],
      "fieldConfig": {"defaults": {"unit": "s", "min": 0}}
    }
  ]
}
````

## File: monitoring/values.yaml
````yaml
# Slimmed-down kube-prometheus-stack for a laptop minikube (D-026).
# Only what the KubeQuiz dashboard needs: Prometheus, Grafana,
# kube-state-metrics (HPA/Deployment replica counts) and kubelet/cAdvisor
# (container CPU).

alertmanager:
  enabled: false

nodeExporter:
  enabled: false          # host mounts do not work well under minikube's docker driver
prometheus-node-exporter:
  enabled: false

# Control-plane components are not reachable in minikube; skip them so the
# Prometheus targets page stays green.
kubeEtcd: {enabled: false}
kubeControllerManager: {enabled: false}
kubeScheduler: {enabled: false}
kubeProxy: {enabled: false}

defaultRules:
  create: false

prometheus:
  prometheusSpec:
    scrapeInterval: 15s
    evaluationInterval: 15s
    retention: 1d
    # Pick up ServiceMonitors in every namespace, not just ones with the
    # Helm release label (our app's lives in "kubequiz").
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false
    resources:
      requests: {cpu: 100m, memory: 300Mi}
      limits: {memory: 800Mi}

grafana:
  defaultDashboardsEnabled: false   # only load our dashboard
  sidecar:
    dashboards:
      enabled: true
      label: grafana_dashboard
      searchNamespace: ALL
  # Grafana 13 was OOMKilled at a 256Mi limit during start-up (live run,
  # 2026-11-09), so give it real headroom.
  resources:
    requests: {cpu: 50m, memory: 256Mi}
    limits: {memory: 512Mi}
  grafana.ini:
    dashboards:
      default_home_dashboard_path: /tmp/dashboards/kubequiz.json

kube-state-metrics:
  resources:
    requests: {cpu: 20m, memory: 64Mi}
    limits: {memory: 128Mi}

prometheusOperator:
  resources:
    requests: {cpu: 50m, memory: 96Mi}
    limits: {memory: 256Mi}
````

## File: scripts/e2e-smoke.sh
````bash
#!/usr/bin/env bash
# End-to-end smoke test of the plain manifests in k8s/ on a *fresh, throwaway*
# cluster (kind in CI). Expects the image kubequiz:1.0.0 to be loaded already.
#
# Checks: db-init Job completes, HPA brings the app to 3 ready replicas,
# health/API work, the Service spreads requests over several pods, and a
# short Locust run (the real locustfile) finishes with zero failures.
#
#   bash scripts/e2e-smoke.sh
set -euo pipefail

NS=kubequiz
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
K8S="$ROOT/k8s"

step() { printf '\n==> %s\n' "$*"; }
fail() { echo "FAIL: $*" >&2; dump; exit 1; }
dump() {
  echo "---- diagnostics ----"
  kubectl -n "$NS" get all,pvc,hpa 2>/dev/null || true
  kubectl -n "$NS" describe pods 2>/dev/null | tail -60 || true
  kubectl -n "$NS" logs -l app.kubernetes.io/component=web --tail=30 2>/dev/null || true
}

step "Apply namespace, config, secret, volume"
kubectl apply -f "$K8S/namespace.yaml"
kubectl apply -f "$K8S/configmap.yaml" -f "$K8S/secret.example.yaml" -f "$K8S/pvc.yaml"

step "Seed the database (db-init Job)"
kubectl apply -f "$K8S/db-init-job.yaml"
kubectl -n "$NS" wait --for=condition=complete job/quiz-db-init --timeout=240s \
  || fail "db-init job did not complete"
kubectl -n "$NS" logs job/quiz-db-init

step "Deploy app, service, HPA"
kubectl apply -f "$K8S/deployment.yaml" -f "$K8S/service.yaml" -f "$K8S/hpa.yaml"
kubectl -n "$NS" rollout status deploy/quiz-app --timeout=240s || fail "rollout failed"

step "Wait for HPA minReplicas (3 ready pods)"
for _ in $(seq 1 60); do
  ready="$(kubectl -n "$NS" get deploy quiz-app -o jsonpath='{.status.readyReplicas}')"
  [ "${ready:-0}" -ge 3 ] && break
  sleep 3
done
[ "${ready:-0}" -ge 3 ] || fail "only ${ready:-0} ready replicas"
kubectl -n "$NS" get pods -o wide

step "In-cluster requests through the Service"
# shellcheck disable=SC2016  # the script runs inside the curl pod, not here
kubectl -n "$NS" run smoke-curl --image=curlimages/curl:8.11.1 --restart=Never --quiet \
  --command -- sh -c '
    set -e
    curl -fsS http://quiz-app/readyz; echo
    curl -fsS http://quiz-app/api/stats; echo
    curl -fsS http://quiz-app/ | grep -q "Kubernetes Basics"
    curl -fsS http://quiz-app/metrics | grep -q flask_http_request_total
    for i in $(seq 1 40); do curl -fsS http://quiz-app/api/info; echo; done
  ' >/dev/null
kubectl -n "$NS" wait --for=jsonpath='{.status.phase}'=Succeeded pod/smoke-curl --timeout=120s \
  || { kubectl -n "$NS" logs smoke-curl || true; fail "smoke requests failed"; }
out="$(kubectl -n "$NS" logs smoke-curl)"
echo "$out" | head -2
pods="$(echo "$out" | grep -o '"pod":"[^"]*"' | sort -u | wc -l)"
echo "distinct pods that answered /api/info: $pods"
[ "$pods" -ge 2 ] || fail "requests were not load-balanced across pods"
kubectl -n "$NS" delete pod smoke-curl --wait=false

step "Short Locust run with the real locustfile (must have 0 failures)"
kubectl -n "$NS" create configmap locustfile --from-file="$ROOT/loadtest/locustfile.py" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n "$NS" create configmap locust-demo \
  --from-literal=LOCUST_HOST=http://quiz-app.$NS.svc.cluster.local \
  --from-literal=LOCUST_USERS=20 --from-literal=LOCUST_SPAWN_RATE=10 \
  --from-literal=LOCUST_RUN_TIME=30s \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f "$K8S/locust/headless-job.yaml"
# Locust exits non-zero if any request failed, which fails the Job.
if ! kubectl -n "$NS" wait --for=condition=complete job/locust-headless --timeout=240s; then
  kubectl -n "$NS" logs job/locust-headless --tail=40 || true
  fail "locust job failed (request failures?)"
fi
kubectl -n "$NS" logs job/locust-headless --tail=14

step "Attempts were stored in the shared database"
kubectl -n "$NS" exec deploy/quiz-app -- python -c \
  "import sqlite3; print('attempts:', sqlite3.connect('/data/quiz.db').execute('select count(*) from attempts').fetchone()[0])"

printf '\nE2E SMOKE TEST PASSED\n'
````

## File: scripts/port-forward.sh
````bash
#!/usr/bin/env bash
# Open tunnels from WSL to the cluster services. WSL2 forwards localhost to
# Windows, so these URLs also work in your Windows browser. Ctrl+C closes all.
#
#   bash scripts/port-forward.sh
set -uo pipefail
export PATH="$HOME/.local/bin:$PATH"

pids=()
forward() {  # namespace service local:remote label
  if kubectl -n "$1" get svc "$2" >/dev/null 2>&1; then
    kubectl -n "$1" port-forward --address 0.0.0.0 "svc/$2" "$3" >/dev/null 2>&1 &
    pids+=($!)
    echo "  $4  ->  http://localhost:${3%%:*}"
  fi
}

echo "Port-forwards (Ctrl+C to stop):"
forward kubequiz   quiz-app           8080:80   "App     "
forward kubequiz   locust-master      8089:8089 "Locust  "
forward monitoring monitoring-grafana 3000:80   "Grafana "
forward monitoring monitoring-kube-prometheus-prometheus 9090:9090 "Prometheus"

trap 'kill "${pids[@]}" 2>/dev/null; exit 0' INT TERM
wait
````

## File: scripts/record-scaling.sh
````bash
#!/usr/bin/env bash
# Record an HPA timeline (CSV) while a load test runs, e.g. for the report.
#   bash scripts/record-scaling.sh [seconds=600] [interval=20] > scaling.csv
set -uo pipefail
export PATH="$HOME/.local/bin:$PATH"
duration="${1:-600}"
interval="${2:-20}"
start=$(date +%s)
echo "elapsed_s,current_replicas,desired_replicas,cpu_utilization_pct,ready_pods"
while [ $(( $(date +%s) - start )) -le "$duration" ]; do
  hpa=$(kubectl -n kubequiz get hpa quiz-app -o jsonpath='{.status.currentReplicas},{.status.desiredReplicas},{.status.currentMetrics[0].resource.current.averageUtilization}' 2>/dev/null)
  ready=$(kubectl -n kubequiz get deploy quiz-app -o jsonpath='{.status.readyReplicas}' 2>/dev/null)
  echo "$(( $(date +%s) - start )),${hpa},${ready}"
  sleep "$interval"
done
````

## File: scripts/run-playbook.sh
````bash
#!/usr/bin/env bash
# Run an Ansible playbook from ansible/ with the repo's config.
#
# The repo lives on a Windows drive (/mnt/d/...), which WSL mounts as
# world-writable, and Ansible refuses to read ansible.cfg from such a
# directory. Pointing ANSIBLE_CONFIG at it explicitly works around that.
#
#   bash scripts/run-playbook.sh site.yml [extra ansible-playbook args]
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
export ANSIBLE_CONFIG="$REPO_DIR/ansible/ansible.cfg"

playbook="${1:-site.yml}"
shift || true

cd "$REPO_DIR/ansible"
exec ansible-playbook "$playbook" "$@"
````

## File: scripts/watch-scaling.sh
````bash
#!/usr/bin/env bash
# Live view of the autoscaler while a load test runs.
#   bash scripts/watch-scaling.sh
export PATH="$HOME/.local/bin:$PATH"
exec watch -n 2 '
  kubectl -n kubequiz get hpa quiz-app
  echo
  kubectl -n kubequiz top pods -l app.kubernetes.io/component=web 2>/dev/null
  echo
  kubectl -n kubequiz get pods -l app.kubernetes.io/component=web -o wide
'
````

## File: scripts/wsl-bootstrap.sh
````bash
#!/usr/bin/env bash
# One-time setup of the Ansible control node inside WSL (Ubuntu).
# Needs no sudo: everything goes into ~/.local (see DECISIONS.md D-020).
#
#   bash scripts/wsl-bootstrap.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_BIN="$HOME/.local/bin"
ANSIBLE_CORE_VERSION="${ANSIBLE_CORE_VERSION:-2.18.20}"
KUBERNETES_PY_VERSION="${KUBERNETES_PY_VERSION:-37.0.2}"
PYTHON_VERSION="${PYTHON_VERSION:-3.12}"

mkdir -p "$LOCAL_BIN"
export PATH="$LOCAL_BIN:$PATH"

echo "==> Checking Docker (Docker Desktop WSL integration must be on)"
if ! docker info >/dev/null 2>&1; then
  echo "ERROR: 'docker info' failed. Start Docker Desktop and enable"
  echo "       Settings > Resources > WSL Integration > Ubuntu."
  exit 1
fi

echo "==> Installing uv (Python tool installer) into $LOCAL_BIN"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
fi
uv --version

echo "==> Installing ansible-core $ANSIBLE_CORE_VERSION (+ kubernetes client) with Python $PYTHON_VERSION"
uv tool install --force --python "$PYTHON_VERSION" \
  "ansible-core==$ANSIBLE_CORE_VERSION" \
  --with "kubernetes==$KUBERNETES_PY_VERSION" --with "PyYAML" --with "jsonpatch"
ansible --version | head -1

echo "==> Installing Ansible collections"
ANSIBLE_CONFIG="$REPO_DIR/ansible/ansible.cfg" \
  ansible-galaxy collection install -r "$REPO_DIR/ansible/requirements.yml"

echo
echo "Tip: to use kubectl/minikube/helm directly in your shell, add this to ~/.bashrc:"
# shellcheck disable=SC2016  # printed literally on purpose
echo '  export PATH="$HOME/.local/bin:$PATH"'
echo
echo "Bootstrap done. Next:  bash scripts/run-playbook.sh site.yml"
````

## File: .gitattributes
````
# Normalise line endings in the repo; scripts that run in Linux (WSL,
# containers, CI) must keep LF or bash/python shebangs break.
* text=auto eol=lf
*.bat text eol=crlf
*.ps1 text eol=crlf
*.png binary
*.jpg binary
````

## File: .gitignore
````
__pycache__/
*.py[cod]
.venv/
venv/
.pytest_cache/
.coverage
htmlcov/
*.db
*.db-wal
*.db-shm
instance/
data/
.env
*.retry
.vscode/
.idea/
````

## File: CONTEXT.md
````markdown
# CONTEXT: single source of truth for progress

> **Rule:** read this file before starting any work, and append a log entry after finishing each piece of work.
> Related docs: [docs/PRD.md](docs/PRD.md) (what we are building) · [DECISIONS.md](DECISIONS.md) (decisions Claude made on the user's behalf)

## Current status
- **Phase:** All code written: M7 CI and M8 README done. The live-cluster verification of M3 to M6 is **still blocked on the user** running the WSL bootstrap. The CI e2e job will also verify the manifests once the repo is pushed to GitHub.
- **Last updated:** 2026-11-09 11:57 +05:30. **All milestones M0 to M8 are done and verified live.** The phase/next-up lines below are historical; see the 11:57 log entry. The only thing left is report screenshots, which the user takes in a browser.
- **Next up:** (1) The user runs `bash scripts/wsl-bootstrap.sh` in WSL. (2) Run `site.yml` twice (deploy, then the idempotency check). (3) Run `scale-demo.yml` and tune the HPA/CPU if scaling is weak. (4) The user creates a GitHub repo and pushes, and CI goes green. (5) Screenshots for the report.

## Milestones
| # | Milestone | Status |
|---|-----------|--------|
| M0 | Plan, repo init, PRD / CONTEXT / DECISIONS | Done |
| M1 | Flask app + tests passing locally | Done |
| M2 | Dockerfile + docker-compose | Done |
| M3 | Kubernetes manifests on minikube | Written + schema-valid; not yet applied |
| M4 | Ansible automation (site / teardown / scale-demo) | Written + syntax/lint clean; not yet run |
| M5 | HPA + Locust in-cluster, scaling demonstrated | Manifests/playbook written; not yet run |
| M6 | Prometheus + Grafana dashboard | Written; not yet run |
| M7 | GitHub Actions CI | Written + actionlint clean; not yet run on GitHub |
| M8 | README, demo guide, report material | README done; screenshots pending a live run |

## Environment facts
- Windows 11 host. Docker Desktop is installed (with bundled kubectl). It was **stopped** at the 2026-11-09 check.
- WSL2: the `Ubuntu` distro exists (it was stopped). Ansible, minikube and Helm will be installed there.
- Python 3.12 and Node are on Windows; git identity is `pavannaik2004 <pavannaik2004@gmail.com>`.
- Commits must have **no Claude co-author or attribution**.

## Log
Newest entries go at the bottom. Format: `### YYYY-MM-DD HH:MM | <milestone> | <summary>`, then bullet points saying what changed.

### 2026-11-09 09:20 | M0 | Planning
- Read the project brief: Docker, K8s replicas, Ansible, HPA with simulated users.
- Checked the tooling: docker and kubectl present; minikube, Helm and Ansible missing; WSL Ubuntu available.
- The user chose Flask+SQLite, minikube, Locust, Prometheus+Grafana, CI and an admin page.
- Plan approved (saved at `C:\Users\pavan\.claude\plans\i-have-to-do-async-parasol.md`).

### 2026-11-09 09:30 | M0 / M1 | Repo init and app core
- `git init -b main` and added `.gitignore`.
- `app/requirements.txt`, `app/requirements-dev.txt`.
- `app/kubequiz/schema.sql`: tables quizzes, questions and attempts (attempts store answers as JSON).
- `app/kubequiz/db.py`: SQLite access with WAL and busy_timeout, plus every query helper.
- `app/kubequiz/scoring.py`: pure scoring and form parsing.
- `app/kubequiz/__init__.py`: `create_app()` factory, configured from env vars; shows the pod name in each page.
- `app/kubequiz/metrics.py`: Prometheus exporter plus quiz counters, using a registry per app.
- `app/kubequiz/routes/`: `health` (/healthz, /readyz), `quiz` (student flow), `admin` (CRUD + CSRF), `api` (/api/info, /api/quizzes, /api/stats).

### 2026-11-09 09:40 | M0 | Project docs
- Added `docs/PRD.md`, `CONTEXT.md` (this file) and `DECISIONS.md` (D-001 to D-015), at the user's request.

### 2026-11-09 09:45 | M1 | Flask app finished and tested
- `app/kubequiz/seed.py`: 3 sample quizzes (Kubernetes 7 questions, Docker 5, DevOps/Ansible 6). `BEGIN IMMEDIATE` stops two seeders racing. Runs as `python -m kubequiz.seed`.
- Templates: base, index, quiz (timer), result (review), leaderboard, admin/login, admin/dashboard, admin/edit_quiz. Static: `style.css` (light and dark), `timer.js` (submits automatically at 0).
- Tests: `app/tests/`, 22 tests covering scoring, the quiz flow, late submission, statelessness across two app instances, admin CRUD + CSRF, health, API and metrics. Run with: `cd app; .\.venv\Scripts\python -m pytest`.
- **Bug fixed:** the CSRF check passed when the session had no token, because an empty value matched the empty default. Requests are now rejected when no session token exists.
- Verified: `pytest` 22 passed; `flake8` clean; seed run twice (second run skipped; DB in WAL mode; 3 quizzes / 18 questions).
- Dev venv at `app/.venv` (gitignored).

### 2026-11-09 09:46 | M2 | Docker image, compose and Locust
- `.gitattributes` (LF line endings, D-017).
- `app/gunicorn.conf.py`: gthread, 1 worker × 4 threads, 20 s graceful timeout for SIGTERM.
- `app/Dockerfile`: multi-stage python:3.12-slim, UID 10001, `/data` volume, urllib HEALTHCHECK (D-016). `app/.dockerignore`.
- `loadtest/locustfile.py`: `QuizTaker` user. It logs in with a random bot name, takes random quizzes with random answers, and sometimes opens the leaderboard (D-018).
- `docker-compose.yml`: app (AUTO_SEED, named volume) plus Locust under the `load` profile (D-019).
- Verified: the image `kubequiz:dev` builds at 206 MB; the container reports **healthy**; `/api/stats` shows 3 quizzes / 18 questions; `id` shows uid=10001. A headless Locust run of 30 users for 30 s made **882 requests with 0 failures**, median 4 ms, p95 28 ms.
- Environment: Docker Desktop 29.8.0 is running; its VM has 12 CPUs and about 8 GB RAM.

### 2026-11-09 10:07 | M3 / M4 / M6 | K8s manifests, Ansible, monitoring (offline-verified)
- **WSL findings:** Ubuntu 26.04 with Python 3.14 but **no pip or ensurepip**. `sudo` needs a password. docker and kubectl (Docker Desktop's) work. minikube, Helm and Ansible are missing. As a result, all installs go to user space (D-020, D-021).
- **Blocked:** running `scripts/wsl-bootstrap.sh` was **denied by the Claude Code auto-mode safety classifier** ("Unauthorized Persistence"; the script appended to `~/.bashrc` and used a curl-to-sh installer). The `~/.bashrc` edit has been removed from the script, which now only prints a PATH tip. **The user needs to run the bootstrap themselves or approve it.**
- `k8s/`: namespace, configmap, secret.example, pvc, db-init-job, deployment (no replicas field; probes; non-root; read-only root FS; preStop), service (NodePort 30080), hpa (3..10 @50%), `monitoring/servicemonitor.yaml`, `locust/locust.yaml` (master + 2 workers), `locust/headless-job.yaml` + `locust/demo-settings.yaml`.
- `ansible/`: `ansible.cfg`, `inventory.ini` (localhost), `requirements.yml` (kubernetes.core ≥6.6), `group_vars/all.yml`, `site.yml`, `teardown.yml`, `scale-demo.yml`; roles prereqs, cluster, build, deploy, monitoring (+ dashboard ConfigMap template), loadtest (+ shared `locustfile.yml`).
- `monitoring/values.yaml` (slim kube-prometheus-stack) and `monitoring/dashboard-kubequiz.json` (9 panels: replicas, req/s, HPA CPU, submissions/min, 5xx, replicas over time, CPU per pod, req/s per pod, p50/p95).
- `scripts/`: `wsl-bootstrap.sh`, `run-playbook.sh` (sets ANSIBLE_CONFIG because `/mnt/d` is world-writable), `port-forward.sh`, `watch-scaling.sh`.
- Tool versions checked live and pinned (D-027): minikube v1.39.0, K8s v1.37.0, Helm v3.22.1, chart 93.1.0, ansible-core 2.18.20, kubernetes py 37.0.2.
- **Verified offline:** kubeconform strict (schemas downloaded on the host because containers can't reach raw.githubusercontent.com): 13/13 valid, ServiceMonitor skipped (CRD). `ansible-playbook --syntax-check` passes for all 3 playbooks. `ansible-lint`: clean. shellcheck: clean. Dashboard JSON parses.
- **Mistake fixed:** a PowerShell bulk-replace flattened arrays and replaced every `-` with a space in `roles/loadtest/tasks/{main,locustfile}.yml`. Both files were rewritten in full, then re-linted clean.
- Decisions D-011 (revised) and D-020 to D-029 recorded.

### 2026-11-09 10:13 | M7 / M8 | CI pipeline, e2e smoke test, README
- Checked first: the WSL bootstrap had **still not been run** (uv, Ansible, minikube and Helm all missing), so I did the unblocked milestones.
- `.github/workflows/ci.yml`: jobs test, infra-lint, e2e (kind), publish (GHCR, main only) (D-030).
- `scripts/e2e-smoke.sh`: applies `k8s/` with kubectl, then checks the db-init Job, 3 ready replicas, in-cluster curl through the Service (readyz, stats, home page, metrics, 40× `/api/info` must reach ≥2 distinct pods), a 30 s / 20-user Locust Job with 0 failures, and attempts counted in the shared DB (D-031).
- `README.md`: requirement mapping, mermaid architecture, features, layout, compose quick start, the WSL + Ansible deploy, what each role does, the scaling demo script, teardown, testing/CI, design notes, troubleshooting, limitations, screenshot checklist.
- Verified: actionlint clean (after quoting `${APP_VERSION}`), shellcheck clean, pytest still 22 passed.
- **Blocked:** a local run of the e2e script on a temporary kind cluster was **denied by the auto-mode classifier** ("Code from External": downloading and running `kind.exe`). It was not worked around. The e2e script has therefore **not been executed yet**; it will run in CI on push, or locally if the user approves kind.

### 2026-11-09 10:20 | M5 (pre-tuning) | Measured CPU per request, retuned HPA inputs
- Checked first: the WSL bootstrap had still not been run, and there is no git remote.
- docker compose + Locust: 100 users for 60 s gave **5646 requests, 0 failures, 94.7 req/s, median 6 ms, avg 12 ms**. Container CPU sampled with `docker stats`: steady average **~34% of a core (~340m)**, so about **3.6m CPU per request**.
- Conclusion: at 100m/50%, 300 users would want about 20 pods and pin at the max of 10. Changed (D-032): pod CPU request **200m**, demo default **200 users** (expect about 7 pods). Updated `k8s/deployment.yaml`, `hpa.yaml` comment, `locust/demo-settings.yaml`, `group_vars`, the dashboard panel title, README, PRD N3 and success criteria (baseline 3, not 2), and D-011.
- Still to confirm on live minikube (M5).

### 2026-11-09 11:37 | M3 / M4 / M6 / M7 | LIVE: bootstrap, GitHub + CI green, site.yml green and idempotent
- With the user's approval, ran `scripts/wsl-bootstrap.sh` in WSL: uv, ansible-core 2.18.20 and kubernetes.core 6.6.0 installed.
- With the user's approval, created a **private** GitHub repo via gh: https://github.com/pavannaik2004/KubeQuiz (the user did not specify public or private, so I chose private as the reversible option). Pushed `main`.
- **CI run 42564326187: all 4 jobs succeeded.** e2e on kind: seeded 3 quizzes; `/api/info` answered by **3 distinct pods**; Locust 593 requests, Job completed (0 failures); **200 attempts** in the shared DB; image published to GHCR.
- **Live `site.yml` needed 6 attempts. Fixes:**
  1. GitHub release downloads were flaky (TLS handshake timeout, connection reset, repeated **504**). Added `timeout: 60` + retries; skip downloads when the versioned binary already exists; install the chart from **OCI `oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack`** (D-033).
  2. minikube v1.39 defaults to **containerd**, so `minikube docker-env` failed (`moby/buildkit ... 404`). Now the image is built with Docker Desktop and copied in with `minikube image load` (D-012 revised).
  3. **Grafana OOMKilled** at a 256Mi limit; raised to 512Mi (request 256Mi) in `monitoring/values.yaml`.
- Then the idempotency check reported changed=3. Fixed (D-034): `--provenance=false --sbom=false` (the image ID was changing on every build), load only when the deployed annotation ID differs, Helm values inline instead of `values_files`.
- **Verified: two consecutive `site.yml` runs gave `ok=36 changed=0 failed=0`.** Cluster: quiz-app 3/3 Running, HPA `cpu: 0%/50%` (metrics-server OK), Prometheus/Grafana/operator/kube-state-metrics Running.
- Bumped the GitHub Actions to Node-24 majors (checkout/setup-python v7, buildx/login v4, metadata v6, build-push v7) after Node 20 deprecation warnings.
- Note: during debugging the image was rebuilt outside Ansible, so the image content in minikube is from an earlier build of the **same code**. The behaviour is identical; the next code change will load and roll normally.

### 2026-11-09 11:57 | M5 | LIVE scaling demo: done (two runs), keep-alive finding fixed
- CI run 42571166261 (with the live-run fixes and the bumped actions): **all 4 jobs succeeded**.
- **Run 1** (`scale-demo.yml`, 200 users, 5 min): HPA 3→6→3, 52,362 requests, 0 failures, 174.7 req/s, p99 1.1 s. **But** Prometheus `sum by (pod)(increase(flask_http_request_total[25m]))` showed only the 3 original pods served traffic (21,441 / 28,691 / 21,568); the 3 new pods served 0. Cause: Locust keep-alive connections pinned to the original pods, because a Service balances per TCP connection. Timeline: `docs/results/run1-keepalive-pinned.csv` (CPU 91% → 6 pods, then stuck at ~54% average).
- Fix (D-035): `self.client.close()` at the start of each quiz attempt in `loadtest/locustfile.py`. `scale-demo.yml` now notes the max attempt ID first and prints **submissions per pod** for the run, prints only the aggregate Locust lines, and the CPU message formatting is fixed.
- **Run 2:** HPA **3→7→3** (prediction from D-032 was about 7). **All 7 pods served** (3,775 / 3,765 / 3,672 on the original pods; 1,969 / 1,909 / 1,908 / 1,827 on the new ones). 53,310 requests, **0 failures**, 177.9 req/s, median 10 ms, p95 97 ms, **p99 470 ms** (was 1100), max 1754 ms (was 3200). Timeline `docs/results/run2-reconnect-balanced.csv`: CPU 129% → 7 pods within ~20 s, then **steady at exactly 50%**, then scale-in 7→6→3.
- Added `scripts/record-scaling.sh` (HPA timeline as CSV) and a README "Measured results" section.
- **Remaining:** screenshots for the report (app with pod footer, Grafana during scale-out, Locust UI, `kubectl get hpa -w`, Ansible recap). These need a browser, so the user takes them with `bash scripts/port-forward.sh`.
````

## File: DECISIONS.md
````markdown
# Decisions

These are decisions **Claude made on the user's behalf** while building KubeQuiz. Choices the user made explicitly are listed at the top for reference only.
To change one, say so and update its entry: set the status to `Reversed` and add a note.

## Decided by the user
- App stack: Flask + SQLite
- Cluster: minikube
- Load generator: Locust
- Extras: Prometheus + Grafana, GitHub Actions CI, admin page
- No Claude co-author or attribution in commits or PRs

---

## Format
`D-NNN | date | area`: **Decision**. *Why.* Alternatives considered. Status.

---

### D-001 | 2026-11-09 | Platform
**Run Ansible and minikube inside WSL2 Ubuntu, using Docker Desktop through its WSL integration.**
*Why:* Ansible does not run natively on Windows as a control node. WSL Ubuntu already exists on this machine.
Alternatives: an Ansible container, or a Linux VM. Status: Active.

### D-002 | 2026-11-09 | Storage
**All replicas share a single SQLite file on one PVC (minikube's hostPath `standard` StorageClass). SQLite runs in WAL mode with `busy_timeout=5000` and `synchronous=NORMAL`.**
*Why:* The user chose SQLite. A single-node cluster lets every pod mount the same RWO volume, and WAL allows concurrent readers alongside one writer.
Alternatives: SQLite per pod (breaks shared state), Postgres (rejected by the user). Status: Active. *Limitation:* this does not work on a multi-node cluster. The README documents it.

### D-003 | 2026-11-09 | App
**No student accounts. A student enters only a display name, which is stored in a signed Flask session cookie.**
*Why:* Keeps the pods stateless (any replica can serve any request) and keeps the project focused on DevOps.
Alternatives: accounts stored in the DB, or server-side sessions in Redis. Status: Active.

### D-004 | 2026-11-09 | App
**The quiz start time is stored in the signed session cookie, not in the DB. The server enforces the limit as `time_limit + 10s` grace; a late submission scores 0.**
*Why:* Start and submit can land on different pods, and the cookie travels with the user. It also avoids one DB write per quiz opened.
Alternatives: an `attempts` row created at start. Status: Active.

### D-005 | 2026-11-09 | App
**SECRET_KEY must be identical on all replicas and comes from a Kubernetes Secret. The app logs a warning when it falls back to the dev key.**
*Why:* With a random key per pod, a cookie signed by one pod would be rejected by the others.
Status: Active.

### D-006 | 2026-11-09 | App
**Answers are stored as JSON in `attempts.answers`, so the result page can rebuild the per-question review.**
*Why:* One row per attempt, with no answers table. Simple, and enough for the review page.
Status: Active.

### D-007 | 2026-11-09 | Security
**CSRF tokens protect admin forms only. Student quiz forms carry no CSRF token.**
*Why:* The admin actions are the destructive ones. Leaving the token off student forms keeps the Locust script simple, because it does not have to parse a token.
Alternatives: Flask-WTF on every form. Status: Active.

### D-008 | 2026-11-09 | Metrics
**`prometheus_flask_exporter` with `group_by="url_rule"` and a dedicated CollectorRegistry per app. Probe and metrics paths are excluded from the metrics.**
*Why:* `url_rule` avoids one time series per quiz id. A per-app registry stops tests from hitting "duplicated timeseries" errors. Excluding the probes keeps the request rate showing only real traffic.
Status: Active.

### D-009 | 2026-11-09 | Runtime
**Gunicorn runs 1 worker process with `gthread` and 4 threads per pod.**
*Why:* With a single process, Prometheus metrics need no multiprocess mode. Small pods make CPU climb, which makes HPA scaling visible.
Status: Active.

### D-010 | 2026-11-09 | Kubernetes
**A db-init Job seeds the schema and data before the Deployment rolls out. The app also runs `CREATE TABLE IF NOT EXISTS` at startup, which is harmless.**
*Why:* Prevents several replicas racing to seed the database at the same time.
Status: Active.

### D-011 | 2026-11-09 | Kubernetes
**HPA: minimum 3, maximum 10 replicas, 50% CPU target, scale-up immediately (+100% or +4 pods per 15s), 60s scale-down stabilization. Pods request cpu=200m (was 100m, see D-032), mem=128Mi. The Deployment has no `replicas:` field; the HPA owns it.**
*Why:* 3 replicas is the "multiple replicas" baseline. A fixed `replicas` in the Deployment would be reset on every `apply` and fight the HPA. The short stabilization window lets the demo show the scale-down within minutes; the default is 5 minutes.
Status: Active (revised 2026-11-09: min was 2; may be tuned in M5).

### D-012 | 2026-11-09 | Build
**Images are built with the host's Docker (Docker Desktop), then copied into the cluster with `minikube image load --overwrite=true`. `imagePullPolicy: IfNotPresent`. CI separately pushes to GHCR.**
*Why:* Needs no registry or credentials locally, and the host's build cache is reused.
Status: Active (revised 2026-11-09). The original plan was `minikube docker-env`, but minikube v1.39 defaults to the **containerd** runtime, where docker-env is experimental; the live run failed with `failed to inspect pulled image moby/buildkit ... 404`. Build-then-load works on any runtime.

### D-013 | 2026-11-09 | Service
**A NodePort Service, reached through `kubectl port-forward` from WSL so it is available on Windows at localhost.**
*Why:* With the docker driver on WSL, NodePorts are not directly reachable from Windows. An Ingress adds complexity the user did not ask for.
Status: Active.

### D-014 | 2026-11-09 | Admin
**The default admin password for local dev is `admin`. In Kubernetes it comes from a Secret whose value is set in Ansible `group_vars`.**
*Why:* Easy for a demo, and configurable. Status: Active.

### D-015 | 2026-11-09 | Docs
**Location of the project docs: `docs/PRD.md`, `CONTEXT.md` (progress log) and `DECISIONS.md` (this file).**
Status: Active.

### D-016 | 2026-11-09 | Docker
**Multi-stage image (a build stage creates a venv; the runtime stage copies only the venv and the code). It runs as fixed UID/GID 10001, and the HEALTHCHECK uses python's urllib because curl is not in the slim image.**
*Why:* A smaller image without build tooling, and the fixed UID lets the K8s `securityContext`/`fsGroup` give the pod write access to the PVC.
Status: Active.

### D-017 | 2026-11-09 | Repo
**`.gitattributes` forces LF line endings (except `.bat`/`.ps1`).**
*Why:* The repo is edited on Windows but its scripts run in WSL, containers and CI, where CRLF line endings break bash and shebang lines.
Status: Active.

### D-018 | 2026-11-09 | Load test
**Locust is pinned to `locustio/locust:2.31.8`. The simulated user mix: browse 1, take quiz 4 (open, answer randomly, submit, sometimes the leaderboard), /api/info 1; wait 1-3 s between tasks.**
*Why:* Taking quizzes dominates, as it would in a real exam. The pinned version makes runs reproducible.
Status: Active.

### D-019 | 2026-11-09 | Compose
**docker-compose runs a single app replica. Locust sits behind the `load` profile, so it starts only when asked.**
*Why:* Compose is only for local development. Replicas and scaling are demonstrated on Kubernetes.
Status: Active.

### D-020 | 2026-11-09 | Ansible
**Everything on the control node installs in user space with no sudo. minikube, kubectl and helm go to `~/.local/share/kubequiz-tools/<tool>-<version>`, symlinked into `~/.local/bin`. The Ansible roles use no `become`.**
*Why:* sudo in WSL needs a password, which breaks unattended runs. Versioned files plus symlinks make version bumps clean and re-runs no-ops.
Status: Active.

### D-021 | 2026-11-09 | Ansible
**Ansible is installed with `uv tool install` (ansible-core 2.18.20 on a uv-managed Python 3.12, plus the `kubernetes` client 37.0.2). The inventory uses `ansible_python_interpreter={{ ansible_playbook_python }}`.**
*Why:* Ubuntu 26.04 in WSL has Python 3.14 without `ensurepip`/pip, so the usual venv or pip route does not work without apt. uv is a single binary. ansible-core 2.22 would need Python ≥3.13, and 2.18 is a stable LTS-like line.
Status: Active.

### D-022 | 2026-11-09 | Deploy
**The image tag stays fixed (`kubequiz:1.0.0`). The deploy role stamps the pod template with the annotation `kubequiz/image-id: <docker image ID>`, so a changed build triggers a rolling update and an unchanged build changes nothing.**
*Why:* Builds reach minikube without a registry, so retagging every build isn't needed. Docker's layer cache gives a stable image ID (the host's ID), which keeps the playbook idempotent. The image is loaded into minikube only when the ID changed or the cluster lacks it.
Status: Active.

### D-023 | 2026-11-09 | Deploy
**The db-init Job is created only if it does not exist (k8s_info, then create). It is never re-applied.**
*Why:* Job pod templates are immutable, so re-applying after an image change fails. The seed only needs to run once per volume, and the seeder is idempotent anyway.
Status: Active.

### D-024 | 2026-11-09 | Load test
**The locustfile ConfigMap is generated by Ansible from `loadtest/locustfile.py`, and the same file is used by compose. Locust pods restart when the file's SHA1 changes (pod-template annotation).**
*Why:* Keeps a single copy of the load script.
Status: Active.

### D-025 | 2026-11-09 | Load test
**The scale demo is a headless Locust Job. Its numbers come from the `locust-demo` ConfigMap as `LOCUST_*` env vars. `scale-demo.yml` writes the ConfigMap, starts the Job, waits for the HPA to reach `demo_expect_replicas` (5), prints the Locust summary, then waits for scale-in.**
*Why:* Unattended and repeatable (no clicking in the Locust UI and no port-forward needed by Ansible). The Job manifest never changes. The Locust master/worker pair stays available for interactive demos.
Status: Active.

### D-026 | 2026-11-09 | Monitoring
**Slim kube-prometheus-stack: no Alertmanager, no node-exporter, no control-plane scrapes, no default rules or dashboards. `serviceMonitorSelectorNilUsesHelmValues: false`. The Grafana sidecar loads our dashboard from a ConfigMap labelled `grafana_dashboard` and sets it as the home dashboard.**
*Why:* Fits in the laptop memory budget and avoids red targets that cannot work in minikube. The selector change lets Prometheus see the ServiceMonitor in the `kubequiz` namespace.
Status: Active.

### D-027 | 2026-11-09 | Versions
**Pinned: minikube v1.39.0, Kubernetes/kubectl v1.37.0 (minikube's default), Helm v3.22.1 (latest Helm 3, not Helm 4), kube-prometheus-stack chart 93.1.0, kubernetes.core ≥6.6 <7, Locust 2.31.8.**
*Why:* Reproducible runs. These were checked on 2026-11-09 against GitHub, PyPI and Galaxy and are mutually compatible. Helm 4 was avoided because kubernetes.core.helm targets the Helm 3 CLI. Locust stays at the version load-tested in M2.
Status: Active.

### D-028 | 2026-11-09 | minikube
**minikube runs with 4 CPUs and 4600 MB of RAM.**
*Why:* The Docker Desktop VM has about 8 GB in total, and Docker needs headroom. With monitoring (~1.2 GB), up to 10 app pods (256Mi limits) and Locust, this fits. If memory gets tight, use `enable_monitoring=false`.
Status: Active.

### D-030 | 2026-11-09 | CI
**GitHub Actions runs four jobs: `test` (flake8 + pytest), `infra-lint` (kubeconform strict, Ansible syntax-check + ansible-lint, shellcheck, dashboard JSON), `e2e` (builds the image, creates a kind cluster, runs `scripts/e2e-smoke.sh`) and `publish` (GHCR push on `main` only, tags `1.0.0`, `sha-<short>` and `latest`, using `GITHUB_TOKEN`).**
*Why:* The e2e job deploys the real manifests on a real cluster in every run, including a Locust run that must have zero failures. CI uses kind rather than minikube because it starts faster on runners; the manifests are the same. GHCR needs no extra secrets.
Status: Active.

### D-031 | 2026-11-09 | Testing
**The e2e smoke test is one script (`scripts/e2e-smoke.sh`), used by CI and runnable by hand on any fresh cluster.** It applies the plain `k8s/` files with kubectl, not Ansible, so it tests the manifests independently of the automation.
Status: Active.

### D-032 | 2026-11-09 | Autoscaling tuning
**The pod CPU request was raised from 100m to 200m, keeping the 50% HPA target. The default demo load went from 300 to 200 simulated users.**
*Why (measured):* a docker-compose run with 100 Locust users gave **94.7 req/s at about 340m CPU (about 3.6m per request)** with 0 failures. At 100m/50%, one pod saturates at about 14 req/s, so even 50 users would ask for 4 pods and 300 users for about 20, pinning the demo at the 10-pod cap. At 200m/50% it is about 1 pod per 30 users: 200 users gives about 7 pods, showing replicas tracking the load. Capacity check: 10 × 200m = 2 cores, which fits in minikube's 4 CPUs after the control plane (~0.85), monitoring (~0.22) and Locust (~0.45) requests.
Status: Active (re-check against the live minikube numbers in M5).

### D-033 | 2026-11-09 | Monitoring / network resilience
**kube-prometheus-stack is installed from the OCI registry `oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack` (same version, 93.1.0) instead of the classic Helm repo. Network downloads (minikube, kubectl, helm, chart) have `timeout: 60` plus `until`/`retries`.**
*Why:* During the first live runs, GitHub release-asset downloads were flaky on this network: a TLS handshake timeout on the minikube checksum, then a connection reset and **4× 504 Gateway Timeout** on the chart tarball, while ghcr.io OCI pulls worked immediately. The classic repo's tarballs are GitHub release assets; OCI avoids them and also drops the `helm repo add` step.
Status: Active.

### D-034 | 2026-11-09 | Idempotency (found in live runs)
**(a) Images are built with `--provenance=false --sbom=false`. (b) The build role loads the image into minikube only when the host image ID differs from the `kubequiz/image-id` annotation on the running Deployment, or the tag is missing from minikube. (c) Helm values are passed inline (`values: lookup(values.yaml) | from_yaml | combine(...)`) instead of `values_files`.**
*Why:* Live re-runs of `site.yml` reported changed=3. (a) Docker 29/BuildKit attaches provenance attestations with a timestamp, so every cached rebuild got a **new image ID** (measured: 3 builds gave 3 IDs; with the flags, 3 builds gave 1 ID), which re-loaded the image and rolled the pods on every run. (b) Comparing against the deployed ID also covers the image being rebuilt outside Ansible. (c) With `values_files`, kubernetes.core.helm cannot detect "no change" without the helm-diff plugin, so it upgraded on every run. Result: two consecutive runs report **changed=0**.
Status: Active.

### D-035 | 2026-11-09 | Load test realism (found in the live demo)
**Each simulated student drops its pooled HTTP connection (`self.client.close()`) at the start of every quiz attempt, keeping its cookies. `scale-demo.yml` now reports quiz submissions per pod for the run.**
*Why:* In the first live demo the HPA scaled 3→6 correctly (CPU 91%), but Prometheus showed **only the 3 original pods served any requests** (~21k, 29k, 21k); the 3 new pods served 0, and average CPU sat at about 54% (3 pods at ~108% plus 3 idle). The cause: a Kubernetes Service (kube-proxy, L4) balances per TCP connection, and Locust's keep-alive sessions, all opened in the first 20 s, stayed pinned to the original pods. Reconnecting per attempt mimics a browser after idle time and lets new pods receive traffic. Real-world equivalents are short keep-alive timeouts, L7 ingress/mesh balancing, or `maxRequestsPerConnection`. Evidence: `docs/results/run1-keepalive-pinned.csv`.
Status: Active.

### D-029 | 2026-11-09 | Deploy
**Ansible applies the plain files in `k8s/` (`kubernetes.core.k8s src:`), except the Secret, which it builds from group_vars. `k8s/secret.example.yaml` is only for manual `kubectl` use.**
*Why:* `k8s/` stays usable with plain `kubectl apply`, and no real secret values live there.
Status: Active.
````

## File: docker-compose.yml
````yaml
# Local development without Kubernetes.
#   docker compose up --build            -> app on http://localhost:8080
#   docker compose --profile load up     -> also Locust UI on http://localhost:8089
services:
  app:
    build:
      context: ./app
      args:
        APP_VERSION: dev
    image: kubequiz:dev
    ports:
      - "8080:8080"
    environment:
      SECRET_KEY: compose-dev-secret
      ADMIN_PASSWORD: admin
      AUTO_SEED: "true"
      DB_PATH: /data/quiz.db
    volumes:
      - quiz-data:/data
    restart: unless-stopped

  locust:
    image: locustio/locust:2.31.8
    profiles: ["load"]
    depends_on:
      app:
        condition: service_healthy
    ports:
      - "8089:8089"
    volumes:
      - ./loadtest:/mnt/locust:ro
    command: -f /mnt/locust/locustfile.py --host http://app:8080

volumes:
  quiz-data:
````

## File: README.md
````markdown
# KubeQuiz: Kubernetes-Based Online Quiz System

A scalable online examination platform, built as **DevOps Project 7**:

| Requirement | How KubeQuiz does it |
|---|---|
| **Docker**: quiz application containers | Flask app in a multi-stage, non-root image (`app/Dockerfile`), plus `docker-compose.yml` for local development |
| **Kubernetes**: multiple application replicas | Deployment with **3 to 10 replicas** behind a Service; shared SQLite volume; health probes; rolling updates |
| **Ansible**: automated deployment | `ansible/site.yml` installs the tools, starts minikube, builds the image, and deploys the app, monitoring and the load generator; idempotent |
| **Extension**: horizontal scaling with simulated users | HorizontalPodAutoscaler (50% CPU) + **Locust** simulated students; `ansible/scale-demo.yml` shows the scale-out and scale-in; Grafana dashboard |

Project documents: [PRD](docs/PRD.md) · [progress log](CONTEXT.md) · [design decisions](DECISIONS.md)

---

## Architecture

```mermaid
flowchart LR
    subgraph WSL["WSL2 Ubuntu (Ansible control node)"]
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
scripts/            WSL bootstrap, playbook runner, port-forward, watch, e2e smoke test
.github/workflows/  CI: lint, tests, manifest/Ansible validation, kind E2E, GHCR publish
```

---

## 1. Quick start with Docker only

```bash
docker compose up --build                 # app on http://localhost:8080
docker compose --profile load up          # + Locust UI on http://localhost:8089
```
Admin password: `admin`.

## 2. Full Kubernetes deployment (Windows + WSL2)

**You need:** Docker Desktop with *Settings → Resources → WSL Integration → Ubuntu* turned on, and about 6 GB of RAM free.

```bash
# in an Ubuntu (WSL) terminal
cd /mnt/d/projects/KubeQuiz

# one-time: installs uv, ansible-core and the kubernetes.core collection into ~/.local (no sudo)
bash scripts/wsl-bootstrap.sh

# everything else: minikube, kubectl, helm, cluster, image, app, monitoring, Locust
bash scripts/run-playbook.sh site.yml
```
Run `site.yml` a second time: every task reports `ok`, nothing `changed`. That is idempotency.

Useful variants:
```bash
bash scripts/run-playbook.sh site.yml --tags deploy               # rebuild + redeploy only the app
bash scripts/run-playbook.sh site.yml -e enable_monitoring=false  # lighter, no Prometheus/Grafana
```

Open the UIs (WSL forwards these ports to Windows):
```bash
bash scripts/port-forward.sh
```
| What | URL | Login |
|---|---|---|
| Quiz app | http://localhost:8080 | admin password `admin123` |
| Locust | http://localhost:8089 | |
| Grafana | http://localhost:3000 | `admin` / `admin` |
| Prometheus | http://localhost:9090 | |

> `scripts/run-playbook.sh` exists because the repo lives on `/mnt/d`, which WSL mounts as world-writable, and Ansible ignores an `ansible.cfg` in such a directory. The wrapper sets `ANSIBLE_CONFIG` explicitly.

### What `site.yml` does

| Role | Steps |
|---|---|
| `prereqs` | Checks Docker; downloads pinned **minikube v1.39.0, kubectl v1.37.0, helm v3.22.1** (checksum-verified) into `~/.local/bin` |
| `cluster` | `minikube start` (4 CPUs, 4600 MB, Kubernetes v1.37.0) if not running; enables **metrics-server**; waits for the node |
| `build` | Builds `kubequiz:1.0.0` **inside minikube's Docker** (no registry); reports `changed` only if the image ID changed |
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
# load balancing: different pods answer
for i in $(seq 10); do curl -s localhost:8080/api/info; echo; done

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
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt   # Windows path; use .venv/bin on Linux
.venv/Scripts/python -m pytest            # 22 tests
.venv/Scripts/python -m flake8 kubequiz tests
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
| `docker info` fails in WSL | Start Docker Desktop; enable WSL integration for Ubuntu |
| HPA `TARGETS` shows `<unknown>` | metrics-server is still starting; wait about 1 minute (`kubectl -n kube-system get deploy metrics-server`) |
| `minikube start` fails on memory | Lower `minikube_memory_mb` in `group_vars/all.yml` or raise Docker Desktop's memory limit |
| Grafana/Prometheus too heavy | `-e enable_monitoring=false` |
| Ansible ignores `ansible.cfg` | Use `scripts/run-playbook.sh` (see above) |

## Known limitations

- SQLite on a shared single-node volume: correct on minikube, not for multi-node clusters (use Postgres there).
- Student identity is just a display name, and the demo secrets in `group_vars` are plaintext (use Ansible Vault in real use).

## Screenshots

_Add for the report: app home page with the pod name in the footer · `kubectl get hpa -w` during the demo · Grafana dashboard during scale-out · Locust UI · Ansible `site.yml` recap._
````
