# rucio-mcp image

[rucio-mcp](https://github.com/kratsg/rucio-mcp) is an MCP server for
[Rucio](https://rucio.cern.ch). Upstream publishes it only to PyPI and
conda-forge; this image is what a coffea-casa facility runs behind its MCP
gateway, so nothing is installed when the pod starts.

Published by [`rucio-mcp-image.yaml`](../../.github/workflows/rucio-mcp-image.yaml)
on merge to `master`:

- `hub.opensciencegrid.org/coffea-casa/rucio-mcp:<version>-<commit>`, and
  `:<version>` for the latest build of that version
- the same tags under `ghcr.io/coffeateam/coffea-casa/rucio-mcp`

Deploy by digest; the workflow's run summary shows it.

## Contents

- AlmaLinux 9.7 (pinned by digest), Python 3.12 in `/opt/rucio-mcp`
- the Python packages in `requirements.txt`, each pinned with its sha256
  (`pip install --require-hashes`)
- the IGTF grid CAs from OSG's `osg-ca-certs` (as in `cc-dask-alma9`), with
  `X509_CERT_DIR=/etc/grid-security/certificates`. Both rucio-mcp and the
  Rucio client use it; the CERN Grid CA is needed for `cms-rucio.cern.ch`.
- runs as UID 1000 and writes only to `/tmp`, so it works with a read-only
  root filesystem

The entrypoint is `rucio-mcp`; pass the `serve` arguments, for example
`serve --transport http --host 0.0.0.0 --port 9000 --site cms --read-only
--resource-url https://<public host>`.

## Updating rucio-mcp

1. Change the pin in `requirements.in`.
2. Regenerate `requirements.txt` with the image's Python:

   ```sh
   docker run --rm --platform linux/amd64 -v "$PWD/docker/rucio-mcp:/w" -w /w almalinux:9.7 sh -c '
     dnf -q install -y python3.12 python3.12-pip &&
     python3.12 -m pip -q install pip-tools==7.5.2 &&
     python3.12 -m piptools compile -q --generate-hashes --allow-unsafe --strip-extras \
       -o requirements.txt requirements.in'
   ```

3. Check which tools the new version serves with `--read-only`; a facility
   gateway may list them (opendataaf-dev does).

## Testing

```sh
docker build --platform linux/amd64 -t rucio-mcp:test docker/rucio-mcp
docker/rucio-mcp/test-image.sh rucio-mcp:test
```

`test-image.sh` checks TLS to CMS Rucio with the image's CAs, starts the
server as it runs in a cluster (read-only root filesystem, no capabilities),
and checks that `--read-only` serves no tool that changes Rucio state.
