import os
import socket
import sys
import pytest
import warnings
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add parent directory to path to find coffea_casa
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))

try:
    from coffea_casa import (
        CoffeaCasaCluster, 
        CoffeaCasaJob,
        bearer_token_path,
        x509_user_proxy_path,
        security_obj,
    )
except ImportError:
    # Try alternate import if in package structure
    from coffea_casa.coffea_casa import (
        CoffeaCasaCluster, 
        CoffeaCasaJob,
        bearer_token_path,
        x509_user_proxy_path,
        security_obj,
    )

from distributed.security import Security

from coffea_casa.coffea_casa import check_port_free  # the real one, before fixtures patch it


@pytest.fixture(autouse=True)
def suppress_unraisable_warnings():
    warnings.filterwarnings(
        "ignore",
        category=pytest.PytestUnraisableExceptionWarning,
    )


@pytest.fixture(autouse=True)
def no_env_shipping():
    """Don't pack the test runner's conda env (see tests/test_env_pack.py)"""
    with patch("coffea_casa.coffea_casa.prepare_shipped_env", return_value=None):
        yield


@pytest.fixture(autouse=True)
def scheduler_port_free():
    """Don't depend on 8786 being free on the test machine"""
    with patch("coffea_casa.coffea_casa.check_port_free") as check:
        yield check


@pytest.fixture
def dummy_certs(tmp_path):
    """Create dummy CA and host cert files"""
    ca_file = tmp_path / "ca.pem"
    cert_file = tmp_path / "hostcert.pem"
    key_file = tmp_path / "hostkey.pem"
    
    # Combined cert+key bundle
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nfake-ca\n-----END CERTIFICATE-----")
    cert_file.write_text(
        "-----BEGIN RSA PRIVATE KEY-----\nfake-key\n-----END RSA PRIVATE KEY-----\n"
        "-----BEGIN CERTIFICATE-----\nfake-cert\n-----END CERTIFICATE-----"
    )
    key_file.write_text("-----BEGIN RSA PRIVATE KEY-----\nfake-key\n-----END RSA PRIVATE KEY-----")
    
    return ca_file, cert_file, key_file


@pytest.fixture
def mock_environment(monkeypatch, tmp_path):
    """Set up mock environment variables"""
    monkeypatch.setenv("HOST_IP", "127.0.0.1")
    monkeypatch.setenv("POD_IP", "192.168.1.100")
    return tmp_path


@pytest.fixture
def mock_security():
    """Create a mock Security object"""
    mock_sec = MagicMock(spec=Security)
    mock_sec.get_connection_args.return_value = {
        "require_encryption": False,
        "ssl_context": None,
    }
    return mock_sec


# ===== Tests for helper functions =====

def test_bearer_token_path_from_env(monkeypatch, tmp_path):
    """Test bearer token path resolution from BEARER_TOKEN_FILE env var"""
    token_file = tmp_path / "token.txt"
    token_file.write_text("fake-token")
    
    monkeypatch.setenv("BEARER_TOKEN_FILE", str(token_file))
    
    # Mock Path to recognize the token file
    existing_paths = {str(token_file)}
    
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return self.path in existing_paths
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = bearer_token_path()
        assert result == str(token_file)


def test_bearer_token_path_from_cmsaf_secrets(monkeypatch, tmp_path):
    """Test bearer token path resolution from /etc/cmsaf-secrets-chown"""
    expected_path = "/etc/cmsaf-secrets-chown/access_token"
    
    # Clear env vars to force checking cmsaf-secrets
    monkeypatch.delenv("BEARER_TOKEN_FILE", raising=False)
    
    # Create a set of paths that should exist
    existing_paths = {expected_path}
    
    # Mock Path.is_file to return True only for paths in our set
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return self.path in existing_paths
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = bearer_token_path()
        assert result == expected_path


def test_bearer_token_path_from_tmp(monkeypatch, tmp_path):
    """Test bearer token path resolution from /tmp/bt_u$UID"""
    uid = os.geteuid()
    expected_path = f"/tmp/bt_u{uid}"
    
    # Clear env vars to force fallback to /tmp
    monkeypatch.delenv("BEARER_TOKEN_FILE", raising=False)
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    
    # Create a set of paths that should exist
    existing_paths = {expected_path}
    
    # Mock Path.is_file to return True only for paths in our set
    original_path = Path
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return self.path in existing_paths
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = bearer_token_path()
        assert result == expected_path


