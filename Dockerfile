# Thin custom image extending official Frappe/ERPNext v16 with Windseal's app baked in.
# For full multi-app layered builds (india_compliance, crm, erpnext_s3_integration,
# tally_migrator), use infra/scripts/build-image.sh with infra/apps.json and frappe_docker.

ARG ERPNEXT_BASE_IMAGE=frappe/erpnext:v16
FROM ${ERPNEXT_BASE_IMAGE}

USER root
COPY --chown=frappe:frappe apps/windseal_core /home/frappe/frappe-bench/apps/windseal_core

USER frappe
WORKDIR /home/frappe/frappe-bench
RUN /home/frappe/frappe-bench/env/bin/pip install --no-cache-dir -e apps/windseal_core \
    && echo "windseal_core" >> sites/apps.txt
