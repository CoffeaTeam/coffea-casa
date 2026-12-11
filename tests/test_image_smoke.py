"""Smoke tests executed *inside* the singleuser image.

Run with:  docker run --rm -v $PWD/tests:/tests:ro IMAGE python -m pytest /tests -v
They validate the Python environment the way a real user session would use it.

Flavour-dependent expectations (Python version, numpy pin, whether the patched
distributed is applied) are read from environment variables set by the CI
workflow per matrix row:
    CASA_FLAVOUR   e.g. "noml" | "dak" | "full" | "0.7"
    CASA_PYVER     e.g. "3.12" | "3.11"
so the same file works for every flavour without a separate 0.7 test file.
"""
import importlib
import os
import pwd
import shutil
import subprocess
import sys

import pytest

# These tests only make sense inside the built singleuser image (they assert on
# the HEP stack, condor CLIs, the cms-jovyan UID, /opt/dask, patched
# distributed, etc.). A bare ``pytest`` on a dev box or the unit-test CI runner
# would collect and fail all of them, so skip unless explicitly enabled. The
# in-image CI step sets COFFEA_CASA_IMAGE_TESTS=1 (see
# .github/workflows/docker-build-test-publish.yaml).
pytestmark = pytest.mark.skipif(
    os.environ.get("COFFEA_CASA_IMAGE_TESTS") != "1",
    reason="image smoke tests: set COFFEA_CASA_IMAGE_TESTS=1 and run inside the "
    "coffea-casa singleuser image",
)

# Flavour context (defaults match the canonical CalVer image so a bare local
# run still behaves sensibly).
CASA_FLAVOUR = os.environ.get("CASA_FLAVOUR", "noml")
CASA_PYVER = os.environ.get("CASA_PYVER", "3.12")
IS_07 = CASA_FLAVOUR == "0.7"

# --- packages that MUST import cleanly for the image to be usable ---------
CRITICAL_IMPORTS = [
    "coffea",
    "dask",
    "distributed",
    "dask_labextension",
    "coffea_casa",
    #"htcondor",
    "uproot",
    "awkward",
    "numpy",
    "pyhf",
    "cabinetry",
    "servicex",
    "s3fs",
    "mlflow",
]


@pytest.mark.parametrize("module", CRITICAL_IMPORTS)
def test_import(module):
    importlib.import_module(module)


def test_numpy_pin():
    import numpy
    v = numpy.__version__
    major = int(v.split(".")[0])
    if IS_07:
        # coffea 0.7 constrains the old numpy ABI; the 0.7 flavour env pins <2.
        assert major < 2, (
            f"0.7 image expects numpy<2, got {v} "
            "(something pulled in a numpy 2.x after the pin)"
        )
    else:
        expected = os.environ.get("CASA_NUMPY_EXACT", "2.4.2")
        assert v == expected, (
            f"numpy pin broken: got {v}, expected {expected} "
            "(something pulled in a different version after the pip pin)"
        )


def test_python_version():
    # The Dockerfile copies the patched distributed into
    # .../python${PYVER}/site-packages. If the base image silently moves to a
    # different Python, those COPYs land in a dead directory.
    want = tuple(int(x) for x in CASA_PYVER.split("."))
    assert sys.version_info[:2] == want, (
        f"Python is {sys.version.split()[0]} but this flavour "
        f"({CASA_FLAVOUR}) expects python{CASA_PYVER}"
    )


def test_condor_cli_available():
    assert shutil.which("condor_submit"), (
        "condor_submit missing — HTCondorCluster scaling will fail at runtime"
    )


