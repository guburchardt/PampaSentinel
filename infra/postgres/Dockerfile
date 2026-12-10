# PostGIS (base) mais pgvector por pacote do PGDG (D17).
FROM postgis/postgis:18-3.7@sha256:d15ce49573815bae77db4299ef43571efe5cb334eb9002a761492b6ce3f21269

# A base fixada por digest envelhece: o upgrade aplica as correções de segurança que o Debian já publicou
# (sem lista de pacotes; é o que mantém o gate trivy verde a cada CVE novo com correção).
# O script de init criaria extensões só no banco inicial; quem cria extensão é a migração.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends postgresql-18-pgvector \
    && rm -rf /var/lib/apt/lists/* \
    && rm /docker-entrypoint-initdb.d/10_postgis.sh
