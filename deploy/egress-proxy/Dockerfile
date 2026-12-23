# PLT-021: the egress proxy. Squid from Debian's signed package, pinned, run
# unmodified (GPL-2.0, a separate service). No Docker Official Image exists for
# Squid. The base is pinned by digest; the squid version is updated by hand (PLT-012).
# The allow-list is not built in: Compose mounts it read-only (SEC-57).
FROM debian:trixie-20261218-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
RUN apt-get update \
    && apt-get install -y --no-install-recommends squid=6.13-2+deb13u4 \
    && rm -rf /var/lib/apt/lists/*
COPY squid.conf /etc/squid/squid.conf
# Debian's `proxy` user.
USER 13
EXPOSE 3128
ENTRYPOINT ["squid", "-N", "-f", "/etc/squid/squid.conf"]