def test_x509_user_proxy_path_from_env(monkeypatch, tmp_path):
    """Test X.509 proxy path from environment variable"""
    proxy_file = tmp_path / "x509_proxy"
    proxy_file.write_text("fake-proxy")
    
    monkeypatch.setenv("X509_USER_PROXY", str(proxy_file))
    
    # Mock Path to recognize the proxy file
    existing_paths = {str(proxy_file)}
    
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return self.path in existing_paths
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = x509_user_proxy_path()
        assert result == str(proxy_file)


def test_x509_user_proxy_path_default(monkeypatch, tmp_path):
    """Test X.509 proxy path from default location"""
    uid = os.geteuid()
    expected_path = f"/tmp/x509up_u{uid}"
    
    monkeypatch.delenv("X509_USER_PROXY", raising=False)
    
    # Mock Path.is_file to return True for the default proxy path
    existing_paths = {expected_path}
    
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return self.path in existing_paths
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = x509_user_proxy_path()
        assert result == expected_path


def test_x509_user_proxy_path_not_found(monkeypatch):
    """Test X.509 proxy path when file doesn't exist"""
    monkeypatch.delenv("X509_USER_PROXY", raising=False)
    
    # Mock Path.is_file to always return False
    class MockPath:
        def __init__(self, path):
            self.path = str(path)
        
        def is_file(self):
            return False
        
        def __str__(self):
            return self.path
    
    with patch("coffea_casa.coffea_casa.Path", MockPath):
        result = x509_user_proxy_path()
        assert result is None


# ===== Tests for CoffeaCasaCluster initialization =====

def test_dashboard_address_boolean_sanitization(mock_environment):
    """Test that dashboard_address=True from Labextension is sanitized"""
    import dask
    
    # Simulate Labextension injecting a boolean
    dask.config.set({"distributed.dashboard.link": True})
    
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        try:
            CoffeaCasaCluster(worker_image="dummy")
        except:
            pass
        
        # Verify boolean was sanitized
        link = dask.config.get("distributed.dashboard.link")
        assert not isinstance(link, bool), \
            "dashboard.link should be sanitized from bool to string"


def test_force_tcp_clears_require_encryption(mock_environment):
    """Test that force_tcp=True sets require-encryption to False"""
    import dask
    
    dask.config.set({"distributed.comm.require-encryption": True})
    
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        try:
            CoffeaCasaCluster(worker_image="dummy", force_tcp=True)
        except:
            pass
        
        require_enc = dask.config.get("distributed.comm.require-encryption")
        assert require_enc is False, \
            "force_tcp=True should set require-encryption to False"


def test_worker_tls_config_patched_when_null(mock_environment, dummy_certs):
    """Test that null worker.cert/key in dask.config get patched"""
    ca_file, cert_file, key_file = dummy_certs
    import dask
    
    dask.config.set({
        "distributed.comm.require-encryption": True,
        "distributed.comm.tls.worker.cert": None,
        "distributed.comm.tls.worker.key": None,
    })
    
    with patch("coffea_casa.coffea_casa.CA_FILE", ca_file), \
         patch("coffea_casa.coffea_casa.CERT_FILE", cert_file), \
         patch("coffea_casa.coffea_casa.KEY_FILE", key_file), \
         patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        try:
            CoffeaCasaCluster(worker_image="dummy")
        except:
            pass
        
        # Verify worker cert/key were patched
        worker_cert = dask.config.get("distributed.comm.tls.worker.cert")
        worker_key = dask.config.get("distributed.comm.tls.worker.key")
        assert worker_cert is not None, "worker.cert should be patched"
        assert worker_key is not None, "worker.key should be patched"


def test_scheduler_port_is_always_checked(mock_environment, scheduler_port_free):
    """Workers can only reach 8786, so a taken port must fail clearly"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__", return_value=None):
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        CoffeaCasaCluster(worker_image="dummy", scheduler_port=9999)
    scheduler_port_free.assert_called_once_with(9999)


def test_taken_scheduler_port_names_the_sidebar_cluster():
    """The real check, against a port that is in use"""
    with socket.socket() as s:
        s.bind(("0.0.0.0", 0))
        s.listen()
        port = s.getsockname()[1]
        with pytest.raises(RuntimeError, match=f"Port {port} is already in use.*Dask sidebar"):
            check_port_free(port)


def test_port_conflict_check_disabled_by_default(mock_environment):
    """Test that port conflict check is disabled by default"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init, \
         patch("socket.socket") as mock_socket:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        try:
            CoffeaCasaCluster(worker_image="dummy")
        except:
            pass
        
        # Socket should not be called when check_ports=False (default)
        assert not mock_socket.called, \
            "Port check should be disabled by default"


