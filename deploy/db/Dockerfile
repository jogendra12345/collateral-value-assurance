# DB-001: PostgreSQL 16 (ADR-0003). The base image is pinned by digest.
FROM postgres:16.16-trixie@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084
# gosu only switches from root to postgres; this image never starts as root.
RUN rm /usr/local/bin/gosu
# A password for every connection; the image trusts local ones by default.
ENV POSTGRES_INITDB_ARGS=--auth=scram-sha-256
COPY roles.sql /docker-entrypoint-initdb.d/10-roles.sql
USER 999
EXPOSE 5432
