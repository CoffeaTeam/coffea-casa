# rucio-mcp (https://github.com/kratsg/rucio-mcp): MCP server for Rucio, run
# behind a facility's MCP gateway. The upstream project publishes only to PyPI
# and conda-forge, so the facility deployment runs this prebuilt image: nothing
# is installed when the pod starts.
#
# - Python packages: requirements.txt, every package pinned with its sha256
#   (pip --require-hashes). Change the version in requirements.in and
#   regenerate requirements.txt as described in README.md.
# - Grid CAs (CERN Grid CA for cms-rucio.cern.ch and the other IGTF CAs):
#   osg-ca-certs, as in cc-dask-alma9, in /etc/grid-security/certificates.
#
# Built, tested and published by .github/workflows/rucio-mcp-image.yaml.
FROM almalinux:9.7@sha256:2d57aea965da8fbda97736ec5125c1b683ce271438038ea1906b2391e89b77d2

LABEL org.opencontainers.image.title="rucio-mcp" \
      org.opencontainers.image.description="rucio-mcp with the IGTF grid CAs, for coffea-casa MCP gateways" \
      org.opencontainers.image.source="https://github.com/CoffeaTeam/coffea-casa" \
      org.opencontainers.image.licenses="Apache-2.0"

RUN dnf install -y https://repo.osg-htc.org/osg/24-main/osg-24-main-el9-release-latest.rpm \
    && dnf install -y --setopt=install_weak_deps=False \
        python3.12 \
        osg-ca-certs \
    && dnf clean all \
    && rm -rf /var/cache/dnf

COPY requirements.txt /tmp/requirements.txt
RUN python3.12 -m venv /opt/rucio-mcp \
    && /opt/rucio-mcp/bin/pip install --no-cache-dir --no-deps --require-hashes \
        -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt \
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
