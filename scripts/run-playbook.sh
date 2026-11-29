#!/usr/bin/env bash
# Run an Ansible playbook from ansible/ with the repo's config.
#
# Sets ANSIBLE_CONFIG explicitly so the repo's ansible.cfg is always used.
# On native Linux this is just a convenience; under WSL it is required,
# because a repo on /mnt/<drive> is world-writable and Ansible then
# ignores an ansible.cfg found in the current directory.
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