def test_port_conflict_check_when_enabled(mock_environment):
    """Test that port conflict check works when enabled"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        # Should raise if port is in use
        with patch("socket.socket") as mock_socket:
            mock_socket.return_value.__enter__.return_value.bind.side_effect = OSError()
            
            with pytest.raises(RuntimeError, match="Port .* already in use"):
                CoffeaCasaCluster(worker_image="dummy", check_ports=True)


# ===== Tests for job configuration =====

def test_job_extra_directives_contains_required_fields(mock_environment):
    """Test that job_extra_directives contains all required HTCondor fields"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy")
        
        # Get the job kwargs that were passed to parent
        assert mock_init.called
        job_kwargs = mock_init.call_args[1]
        
        directives = job_kwargs.get("job_extra_directives", {})
        
        assert "universe" in directives
        assert directives["universe"] == "docker"
        assert "docker_image" in directives
        assert "container_service_names" in directives
        # Without this, HTCondor's docker universe treats Executable
        # ("/bin/sh", generated by dask_jobqueue) as a file to transfer from
        # the submit host and exec as "./sh" instead of using the image's
        # own shell - every real docker-universe job fails immediately.
        assert directives.get("transfer_executable") is False
        assert directives["container_service_names"] == "dask,nanny"
        assert "+CoffeaCasaWorkerType" in directives
        assert "+DaskSchedulerAddress" in directives
        assert "transfer_input_files" in directives
        assert "encrypt_input_files" in directives


def test_scheduler_address_uses_contact_address(mock_environment):
    """Test that +DaskSchedulerAddress uses the contact address"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy")
        
        job_kwargs = mock_init.call_args[1]
        directives = job_kwargs.get("job_extra_directives", {})
        
        dask_addr = directives.get("+DaskSchedulerAddress", "")
        # Should contain protocol and port
        assert "://" in dask_addr or "tcp" in dask_addr.lower() or "tls" in dask_addr.lower()
        assert "8786" in dask_addr


def test_tls_mode_includes_cert_files(mock_environment, dummy_certs):
    """Test that TLS mode includes cert files in transfer_input_files"""
    ca_file, cert_file, key_file = dummy_certs
    
    with patch("coffea_casa.coffea_casa.CA_FILE", ca_file), \
         patch("coffea_casa.coffea_casa.CERT_FILE", cert_file), \
         patch("coffea_casa.coffea_casa.KEY_FILE", key_file), \
         patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": True}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy")
        
        job_kwargs = mock_init.call_args[1]
        directives = job_kwargs.get("job_extra_directives", {})
        
        transfer_files = directives.get("transfer_input_files", "")
        assert str(ca_file) in transfer_files or "ca.pem" in transfer_files
        assert str(cert_file) in transfer_files or "hostcert.pem" in transfer_files


def test_tcp_mode_excludes_cert_files(mock_environment):
    """Test that TCP mode (force_tcp=True) excludes cert files"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy", force_tcp=True)
        
        job_kwargs = mock_init.call_args[1]
        directives = job_kwargs.get("job_extra_directives", {})
        
        transfer_files = directives.get("transfer_input_files", "")
        # Should not contain cert files
        assert "ca.pem" not in transfer_files
        assert "hostcert.pem" not in transfer_files


def test_scheduler_options_include_protocol(mock_environment):
    """Test that scheduler options include correct protocol"""
    with patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy", force_tcp=True)
        
        job_kwargs = mock_init.call_args[1]
        sched_opts = job_kwargs.get("scheduler_options", {})
        
        assert "protocol" in sched_opts
        assert sched_opts["protocol"] == "tcp"  # force_tcp=True
        assert "contact_address" in sched_opts
        assert "port" in sched_opts
        assert sched_opts["port"] == 8786


