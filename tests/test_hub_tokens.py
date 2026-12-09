"""Unit tests for the hub-signed tokens in charts/coffea-casa/files/hub-extra
(auth.py, secret_creation_hook.py): expiry, HTCondor scope, the refresher of
running servers' secrets and the cleanup when a server stops.

They need the hub's stack, which is not a dependency of the coffea_casa
package, so they are skipped unless it is installed, e.g.:

    pip install kubernetes-asyncio pyjwt cryptography pymacaroons pyyaml pytest
"""
import asyncio
import base64
import importlib.util
import pathlib
import sys
import time
import types

import pytest

pytest.importorskip("kubernetes_asyncio")
jwt = pytest.importorskip("jwt")
pytest.importorskip("cryptography")
pymacaroons = pytest.importorskip("pymacaroons")

HUB_EXTRA = (
    pathlib.Path(__file__).resolve().parent.parent
    / "charts" / "coffea-casa" / "files" / "hub-extra"
)

POOL_PASSWORD = b"not-a-real-pool-password"


def _load_auth():
    spec = importlib.util.spec_from_file_location("auth", HUB_EXTRA / "auth.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules["auth"] = module  # secret_creation_hook does `from auth import ...`
    return module


auth = _load_auth()


def _load_hook(custom=None):
    """Execute secret_creation_hook.py like z2jh does, with its config globals."""
    custom = custom or {}

    class _C:
        def __getattr__(self, name):
            value = types.SimpleNamespace()
            setattr(self, name, value)
            return value

    namespace = {
        "__name__": "secret_creation_hook",
        "c": _C(),
        "get_config": lambda key, default=None: custom.get(key.split(".", 1)[1], default),
        "set_config_if_not_none": lambda *a, **k: None,
    }
    code = compile((HUB_EXTRA / "secret_creation_hook.py").read_text(),
                   "secret_creation_hook.py", "exec")
    exec(code, namespace)
    return namespace


def _secret(data):
    return types.SimpleNamespace(data={k: base64.b64encode(v).decode() for k, v in data.items()})


class FakeApiClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True


class FakeCoreV1Api:
    """Just enough of kubernetes_asyncio's CoreV1Api for the hook."""

    def __init__(self, user_secrets=()):
        self.user_secrets = list(user_secrets)
        self.patches = []
        self.label_selectors = []

    async def read_namespaced_secret(self, name, namespace):
        return _secret({"token": POOL_PASSWORD})

    async def list_namespaced_secret(self, namespace, label_selector=None):
        self.label_selectors.append(label_selector)
        items = [types.SimpleNamespace(metadata=types.SimpleNamespace(name=n))
                 for n in self.user_secrets]
        return types.SimpleNamespace(items=items)

    async def patch_namespaced_secret(self, name, namespace, body):
        self.patches.append((name, body))


def _master_key():
    password = auth.simple_scramble(POOL_PASSWORD)
    return auth.derive_master_key(password + password)


def _condor_claims(token):
    return jwt.decode(token, _master_key(), algorithms=["HS256"],
                      options={"verify_aud": False})


# ---------------------------------------------------------------------------
# auth.py
# ---------------------------------------------------------------------------

def test_condor_token_expires_and_is_scoped():
    token = auth.sign_token("u@d", "d", "POOL", _master_key(), lifetime=3600,
                            scope="condor:/READ condor:/WRITE")
    claims = _condor_claims(token)
    assert claims["exp"] - claims["iat"] == 3600
    assert claims["scope"] == "condor:/READ condor:/WRITE"
    assert jwt.get_unverified_header(token)["kid"] == "POOL"


def test_condor_token_without_lifetime_keeps_old_shape():
    claims = _condor_claims(auth.sign_token("u@d", "d", "POOL", _master_key()))
    assert "exp" not in claims and "scope" not in claims


def test_expired_condor_token_is_rejected():
    token = auth.sign_token("u@d", "d", "POOL", _master_key(), lifetime=1)
    time.sleep(2)
    with pytest.raises(jwt.ExpiredSignatureError):
        _condor_claims(token)


def test_xcache_macaroon_expiry_is_utc():
    serialized = asyncio.run(auth.generate_xcache(
        FakeCoreV1Api(), "ns", "xcache-token", "T2_X", "user", lifetime=7 * 86400))
    caveats = [c.caveat_id for c in pymacaroons.Macaroon.deserialize(serialized).caveats]
    before = [c for c in caveats if c.startswith("before:")][0][len("before:"):]
    expires = time.mktime(time.strptime(before, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    assert abs(expires - (time.time() + 7 * 86400)) < 120


# ---------------------------------------------------------------------------
# secret_creation_hook.py
# ---------------------------------------------------------------------------

def test_hook_defaults():
    hook = _load_hook()
    assert hook["token_lifetime"] == 86400
    assert hook["token_refresh_period"] == 3600
    assert hook["condor_token_scope"] == "condor:/READ condor:/WRITE"


def test_refresh_period_is_clamped_below_lifetime():
    hook = _load_hook({"tokenLifetimeSeconds": 3600, "tokenRefreshSeconds": 3600})
    assert hook["token_refresh_period"] == 900


def test_refresher_updates_only_running_servers_secrets(monkeypatch):
    hook = _load_hook({"tokenLifetimeSeconds": 7200})
    api = FakeCoreV1Api(user_secrets=["jupyter-a", "jupyter-b"])
    monkeypatch.setattr(hook["client"], "CoreV1Api", lambda *a: api)
    monkeypatch.setattr(hook["client"], "ApiClient", FakeApiClient)
    assert asyncio.run(hook["refresh_running_tokens"]()) == 2
    assert api.label_selectors == ["coffea-casa.io/refresh-tokens=true"]
    names = [name for name, _ in api.patches]
    assert names == ["jupyter-a", "jupyter-b"]
    tokens = api.patches[0][1]["stringData"]
    assert set(tokens) == {"condor_token", "xcache_token", ".servicex"}
    claims = _condor_claims(tokens["condor_token"])
    assert claims["exp"] - claims["iat"] == 7200
    assert claims["sub"] == "cms-jovyan@unl.edu"


def test_refresher_without_running_servers_does_nothing(monkeypatch):
    hook = _load_hook()
    api = FakeCoreV1Api()
    monkeypatch.setattr(hook["client"], "CoreV1Api", lambda *a: api)
    monkeypatch.setattr(hook["client"], "ApiClient", FakeApiClient)
    assert asyncio.run(hook["refresh_running_tokens"]()) == 0
    assert api.patches == []


def test_no_refresher_when_tokens_never_expire():
    hook = _load_hook({"tokenLifetimeSeconds": 0})

    async def check():
        hook["ensure_token_refresher"]()
        return hook["_token_refresher"]

    assert asyncio.run(check()) is None


def test_refresher_starts_on_running_loop():
    hook = _load_hook()

    async def check():
        hook["ensure_token_refresher"]()
        task = hook["_token_refresher"]
        hook["ensure_token_refresher"]()  # idempotent
        assert hook["_token_refresher"] is task
        task.cancel()
        return task

    assert asyncio.run(check()) is not None


def test_post_stop_hook_drops_label_and_tokens(monkeypatch):
    hook = _load_hook()
    api = FakeCoreV1Api()
    monkeypatch.setattr(hook["client"], "CoreV1Api", lambda *a: api)
    monkeypatch.setattr(hook["client"], "ApiClient", FakeApiClient)

    class FakeCRD:
        async def delete_namespaced_custom_object(self, *a, **k):
            pass

    monkeypatch.setattr(hook["client"], "CustomObjectsApi", lambda *a: FakeCRD())

    async def delete_service(*a, **k):
        pass

    api.delete_namespaced_service = delete_service
    spawner = types.SimpleNamespace(user=types.SimpleNamespace(name="a@b.edu"))
    asyncio.run(hook["post_stop_hook"](spawner))
    name, body = api.patches[-1]
    assert name == "jupyter-a-40b-2eedu"
    assert body["metadata"]["labels"] == {"coffea-casa.io/refresh-tokens": None}
    assert body["data"] == {"condor_token": None, "xcache_token": None, ".servicex": None}
