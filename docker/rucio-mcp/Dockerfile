# rucio-mcp (https://github.com/kratsg/rucio-mcp): MCP server for Rucio, run
# behind a facility's MCP gateway. The upstream project publishes only to PyPI
# and conda-forge, so the facility deployment runs this prebuilt image: nothing
# is installed when the pod starts.
#
# - Python packages: rucio-mcp at the version in requirements.in; pip resolves
#   its dependencies at build time. Deploy by digest: that pins the result.
# - Grid CAs (CERN Grid CA for cms-rucio.cern.ch and the other IGTF CAs):
#   osg-ca-certs, as in cc-dask-alma9, in /etc/grid-security/certificates.
#
# Built, scanned (Trivy), tested and published by .github/workflows/rucio-mcp-image.yaml.
FROM almalinux:9.9@sha256:02df05719ef287ebd0df0a1eedb9172a00bd70703aed7b25660e426b8e0d6047

LABEL org.opencontainers.image.title="rucio-mcp" \
      org.opencontainers.image.description="rucio-mcp with the IGTF grid CAs, for coffea-casa MCP gateways" \
      org.opencontainers.image.source="https://github.com/CoffeaTeam/coffea-casa" \
      org.opencontainers.image.licenses="Apache-2.0"

# dnf upgrade: the base image lags the AlmaLinux security updates (OpenSSL,
# glibc, ...); the workflow builds without cache, so every build gets them.
RUN dnf upgrade -y --refresh \
    && dnf install -y https://repo.osg-htc.org/osg/24-main/osg-24-main-el9-release-latest.rpm \
    && dnf install -y --setopt=install_weak_deps=False \
        python3.12 \
        osg-ca-certs \
    && dnf clean all \
    && rm -rf /var/cache/dnf

COPY requirements.in /tmp/requirements.in
RUN python3.12 -m venv /opt/rucio-mcp \
    && /opt/rucio-mcp/bin/pip install --no-cache-dir -r /tmp/requirements.in \
    && rm /tmp/requirements.in \
    && find /opt/rucio-mcp -name '__pycache__' -type d -prune -exec rm -rf {} +

# X509_CERT_DIR is the one CA setting both need: rucio-mcp's OIDC login calls
# and start-up check, and the Rucio client (it falls back to certifi only
# when X509_CERT_DIR is unset).
ENV PATH=/opt/rucio-mcp/bin:${PATH} \
    X509_CERT_DIR=/etc/grid-security/certificates \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Runs as any non-root UID (the deployment sets it); writes only to /tmp.
USER 1000:1000
EXPOSE 9000 9001
ENTRYPOINT ["rucio-mcp"]
CMD ["serve", "--help"]
