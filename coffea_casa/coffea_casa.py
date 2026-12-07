"""CoffeaCasaCluster class"""
import os
from pathlib import Path
import socket
import subprocess
import uuid
import dask
from dask_jobqueue.htcondor import HTCondorCluster, HTCondorJob, quote_environment
from distributed.security import Security

from .env_pack import ENV_TARBALL_ATTR, WHEELS_DIR_NAME, prepare_shipped_env
from .ship_env_preload import PREFIX_ENV_VAR

# Port settings
DEFAULT_SCHEDULER_PORT = 8786
DEFAULT_DASHBOARD_PORT = 8785
DEFAULT_CONTAINER_PORT = 8786
DEFAULT_NANNY_PORT = 8001

# Security settings for Dask scheduler
SECRETS_DIR = Path("/etc/cmsaf-secrets")
SECRETS_DIR_CHOWN = Path("/etc/cmsaf-secrets-chown")
CA_FILE = SECRETS_DIR / "ca.pem"
CERT_FILE = SECRETS_DIR / "hostcert.pem"
KEY_FILE = SECRETS_DIR / "hostkey.pem"
HOME_DIR = Path.home()
PIP_REQUIREMENTS = HOME_DIR / "requirements.txt"
# Default directory for worker stdout/stderr (jobqueue log-directory)
DEFAULT_LOG_DIR = HOME_DIR / "dask-worker-logs"

# conda, with yml/yaml both supported
if (HOME_DIR / "environment.yaml").is_file():
    CONDA_ENV = HOME_DIR / "environment.yaml"
else:
    CONDA_ENV = HOME_DIR / "environment.yml"


# Job attribute listing the ship_paths names; the worker entrypoint puts the
# job directory on PYTHONPATH when it is set (see worker-args.sh)
SHIPPED_PATHS_ATTR = "CoffeaCasaShippedPaths"
# Site settings passed from the notebook's environment to the HTCondor
# workers. The worker image only has build-time defaults for these, while the
# notebook pod gets the deployment's values from the Helm chart.
# (BEARER_TOKEN_FILE is not passed: the worker's token path differs.)
WORKER_ENV_PASSTHROUGH = ("XCACHE_HOST", "XCACHE_PORT")
# Job-directory names the worker entrypoint gives a meaning of their own
RESERVED_SHIP_NAMES = {"environment.yaml", "environment.yml", "requirements.txt",
                       "condor_token", WHEELS_DIR_NAME}


def _resolve_ship_paths(ship_paths, other_input_files):
    """Validate ``ship_paths`` and return them as absolute Paths.

    HTCondor transfers every input into the same job directory under its base
    name, so names must be unique and not clash with the cluster's own files.
    """
    if not ship_paths:
        return []
    if isinstance(ship_paths, (str, os.PathLike)):
        ship_paths = [ship_paths]
    taken = {Path(f).name for f in other_input_files} | RESERVED_SHIP_NAMES
    resolved = []
    for entry in ship_paths:
        path = Path(entry).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"ship_paths entry {entry!r} does not exist")
        if path.name in taken:
            raise ValueError(
                f"ship_paths entry {entry!r}: the name {path.name!r} is already "
                "used by another file transferred to the workers")
        if "," in path.name:
            raise ValueError(f"ship_paths entry {entry!r}: names can't contain ','")
        taken.add(path.name)
        resolved.append(path)
    return resolved


def bearer_token_path():
    """Return the path to the bearer token or None if not found"""
    def check_token_path(path, suffix=''):
        token_path = f'{path}{suffix}'
        if Path(token_path).is_file():
            return token_path
        return None

    # 1. Check BEARER_TOKEN_FILE env variable
    try:
        path = check_token_path(os.environ['BEARER_TOKEN_FILE'])
        if path:
            return path
    except KeyError:
        pass

    # 2. Check /etc/cmsaf-secrets-chown/access_token (CMS AF mounted token)
    path = check_token_path('/etc/cmsaf-secrets-chown/access_token')
    if path:
        return path

    # 3. Check XDG_RUNTIME_DIR + /bt_u$UID
    try:
        xdg_runtime_dir = os.environ['XDG_RUNTIME_DIR']
        path = check_token_path(xdg_runtime_dir, suffix=f'/bt_u{os.geteuid()}')
        if path:
            return path
    except KeyError:
        pass

    # 4. Check /tmp/bt_u$UID
    path = check_token_path(f'/tmp/bt_u{os.geteuid()}')
    if path:
        return path

    return None


