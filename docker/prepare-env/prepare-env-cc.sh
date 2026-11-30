#!/usr/bin/env bash
#FIX: /usr/local/etc/conda/activate.d/activate-binutils_linux-64.sh: line 68: ADDR2LINE: unbound variable
# e.g. “unbound variable” ERROR when conda invoked within bash scripts containing command “set -u”
#set -Eeuo pipefail

[[ "${DEBUG:-}" == "1" ]] && set -x

CONDA_BIN="/usr/local/bin"
SCHEdd_CONF="/opt/condor/config.d/schedd"

########################################
# Conda init
########################################

if [[ -f "$CONDA_BIN/conda" ]]; then
    eval "$("$CONDA_BIN/conda" shell.bash hook)"
else
    echo "Conda not found at $CONDA_BIN/conda"
fi

# Git (and other) bash completions come from the bash-completion RPM installed
# in the Dockerfile: /etc/profile.d/bash_completion.sh is loaded by /etc/bashrc
# in every interactive shell. Sourcing them here would not work, since this
# entrypoint is not the user's shell and functions don't reach child shells.

########################################
# ServiceX config
########################################

# Per-user ServiceX token, provisioned by the hub's pre_spawn_hook
# (jupyterhub.custom.servicexExchangeUrl) from the user's IdP token.
SERVICEX_TOKEN_FILE="${SERVICEX_TOKEN_FILE:-/etc/cmsaf-secrets/servicex_token}"

if [[ -n "${SERVICEX_HOST:-}" && -n "${SERVICEX_TYPE:-}" ]]; then
    (
    umask 077
    cat > "$HOME/.servicex" <<EOF
api_endpoints:
  - name: ${SERVICEX_TYPE}
    endpoint: ${SERVICEX_HOST}
    type: ${SERVICEX_TYPE}
EOF
    if [[ -s "$SERVICEX_TOKEN_FILE" ]]; then
        printf '    token: %s\n' "$(cat "$SERVICEX_TOKEN_FILE")" >> "$HOME/.servicex"
        echo "ServiceX config generated (with token)."
    else
        echo "ServiceX config generated (no token)."
    fi
    )
fi

#######################################

JUPYTER_CONFIG=$(jupyter --config-dir)
ln -sf $DASK_ROOT_CONFIG/labextension.yaml "$JUPYTER_CONFIG/dask_labextension.yaml"

# Verify symlink
ls -la "$JUPYTER_CONFIG/dask_labextension.yaml"

########################################
# Dask configuration
########################################

# worker-image (WORKER_IMAGE:TAG) and the TLS cert paths (CERT_DIR) are baked
# into /opt/dask at image build time (Dockerfile.cc-dask-alma9).
#
# Notebook-pod Dask settings (labextension factory, TLS on/off, ...) come
# from the Helm chart: .Values.daskConfig is mounted at /usr/local/etc/dask
# and overrides these image defaults. Don't sed them here.

########################################
# HTCondor scheduler config
########################################

# Image-level defaults from the build-time env vars. The Helm chart can
# override any key via .Values.htcondor.config, mounted as
# /opt/condor/config.d/zz-coffea-casa-chart (read after this file).

{
    echo "CONDOR_HOST = ${CONDOR_HOST:-}"
    echo "COLLECTOR_NAME = ${COLLECTOR_NAME:-}"
    echo "UID_DOMAIN = ${UID_DOMAIN:-}"
    echo "SCHEDD_HOST = ${SCHEDD_HOST:-}"
    echo "DELEGATE_JOB_GSI_CREDENTIALS = FALSE"
} > "$SCHEdd_CONF"


########################################
# Environment installation
########################################

# Check for environment.yaml or environment.yml and update the environment
# Determine which environment file to use
ENV_FILE=""
if [ -s "$HOME/environment.yaml" ]; then
    ENV_FILE="$HOME/environment.yaml"
elif [ -s "$HOME/environment.yml" ]; then
    ENV_FILE="$HOME/environment.yml"
fi


# Update conda environment if a valid YAML was found
if [ -n "$ENV_FILE" ]; then
    echo "Updating conda environment from $(basename "$ENV_FILE")"
    "$CONDA_BIN/mamba" env update -f "$ENV_FILE"
fi

# Install Python packages from requirements.txt if it exists
if [ -f "$HOME/requirements.txt" ]; then
    "$CONDA_BIN/python" -m pip install -r "$HOME/requirements.txt"
fi

########################################
# Extra packages
########################################

[[ -n "${EXTRA_CONDA_PACKAGES:-}" ]] && \
    "$CONDA_BIN/mamba" install -y ${EXTRA_CONDA_PACKAGES}

[[ -n "${EXTRA_PIP_PACKAGES:-}" ]] && \
    "$CONDA_BIN/pip" install ${EXTRA_PIP_PACKAGES}

########################################
# Execute main process
########################################

exec "$@"
