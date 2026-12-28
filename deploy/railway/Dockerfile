# Same ERPNext pin as the Railway template this service already runs.
# Lumen is installed into the image so a restart or redeploy keeps the app code,
# Python package, and built chat assets. The sites volume alone cannot do that.
FROM frappe/erpnext:v16.64.0@sha256:12344f66d69c50183c6873a2cd0a20f0377b9e3945fde724e958a3ee43cb0fde

USER frappe
WORKDIR /home/frappe/frappe-bench

COPY --chown=frappe:frappe . /home/frappe/lumen-src
COPY --chown=frappe:frappe --chmod=0755 deploy/railway/install-lumen.sh /tmp/install-lumen.sh
RUN /tmp/install-lumen.sh && rm -f /tmp/install-lumen.sh

USER root

RUN apt-get update \
 && apt-get install -y --no-install-recommends redis-server \
 && rm -rf /var/lib/apt/lists/*

RUN sed -i -e 's/^worker_processes .*/worker_processes 2;/' \
 -e 's|^error_log .*|error_log stderr;|' /etc/nginx/nginx.conf

# The Railway volume mounts over sites/ and hides these; the entrypoint puts them back.
RUN cp sites/apps.txt sites/apps.json /home/frappe/ \
 && grep -qx lumen_assistant /home/frappe/apps.txt

RUN env/bin/python -W ignore -m compileall -q env/lib/python3.*/site-packages/whoosh

COPY deploy/railway/nginx.conf /templates/nginx/railway.conf.template
COPY --chmod=0755 deploy/railway/railway-entrypoint.sh /railway-entrypoint.sh
COPY --chmod=0755 deploy/railway/erpnext-backup deploy/railway/erpnext-restore /usr/local/bin/

ENTRYPOINT ["/railway-entrypoint.sh"]
CMD []