def x509_user_proxy_path():
    """Return the path to the user's X.509 proxy or None if not found"""
    try:
        path = os.environ['X509_USER_PROXY']
    except KeyError:
        path = f'/tmp/x509up_u{os.geteuid()}'

    if Path(path).is_file():
        return path
    return None


def merge_dicts(*dict_args):
    """Merge dictionaries, precedence goes to latter dictionaries"""
    result = {}
    for dictionary in dict_args:
        result.update(dictionary)
    return result


def _keep_files_encrypted(directives, files):
    """Make sure `encrypt_input_files` still lists every file in `files`.

    job_extra_directives from dask config (the image, the chart, a user's
    ~/.config/dask) or from the caller are merged over the computed ones, so an
    override such as `encrypt_input_files: ""` would ship tokens and
    certificates to the workers unencrypted. Keep any extra files the override
    adds, but never drop ours.
    """
    configured = [f.strip() for f in str(directives.get("encrypt_input_files") or "").split(",")
                  if f.strip()]
    wanted = [str(f) for f in files]
    merged = wanted + [f for f in configured if f not in wanted]
    if merged:
        directives["encrypt_input_files"] = ", ".join(merged)
    return directives


def _job_user_directives():
    """HTCondor directives naming the JupyterHub user, if we know who it is"""
    user = os.environ.get("JUPYTERHUB_USER")
    if not user:
        return {}
    # These end up in the submit file, where quotes, "$" (macro expansion) and
    # whitespace would break or alter the job; JupyterHub names here are
    # e-mail addresses, so keep their characters and replace anything else.
    safe = "".join(c if c.isalnum() or c in "._@+-" else "_" for c in user)
    return {
        "+CoffeaCasaUser": f'"{safe}"',
        "batch_name": f"coffea-casa-{safe}",
    }