def test_x509_proxy_detected(mock_environment, tmp_path):
    """Test that X.509 proxy is detected and use_x509userproxy is set"""
    proxy_file = tmp_path / "x509_proxy"
    proxy_file.write_text("fake-proxy")
    
    with patch("coffea_casa.coffea_casa.x509_user_proxy_path") as mock_proxy, \
         patch("coffea_casa.coffea_casa.security_obj") as mock_sec_obj, \
         patch("coffea_casa.coffea_casa.HTCondorCluster.__init__") as mock_init:
        
        mock_proxy.return_value = str(proxy_file)
        mock_sec_obj.return_value = MagicMock(spec=Security)
        mock_sec_obj.return_value.get_connection_args.return_value = {"require_encryption": False}
        mock_init.return_value = None
        
        cluster = CoffeaCasaCluster(worker_image="dummy")
        
        job_kwargs = mock_init.call_args[1]
        directives = job_kwargs.get("job_extra_directives", {})
        
        assert directives.get("use_x509userproxy") is True

# ===== Tests for worker logs =====

def test_job_keeps_worker_output_without_event_log_or_streaming(tmp_path):
    """Spooled jobs write stdout/stderr to log_directory, no Log/streaming"""
    job = CoffeaCasaJob(
        scheduler="tls://127.0.0.1:8786", name="test",
        cores=1, memory="1GiB", disk="1GiB",
        log_directory=str(tmp_path / "logs"),
    )
    header = job.job_header_dict
    assert header["Output"].endswith(".out")
    assert header["Error"].endswith(".err")
    assert "Log" not in header
    assert header["Stream_Output"] is False
    assert header["Stream_Error"] is False
    assert (tmp_path / "logs").is_dir()


def test_job_respects_user_log_directives(tmp_path):
    """Explicit Log/Stream_* job_extra_directives are not overridden"""
    job = CoffeaCasaJob(
        scheduler="tls://127.0.0.1:8786", name="test",
        cores=1, memory="1GiB", disk="1GiB",
        log_directory=str(tmp_path),
        job_extra_directives={"Log": "/tmp/events.log", "Stream_Output": True},
    )
    assert job.job_header_dict["Log"] == "/tmp/events.log"
    assert job.job_header_dict["Stream_Output"] is True


def test_default_log_directory_and_cluster_id(mock_environment, tmp_path):
    """Worker logs default to ~/dask-worker-logs; jobs carry a cluster id"""
    import dask
    with dask.config.set({"jobqueue.coffea-casa.log-directory": None}), \
         patch("coffea_casa.coffea_casa.DEFAULT_LOG_DIR", tmp_path / "dwl"):
        job_kwargs = CoffeaCasaCluster._modify_job_kwargs({}, force_tcp=True)
    assert job_kwargs["log_directory"] == str(tmp_path / "dwl")
    cluster_id = job_kwargs["job_extra_directives"]["+CoffeaCasaClusterId"]
    assert cluster_id.startswith('"') and len(cluster_id) == 34


def test_explicit_log_directory_wins(mock_environment, tmp_path):
    """log_directory passed by the user is kept"""
    job_kwargs = CoffeaCasaCluster._modify_job_kwargs(
        {"log_directory": str(tmp_path)}, force_tcp=True)
    assert job_kwargs["log_directory"] == str(tmp_path)


