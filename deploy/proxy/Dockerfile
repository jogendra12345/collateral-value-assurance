# PLT-023: the proxy. nginx from Debian's signed package, pinned, on the same
# digest-pinned Debian base as egress-proxy (PLT-021); the nginx version is updated
# by hand (PLT-012). Our configuration is built in (no volumes, no secrets).
FROM debian:trixie-20261218-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx=1.26.3-3+deb13u12 \
    && rm -rf /var/lib/apt/lists/*
COPY nginx.conf /etc/nginx/nginx.conf
# Debian's `www-data` user.
USER 33
EXPOSE 8080
ENTRYPOINT ["nginx", "-e", "stderr", "-g", "daemon off;"]