def check_port_free(port):
    """Raise a RuntimeError that says what to do if `port` is taken here.

    HTCondor workers reach the notebook only through the port its per-user
    route forwards (8786), so a scheduler or TaskVine manager can't move to
    another port the way the dashboard does.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", port))
        except OSError:
            raise RuntimeError(
                f"Port {port} is already in use. HTCondor workers can only reach "
                f"this notebook on port {port}, so only one Dask cluster or "
                "TaskVine manager can run here at a time. Close the one using it "
                "first: the cluster in the Dask sidebar (started automatically "
                "when JupyterLab opens), another CoffeaCasaCluster, or a TaskVine "
                "manager.") from None


class CoffeaCasaJob(HTCondorJob):
    submit_command = "condor_submit -spool"
    config_name = "coffea-casa"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.log_directory:
            # Jobs are spooled (condor_submit -spool): worker stdout/stderr stay
            # in the schedd spool until condor_transfer_data brings them back
            # (CoffeaCasaCluster.fetch_worker_logs). Spooled output can't be
            # streamed, and the remote schedd can't write a user event log into
            # the notebook's home, so drop those dask-jobqueue defaults.
            user_directives = self.job_extra_directives or {}
            if "Log" not in user_directives:
                self.job_header_dict.pop("Log", None)
            for key in ("Stream_Output", "Stream_Error"):
                if key not in user_directives:
                    self.job_header_dict[key] = False


class CoffeaCasaCluster(HTCondorCluster):
    """
    Subclass for launching Dask via HTCondor in CMS facilities.
    """
    job_cls = CoffeaCasaJob
    config_name = "coffea-casa"

    def __init__(self,
                 *,
                 security=None,
                 force_tcp=False,
                 worker_image=None,
                 ship_env="auto",
                 ship_paths=None,
                 scheduler_options=None,
                 scheduler_port=DEFAULT_SCHEDULER_PORT,
                 dashboard_port=DEFAULT_DASHBOARD_PORT,
                 nanny_port=DEFAULT_NANNY_PORT,
                 check_ports=False,
                 **job_kwargs):
        """
        Parameters
        ----------
        security : distributed.Security, optional
            Security object for TLS configuration. If provided, it is used
            for the scheduler/worker/client TLS setup instead of the
            facility default certificates.
        scheduler_options : dict, optional
            Extra options merged into the Dask scheduler configuration
            (takes precedence over the jobqueue config defaults).
        force_tcp : bool, default False
            Force TCP instead of TLS
        worker_image : str, optional
            Docker image for workers
        ship_env : {"auto", True, False}, default "auto"
            Run workers in the notebook kernel's conda environment. With
            "auto", a kernel running in a conda env other than the image's
            base env has that env packed with conda-pack (cached until the
            env changes) and transferred to the workers; editable
            (``pip install -e``) packages are shipped as wheels. False keeps
            the image's env (plus ~/environment.yaml / ~/requirements.txt).
        ship_paths : list of str or Path, optional
            Local files or directories (e.g. ``["foo.py", "myanalysis"]``)
            to transfer to every worker and put on its ``PYTHONPATH``, so
            code imported from them in the notebook (including subpackages,
            ``from myanalysis.sub import mod``) also imports on the workers.
            Relative paths are resolved against the current directory.
        scheduler_port : int, default 8786
            Scheduler port
        dashboard_port : int, default 8785
            Dashboard port
        nanny_port : int, default 8001
            Nanny port
        check_ports : bool, default False
            Also check that the dashboard and nanny ports are free before
            starting. The scheduler port is always checked: workers can't
            reach a scheduler on any other port.
        **job_kwargs
            Additional job configuration. ``n_workers`` defaults to 0
            (no jobs submitted at construction; call ``.scale()``), but an
            explicit value is respected.
        """
        self._force_tcp = force_tcp

        # FIX 1: Sanitize dashboard_address boolean from Labextension
        # The Labextension can inject dashboard_address=True (a boolean) into
        # dask config, which causes format_dashboard_link() to crash with:
        #   AttributeError: 'bool' object has no attribute 'format'
        raw_dashboard_link = dask.config.get("distributed.dashboard.link", None)
        if isinstance(raw_dashboard_link, bool):
            dask.config.set({"distributed.dashboard.link": "http://{host}:{port}/status"})

        # FIX 2: Patch worker TLS config in dask.yaml if it's null
        # Some dask.yaml files have:
        #   distributed.comm.tls.worker.cert: null
        #   distributed.comm.tls.worker.key: null
        # This causes ssl_context=None at worker bind time
        if not force_tcp:
            worker_cert = dask.config.get("distributed.comm.tls.worker.cert", None)
            worker_key = dask.config.get("distributed.comm.tls.worker.key", None)
            if not worker_cert or not worker_key:
                dask.config.set({
                    "distributed.comm.tls.worker.cert": str(CERT_FILE),
                    "distributed.comm.tls.worker.key": str(KEY_FILE if KEY_FILE.is_file() else CERT_FILE),
                })

        # FIX 3: Align dask.config require-encryption with actual TLS state
        # dask.yaml may have require-encryption: true even when force_tcp=True
        # SpecCluster reads this independently and refuses tcp:// connections
        if security is not None:
            _sec = security
        elif CA_FILE.is_file() and CERT_FILE.is_file():
            _sec = security_obj()
        else:
            _sec = None
        will_use_tls = (
            not force_tcp
            and _sec is not None
            and _sec.get_connection_args("scheduler").get("require_encryption", False)
        )
        dask.config.set({"distributed.comm.require-encryption": will_use_tls})

        # FIX 4: Port conflict checks. Without this, a taken scheduler port
        # surfaces as "cannot get address of non-running Server".
        if scheduler_port:
            check_port_free(scheduler_port)
        if check_ports:
            for port in (scheduler_port, dashboard_port, nanny_port):
                if port:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        try:
                            s.bind(("0.0.0.0", port))
                        except OSError:
                            raise RuntimeError(f"Port {port} already in use.")

        job_kwargs = self._modify_job_kwargs(
            job_kwargs,
            security=security,
            force_tcp=force_tcp,
            worker_image=worker_image,
            ship_env=ship_env,
            ship_paths=ship_paths,
            scheduler_options=scheduler_options,
            scheduler_port=scheduler_port,
            dashboard_port=dashboard_port,
            nanny_port=nanny_port,
        )
        # Used by fetch_worker_logs() to find this cluster's jobs and logs
        self._worker_log_directory = job_kwargs.get("log_directory")
        self._coffea_casa_cluster_id = job_kwargs["job_extra_directives"].get(
            "+CoffeaCasaClusterId")

        # By default do not submit any HTCondor jobs at construction time;
        # users are expected to call .scale()/.adapt(). An explicit
        # n_workers=N is respected.
        job_kwargs.setdefault('n_workers', 0)

        super().__init__(**job_kwargs)

    @classmethod
    def _modify_job_kwargs(cls,
                           job_kwargs,
                           *,
                           security=None,
                           force_tcp=False,
                           worker_image=None,
                           ship_env=False,
                           ship_paths=None,
                           scheduler_options=None,
                           scheduler_port=DEFAULT_SCHEDULER_PORT,
                           dashboard_port=DEFAULT_DASHBOARD_PORT,
                           nanny_port=DEFAULT_NANNY_PORT):
        job_config = job_kwargs.copy()
        input_files = []

        # Keep worker stdout/stderr instead of the dask-jobqueue default of
        # /dev/null, so users can see why workers fail to start.
        if job_config.get("log_directory") is None:
            job_config["log_directory"] = (
                dask.config.get(f"jobqueue.{cls.config_name}.log-directory", None)
                or str(DEFAULT_LOG_DIR)
            )

        # A shipped env replaces the image's env on the worker, so the
        # environment.yaml / requirements.txt updates of the base env don't apply.
        shipped_env = prepare_shipped_env(ship_env)
        if shipped_env is None:
            if PIP_REQUIREMENTS.is_file():
                input_files.append(PIP_REQUIREMENTS)
            if CONDA_ENV.is_file():
                input_files.append(CONDA_ENV)

        # If we have a Security object (user-provided, or built from the
        # default facility certs) and are not forcing TCP, use TLS.
        user_security = security is not None
        if user_security:
            sec = security
        elif CA_FILE.is_file() and CERT_FILE.is_file():
            sec = security_obj()
        else:
            sec = None

        if (not force_tcp
                and sec is not None
                and sec.get_connection_args("scheduler").get("require_encryption", False)):
            job_config["protocol"] = "tls://"
            job_config["security"] = sec
            if user_security:
                # Ship the TLS material referenced by the user's Security
                # object so custom certs are transferred to workers too.
                tls_files = {
                    getattr(sec, attr, None)
                    for attr in ("tls_ca_file", "tls_worker_cert", "tls_worker_key")
                }
                input_files += sorted(
                    Path(f) for f in tls_files
                    if isinstance(f, (str, os.PathLike)) and Path(f).is_file()
                )
            else:
                input_files += [CA_FILE, CERT_FILE]
                # Add separate key file if it exists
                if KEY_FILE.is_file() and KEY_FILE != CERT_FILE:
                    input_files.append(KEY_FILE)
        else:
            job_config["protocol"] = "tcp://"

        # Add bearer token if found
        token_file = bearer_token_path()
        if token_file:
            input_files.append(token_file)

        shipped_paths = _resolve_ship_paths(
            ship_paths, input_files + (shipped_env.input_files if shipped_env else []))
        input_files += shipped_paths

        files = ", ".join(str(path) for path in input_files)
        # The env is large and not secret: transfer it, but don't encrypt it
        transfer_files = ", ".join(
            str(path) for path in input_files
            + (shipped_env.input_files if shipped_env else []))

        # Networking settings
        external_ip = external_host()

        scheduler_protocol = job_config["protocol"]
        address_list = [external_ip, str(scheduler_port)]
        external_address_short = ":".join(address_list)
        full_address_list = [scheduler_protocol, external_address_short]
        contact_address = "".join(full_address_list)
        external_ip_string = f'"{contact_address}"'

        dash_port = f":{dashboard_port}"

        # Set dashboard link for Labextension
        # Priority: DASK_DASHBOARD_LINK env > JupyterHub proxy > direct access
        dashboard_link = os.environ.get("DASK_DASHBOARD_LINK")

        if not dashboard_link:
            # Check if running in JupyterHub (has JUPYTERHUB_SERVICE_PREFIX)
            jupyterhub_prefix = os.environ.get("JUPYTERHUB_SERVICE_PREFIX")
            if jupyterhub_prefix:
                # JupyterHub proxy pattern: /user/<username>/proxy/<port>/status
                # JUPYTERHUB_SERVICE_PREFIX typically ends with / (e.g., "/user/name/")
                # Ensure it ends with / before appending
                if not jupyterhub_prefix.endswith('/'):
                    jupyterhub_prefix += '/'
                dashboard_link = f"{jupyterhub_prefix}proxy/{dashboard_port}/status"
            else:
                # Try to construct direct access URL
                external_hostname = os.environ.get("EXTERNAL_HOSTNAME")
                if external_hostname:
                    # Direct access with hostname (no port in URL for https)
                    dashboard_link = f"https://{external_hostname}/status"
                else:
                    # Fall back to pod IP (may not be accessible from browser)
                    dashboard_link = f"http://{external_ip}:{dashboard_port}/status"

        dask.config.set({"distributed.dashboard.link": dashboard_link})
        print(f"Dashboard will be available at: {dashboard_link}")

        # Scheduler settings
        job_config["scheduler_options"] = merge_dicts(
            {
                "port": scheduler_port,
                "dashboard_address": dash_port,
                "protocol": scheduler_protocol.replace("://", ""),
                "contact_address": contact_address,
            },
            scheduler_options
            if scheduler_options is not None
            else job_kwargs.get(
                "scheduler_options",
                dask.config.get(f"jobqueue.{cls.config_name}.scheduler-options", {}),
            ),
        )

        # Check for x509 proxy
        proxy = x509_user_proxy_path()
        use_proxy = proxy is not None

        # Environment for the worker container: the site settings above plus,
        # with a shipped env, its original path so paths into it resolved in
        # the notebook work on the workers too.
        worker_env = worker_passthrough_env()
        if shipped_env and shipped_env.prefix:
            worker_env[PREFIX_ENV_VAR] = str(shipped_env.prefix)
            worker_env["DASK_DISTRIBUTED__WORKER__PRELOAD"] = "coffea_casa.ship_env_preload"

        # Job extra settings (HTCondor ClassAd)
        job_config["job_extra_directives"] = merge_dicts(
            {
                "universe": "docker",
                "docker_image": worker_image or dask.config.get(f"jobqueue.{cls.config_name}.worker-image"),
                # Without this, HTCondor's docker universe treats Executable
                # (dask_jobqueue always generates "/bin/sh") as a file to
                # transfer from the submit host into the job sandbox and
                # exec as "./sh" instead of using the image's own /bin/sh -
                # the container fails immediately with "exec ./sh failed:
                # No such file or directory". Verified against a real
                # HTCondor pool (htcondor/mini).
                "transfer_executable": False,
                "container_service_names": "dask,nanny",
                "dask_container_port": DEFAULT_CONTAINER_PORT,
                "nanny_container_port": DEFAULT_NANNY_PORT,
                "use_x509userproxy": use_proxy,
                "transfer_input_files": transfer_files,
                "encrypt_input_files": files,
                "transfer_output_files": "",
                "when_to_transfer_output": "ON_EXIT",
                "should_transfer_files": "YES",
                "+CoffeaCasaWorkerType": '"dask"',
                "+DaskSchedulerAddress": external_ip_string,
                "+AccountingGroup": '"cms.other.coffea.$ENV(HOSTNAME)"',
                # Tags this cluster's jobs; workers of all users may share one
                # schedd account, so fetch_worker_logs() selects on this.
                "+CoffeaCasaClusterId": f'"{uuid.uuid4().hex}"',
                # Which JupyterHub user owns this worker (#150): every user
                # submits as the same HTCondor Owner (NB_USER), so condor_q
                # can't tell them apart otherwise. batch_name shows up in
                # condor_q's default (batch) view; select with
                # `condor_q -constraint 'CoffeaCasaUser == "<user>"'`.
                **_job_user_directives(),
                **({f"+{ENV_TARBALL_ATTR}": f'"{shipped_env.tarball.name}"'}
                   if shipped_env else {}),
                # The outer double quotes select HTCondor's space-separated
                # environment syntax; quote_environment() doesn't add them.
                **({"environment": '"' + quote_environment(worker_env) + '"'}
                   if worker_env else {}),
                **({f"+{SHIPPED_PATHS_ATTR}":
                    '"' + ",".join(p.name for p in shipped_paths) + '"'}
                   if shipped_paths else {}),
            },
            job_kwargs.get(
                "job_extra_directives",
                dask.config.get(f"jobqueue.{cls.config_name}.job_extra_directives", {}),
            ),
        )
        _keep_files_encrypted(job_config["job_extra_directives"], input_files)

        return job_config

    def fetch_worker_logs(self):
        """Copy stdout/stderr of finished workers back from HTCondor.

        Workers are submitted with ``condor_submit -spool``, so their output
        stays in the schedd spool until it is transferred back. This fetches
        it for this cluster's completed jobs (e.g. workers that exited or
        crashed at startup) into the cluster's ``log_directory`` as
        ``worker-<ClusterId>.<ProcId>.out`` / ``.err``.

        Workers stopped by scale-down/close are removed with ``condor_rm``,
        which discards their spooled output, so only completed jobs are
        covered.

        Returns
        -------
        list of pathlib.Path
            The worker log files in ``log_directory``, newest first.
        """
        log_dir = self._worker_log_directory
        if not log_dir:
            raise RuntimeError("This cluster was created without a log_directory")
        return [p for p in fetch_spooled_logs(self._coffea_casa_cluster_id, log_dir)
                if p.name.startswith("worker-")]


def external_host():
    """Return the host HTCondor workers use to reach this notebook.

    POD_IP if set, else HOST_IP (the per-user hostname the hub routes to this
    pod through Traefik), else this machine's FQDN.
    """
    try:
        return os.environ.get("POD_IP") or os.environ.get("HOST_IP") or socket.getfqdn()
    except Exception:
        print("Warning: Could not determine external IP")
        return "127.0.0.1"


def fetch_spooled_logs(cluster_id, log_dir):
    """Bring back spooled stdout/stderr of the finished jobs tagged `cluster_id`.

    Jobs submitted with ``condor_submit -spool`` keep their output in the
    schedd spool until ``condor_transfer_data``. Returns the ``*worker-*``
    files in `log_dir`, newest first.
    """
    if cluster_id:
        constraint = f"CoffeaCasaClusterId == {cluster_id} && JobStatus == 4"
        result = subprocess.run(
            ["condor_transfer_data", "-constraint", constraint],
            capture_output=True, text=True,
        )
        # Exit status is non-zero when no job matches; only surface real errors
        if result.returncode != 0 and "No jobs" not in result.stderr + result.stdout:
            print(f"condor_transfer_data failed: {result.stderr.strip()}")
    return sorted(
        (p for p in Path(log_dir).glob("*worker-*") if p.is_file()),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )


def worker_passthrough_env():
    """Return the WORKER_ENV_PASSTHROUGH variables set (non-empty) here"""
    return {name: os.environ[name] for name in WORKER_ENV_PASSTHROUGH
            if os.environ.get(name)}


def security_obj():
    """Return the Dask Security object used by CoffeaCasa"""
    ca_file = str(CA_FILE)
    cert_file = str(CERT_FILE)
    key_file = str(KEY_FILE if KEY_FILE.is_file() else CERT_FILE)

    return Security(
        tls_ca_file=ca_file,
        tls_worker_cert=cert_file,
        tls_worker_key=key_file,
        tls_client_cert=cert_file,
        tls_client_key=key_file,
        tls_scheduler_cert=cert_file,
        tls_scheduler_key=key_file,
        require_encryption=True,
    )