def test_fetch_worker_logs_selects_this_cluster(tmp_path):
    """fetch_worker_logs transfers only this cluster's completed jobs"""
    cluster = CoffeaCasaCluster.__new__(CoffeaCasaCluster)
    cluster._worker_log_directory = str(tmp_path)
    cluster._coffea_casa_cluster_id = '"abc123"'
    (tmp_path / "worker-1.0.err").write_text("boom")
    (tmp_path / "unrelated.txt").write_text("x")

    with patch("coffea_casa.coffea_casa.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        files = cluster.fetch_worker_logs()

    args = mock_run.call_args[0][0]
    assert args[:2] == ["condor_transfer_data", "-constraint"]
    assert 'CoffeaCasaClusterId == "abc123"' in args[2]
    assert "JobStatus == 4" in args[2]
    assert files == [tmp_path / "worker-1.0.err"]


# ===== job-extra-directives from the dask config =====

def _directives_with_token(tmp_path, config=None):
    """job_extra_directives with a bearer token present, under `config`"""
    import dask
    token = tmp_path / "access_token"
    token.write_text("t")
    with dask.config.set(config or {}), \
         patch("coffea_casa.coffea_casa.prepare_shipped_env", return_value=None), \
         patch("coffea_casa.coffea_casa.bearer_token_path", return_value=str(token)):
        job_kwargs = CoffeaCasaCluster._modify_job_kwargs({}, force_tcp=True)
    return token, job_kwargs["job_extra_directives"]


def test_default_config_keeps_secret_files_encrypted(mock_environment, tmp_path):
    """The packaged jobqueue config must not blank encrypt_input_files.

    Its job-extra-directives are merged over the computed defaults, so an
    `encrypt_input_files: ""` there silently dropped the encryption request
    for tokens and certificates.
    """
    import dask
    assert "encrypt_input_files" not in dask.config.get(
        "jobqueue.coffea-casa.job-extra-directives")
    token, directives = _directives_with_token(tmp_path)
    assert str(token) in directives["encrypt_input_files"]
    assert str(token) in directives["transfer_input_files"]


def test_accounting_group_overridable_via_config(mock_environment, tmp_path):
    """Sites set their own accounting group via dask config (e.g. the chart)"""
    _, directives = _directives_with_token(tmp_path)
    assert directives["+AccountingGroup"] == '"cms.other.coffea.$ENV(HOSTNAME)"'
    _, directives = _directives_with_token(tmp_path, {
        "jobqueue.coffea-casa.job-extra-directives.+AccountingGroup": '"group_atlas.af"',
    })
    assert directives["+AccountingGroup"] == '"group_atlas.af"'


def test_config_cannot_blank_encrypt_input_files(mock_environment, tmp_path):
    """A stale config (e.g. an old ~/.config/dask copy) must not turn encryption off"""
    token, directives = _directives_with_token(tmp_path, {
        "jobqueue.coffea-casa.job-extra-directives.encrypt_input_files": "",
    })
    assert str(token) in directives["encrypt_input_files"]


def test_config_encrypt_input_files_adds_to_ours(mock_environment, tmp_path):
    """A configured encrypt_input_files keeps its own files on top of ours"""
    token, directives = _directives_with_token(tmp_path, {
        "jobqueue.coffea-casa.job-extra-directives.encrypt_input_files": "/etc/site/extra.pem",
    })
    encrypted = [f.strip() for f in directives["encrypt_input_files"].split(",")]
    assert str(token) in encrypted
    assert "/etc/site/extra.pem" in encrypted
    assert len(encrypted) == len(set(encrypted))


def test_job_kwargs_cannot_blank_encrypt_input_files(mock_environment, tmp_path):
    """job_extra_directives passed by the caller can't drop encryption either"""
    token = tmp_path / "access_token"
    token.write_text("t")
    with patch("coffea_casa.coffea_casa.prepare_shipped_env", return_value=None), \
         patch("coffea_casa.coffea_casa.bearer_token_path", return_value=str(token)):
        job_kwargs = CoffeaCasaCluster._modify_job_kwargs(
            {"job_extra_directives": {"encrypt_input_files": ""}}, force_tcp=True)
    assert str(token) in job_kwargs["job_extra_directives"]["encrypt_input_files"]


def test_jobs_are_tagged_with_jupyterhub_user(mock_environment, tmp_path, monkeypatch):
    """#150: HTCondor jobs say which JupyterHub user they belong to"""
    monkeypatch.setenv("JUPYTERHUB_USER", "jane.doe@cern.ch")
    _, directives = _directives_with_token(tmp_path)
    assert directives["+CoffeaCasaUser"] == '"jane.doe@cern.ch"'
    assert directives["batch_name"] == "coffea-casa-jane.doe@cern.ch"


def test_job_user_tag_is_sanitized(mock_environment, tmp_path, monkeypatch):
    """Quotes, $ and spaces can't leak into the submit file"""
    monkeypatch.setenv("JUPYTERHUB_USER", 'a"b $(x) c')
    _, directives = _directives_with_token(tmp_path)
    assert directives["+CoffeaCasaUser"] == '"a_b___x__c"'
    assert directives["batch_name"] == "coffea-casa-a_b___x__c"


def test_no_job_user_tag_outside_jupyterhub(mock_environment, tmp_path, monkeypatch):
    monkeypatch.delenv("JUPYTERHUB_USER", raising=False)
    _, directives = _directives_with_token(tmp_path)
    assert "+CoffeaCasaUser" not in directives
    assert "batch_name" not in directives