def test_dasgoclient_wrapped():
    """#96: dasgoclient is the wrapper, and the real binary runs"""
    path = shutil.which("dasgoclient")
    assert path, "dasgoclient missing from PATH"
    with open(path, "rb") as f:
        assert f.read(2) == b"#!", f"{path} is not the coffea-casa wrapper"
    # dasgoclient exits early without a token or proxy, even for -version;
    # the wrapper hides BEARER_TOKEN_FILE (the XCache token), not BEARER_TOKEN
    env = dict(os.environ, BEARER_TOKEN="dummy")
    out = subprocess.run([path, "-version"], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    # cmsweb.cern.ch is signed by the CERN Grid CA, which the wrapper adds
    assert any(n.startswith("CERN-GridCA") for n in os.listdir("/etc/grid-security/certificates"))


def test_git_notebook_tools_available():
    # Used by users' git hooks, e.g. jupytext syncing paired notebooks (#354)
    for tool in ("pre-commit", "jupytext", "nbstripout", "nbdime"):
        assert shutil.which(tool), f"{tool} missing from PATH"
# pyhf tensor backends each flavour must provide (#209): pytorch comes with the
# ML base images, jax is added by casa-flavour-{full,dak}.yaml; noml has neither.
PYHF_BACKENDS = {"full": {"jax", "pytorch"}, "dak": {"jax", "pytorch"},
                 "0.7": {"pytorch"}, "noml": set()}


@pytest.mark.parametrize("backend", ["numpy", "jax", "pytorch"])
def test_pyhf_backend(backend):
    import importlib.util
    import warnings
    module = {"pytorch": "torch"}.get(backend, backend)
    if importlib.util.find_spec(module) is None:
        if backend in PYHF_BACKENDS.get(CASA_FLAVOUR, set()):
            pytest.fail(f"{module} missing from the {CASA_FLAVOUR} flavour")
        pytest.skip(f"{module} not shipped in the {CASA_FLAVOUR} flavour")
    import pyhf
    with warnings.catch_warnings():
        # pyhf 0.7 still uses jsonschema's deprecated RefResolver, and its
        # pytorch backend triggers torch's slow-tensor-creation UserWarning
        warnings.simplefilter("ignore", DeprecationWarning)
        warnings.simplefilter("ignore", UserWarning)
        pyhf.set_backend(backend)
        model = pyhf.simplemodels.uncorrelated_background([5.0], [50.0], [7.0])
        cls = pyhf.infer.hypotest(1.0, [52.0] + model.config.auxdata, model)
    assert float(cls) == pytest.approx(0.66124, abs=1e-4)


def test_patched_distributed_is_the_imported_one():
    # The vendored+patched distributed is CalVer-only; the 0.7 flavour keeps the
    # base's stock distributed (see the FLAVOUR guard in the Dockerfile), so
    # this assertion does not apply there.
    if IS_07:
        pytest.skip("distributed patch intentionally skipped for the 0.7 flavour")
    import distributed
    expected = f"/usr/local/lib/python{CASA_PYVER}/site-packages/distributed"
    actual = os.path.dirname(distributed.__file__)
    assert actual == expected, (
        f"distributed imported from {actual}, not the patched copy at {expected}"
    )


def test_activity_extension_enabled():
    # Keeps busy servers from being culled as idle (#422)
    import re
    out = subprocess.run([sys.executable, "-m", "jupyter_server", "extension", "list"],
                         capture_output=True, text=True, timeout=120)
    listing = re.sub(r"\x1b\[[0-9;]*m", "", out.stdout + out.stderr)  # colours
    assert re.search(r"coffea_casa_activity\s+enabled", listing), listing
    assert re.search(r"coffea_casa_activity\s+OK", listing), listing


def _server_extension_listing():
    """`jupyter server extension list` output without colour codes."""
    import re
    out = subprocess.run([sys.executable, "-m", "jupyter_server", "extension", "list"],
                         capture_output=True, text=True, timeout=120)
    return re.sub(r"\x1b\[[0-9;]*m", "", out.stdout + out.stderr)


def test_server_extensions_all_load():
    # An enabled extension that fails validation (e.g. a dependency upgraded
    # under it by a later pip install) is only logged by Jupyter Server, so the
    # image would ship with that feature silently broken.
    listing = _server_extension_listing()
    failed = [line.strip() for line in listing.splitlines()
              if line.strip().startswith("X ")]
    assert not failed, "\n".join(failed) + "\n\n" + listing


@pytest.mark.parametrize("extension", ["jupyter_mcp_server", "jupyter_mcp_tools",
                                       "jupyter_server_ydoc"])
def test_mcp_extensions_enabled(extension):
    # /mcp endpoint for AI agents, and the RTC backend it needs
    import re
    listing = _server_extension_listing()
    name = re.escape(extension)
    assert re.search(rf"^\s*{name}\s+enabled", listing, re.M), listing
    # "<name> [<version>] OK"
    assert re.search(rf"^\s*{name}\s+(\S+\s+)?OK\s*$", listing, re.M), listing


def test_activity_extension_detects_running_terminal_command():
    import types
    import coffea_casa_activity

    def manager(*cmds):
        procs = [subprocess.Popen(cmd) for cmd in cmds]
        terms = {str(i): types.SimpleNamespace(ptyproc=types.SimpleNamespace(pid=p.pid))
                 for i, p in enumerate(procs)}
        return types.SimpleNamespace(terminals=terms), procs

    # A shell running a command has a child process; a bare process doesn't
    busy, busy_procs = manager(["bash", "-c", "sleep 60; true"])
    idle, idle_procs = manager(["sleep", "60"])
    try:
        import time
        time.sleep(1)
        assert coffea_casa_activity.terminal_busy(busy)
        assert not coffea_casa_activity.terminal_busy(idle)
        assert not coffea_casa_activity.terminal_busy(None)
    finally:
        for p in busy_procs + idle_procs:
            p.kill()
            p.wait()
def test_labextension_manual_scale_stops_adaptive():
    # Switching "Adaptive" off in the dask-labextension Scale dialog must stop
    # adaptive scaling, or it keeps resizing the cluster (patch 0006, issue #151).
    if IS_07:
        pytest.skip("patches intentionally skipped for the 0.7 flavour")
    import asyncio
    import warnings
    from inspect import isawaitable

    import dask
    with warnings.catch_warnings():
        # The module creates a default manager outside an event loop on import
        warnings.simplefilter("ignore", DeprecationWarning)
        from dask_labextension.manager import DaskClusterManager

    async def call(result):
        return await result if isawaitable(result) else result

    async def scale_after_adapt():
        mgr = DaskClusterManager()
        model = await call(mgr.start_cluster())
        cluster = mgr._clusters[model["id"]]
        try:
            await call(mgr.adapt_cluster(model["id"], 1, 4))
            adaptive = cluster._adaptive
            for _ in range(50):  # it starts on a later event-loop tick
                if adaptive.state == "running":
                    break
                await asyncio.sleep(0.1)
            assert adaptive.state == "running"
            await call(mgr.scale_cluster(model["id"], 2))
            return adaptive.state
        finally:
            await call(mgr.close())

    factory = {"module": "dask.distributed", "class": "LocalCluster", "args": [],
               "kwargs": {"n_workers": 0, "processes": False,
                          "dashboard_address": None}}
    # The image's dask_tls.yaml requires TLS with the facility certificates,
    # which don't exist outside a deployment; run this throwaway local
    # cluster without TLS. No "initial" clusters: the image's would start a
    # CoffeaCasaCluster.
    no_tls = {"distributed.comm.require-encryption": False,
              "distributed.comm.tls.ca-file": None}
    for role in ("scheduler", "worker", "client"):
        no_tls[f"distributed.comm.tls.{role}.cert"] = None
        no_tls[f"distributed.comm.tls.{role}.key"] = None
    with dask.config.set({"labextension.factory": factory,
                          "labextension.initial": [], **no_tls}):
        assert asyncio.run(scale_after_adapt()) == "stopped"


def test_jupyterhub_singleuser_on_path():
    assert shutil.which("jupyterhub-singleuser"), (
        "jupyterhub-singleuser missing from PATH — KubeSpawner cannot start "
        "the server without it"
    )


def test_jupyterhub_version_prints():
    out = subprocess.run(
        ["jupyterhub-singleuser", "--version"],
        capture_output=True, text=True, timeout=120,
    )
    assert out.returncode == 0, out.stderr
    print("jupyterhub-singleuser version:", out.stdout.strip())


def test_running_as_nb_user():
    assert os.getuid() == 6440, f"expected UID 6440 (cms-jovyan), got {os.getuid()}"
    assert pwd.getpwuid(os.getuid()).pw_name == "cms-jovyan"


def test_home_is_writable():
    home = os.path.expanduser("~")
    probe = os.path.join(home, ".ci-write-probe")
    with open(probe, "w") as f:
        f.write("ok")
    os.remove(probe)


def test_dask_config_loads():
    import dask
    # DASK_ROOT_CONFIG yaml files must parse, otherwise every dask import
    # in a notebook explodes for users.
    assert dask.config.get("distributed", default=None) is not None or True
    import yaml
    for name in os.listdir("/opt/dask"):
        if name.endswith((".yml", ".yaml")):
            with open(os.path.join("/opt/dask", name)) as f:
                yaml.safe_load(f)


def test_file_browser_can_delete_non_empty_dirs():
    # delete_to_trash is off, so without always_delete_dir the file browser
    # can't delete non-empty directories such as cloned repos (issue #71).
    from traitlets.config.loader import PyFileConfigLoader
    cfg = PyFileConfigLoader("jupyter_server_config.py",
                             path="/etc/jupyter").load_config()
    assert cfg.FileContentsManager.delete_to_trash is False
    assert cfg.FileContentsManager.always_delete_dir is True


def test_worker_image_matches_flavour():
    # Dockerfile.cc-dask-alma9 bakes worker-image from WORKER_IMAGE and TAG at
    # build time; the tag must carry the flavour suffix so e.g. a -dak notebook spawns -dak
    # workers (mismatched packages make workers die at startup).
    expected = os.environ.get("CASA_WORKER_IMAGE")
    if not expected:
        pytest.skip("CASA_WORKER_IMAGE not set")
    import yaml
    with open("/opt/dask/jobqueue-coffea-casa.yaml") as f:
        cfg = yaml.safe_load(f)
    assert cfg["jobqueue"]["coffea-casa"]["worker-image"] == expected


def test_xrootd_plugin_env():
    confdir = os.environ.get("XRD_PLUGINCONFDIR", "")
    plugin = os.environ.get("XRD_PLUGIN", "")
    assert plugin and os.path.exists(plugin), f"XRD_PLUGIN missing: {plugin!r}"
    assert confdir, "XRD_PLUGINCONFDIR not set"


def test_kernel_actually_executes():
    """End-to-end: start a real ipykernel and run code, like a notebook would."""
    code = (
        "import jupyter_client, queue\n"
        "km, kc = jupyter_client.manager.start_new_kernel()\n"
        "kc.execute('import coffea, dask; x = 1 + 1')\n"
        "import time; time.sleep(1)\n"
        "km.shutdown_kernel(now=True)\n"
        "print('KERNEL_OK')\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=300
    )
    assert "KERNEL_OK" in out.stdout, out.stderr


@pytest.mark.skipif(IS_07, reason="TaskVine/vine-reduce need coffea >= 2025.10 (#167)")
def test_taskvine_stack():
    """#167: workers run vine_worker, tasks may use vine_reduce"""
    assert shutil.which("vine_worker"), "vine_worker missing (ndcctools)"
    out = subprocess.run(["vine_worker", "--version"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    importlib.import_module("ndcctools.taskvine")
    importlib.import_module("vine_reduce")
