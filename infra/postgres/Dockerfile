# PostGIS (base) mais pgvector por pacote do PGDG (D17).
FROM postgis/postgis:18-3.7@sha256:d15ce49573815bae77db4299ef43571efe5cb334eb9002a761492b6ce3f21269

# openssl e zstd vêm da base com CVE já corrigido no Debian: instalar de novo traz a versão corrigida (trivy).
# O script de init criaria extensões só no banco inicial; quem cria extensão é a migração.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-18-pgvector \
        libssl3t64 openssl openssl-provider-legacy libzstd1 zstd \
    && rm -rf /var/lib/apt/lists/* \
    && rm /docker-entrypoint-initdb.d/10_postgis.sh
