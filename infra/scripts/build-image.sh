#!/usr/bin/env bash
set -euo pipefail

# Builds custom ERPNext v16 image via upstream frappe_docker layered Containerfile
# using infra/apps.json (erpnext, india_compliance, crm, erpnext_s3_integration, tally_migrator).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${INFRA_DIR}/.." && pwd)"
FRAPPE_DOCKER_DIR="${INFRA_DIR}/frappe_docker"
TAG="${1:-windseal-erpnext:v16}"

if [[ ! -d "${FRAPPE_DOCKER_DIR}" ]]; then
  echo "Cloning official frappe/frappe_docker..."
  git clone --depth 1 https://github.com/frappe/frappe_docker.git "${FRAPPE_DOCKER_DIR}"
fi

echo "Building base layered image with upstream apps.json -> ${TAG}-base..."
docker build \
  --build-arg=FRAPPE_PATH=https://github.com/frappe/frappe \
  --build-arg=FRAPPE_BRANCH=version-16 \
  --secret=id=apps_json,src="${INFRA_DIR}/apps.json" \
  --tag="${TAG}-base" \
  --file="${FRAPPE_DOCKER_DIR}/images/layered/Containerfile" \
  "${FRAPPE_DOCKER_DIR}"

echo "Layering local windseal_core app -> ${TAG}..."
docker build \
  --build-arg=ERPNEXT_BASE_IMAGE="${TAG}-base" \
  --tag="${TAG}" \
  --file="${REPO_ROOT}/Dockerfile" \
  "${REPO_ROOT}"

echo "Done: ${TAG}"
