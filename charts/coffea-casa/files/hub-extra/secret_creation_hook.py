import asyncio
import contextlib
import json
import logging
import os, socket

from auth import generate_x509, generate_condor, generate_xcache, generate_servicex

from kubernetes_asyncio import client
from tornado.httpclient import AsyncHTTPClient


def strtobool(value):
    # distutils.util.strtobool was removed in Python 3.12; same semantics.
    value = value.lower()
    if value in ('y', 'yes', 't', 'true', 'on', '1'):
        return True
    if value in ('n', 'no', 'f', 'false', 'off', '0'):
        return False
    raise ValueError(f"invalid truth value {value!r}")

# Unix user inside the singleuser image (NB_USER build arg) and the domain
# used to build HTCondor/ServiceX identities (must match HTCondor UID_DOMAIN).
# Set via `jupyterhub.custom.nbUser` / `jupyterhub.custom.uidDomain`.
nb_user = get_config('custom.nbUser', 'cms-jovyan')
uid_domain = get_config('custom.uidDomain', 'unl.edu')

# Various secret management configurations
c.KubeSpawner.namespace = os.environ.get('POD_NAMESPACE', 'default')
K8S_NAMESPACE = os.environ.get('POD_NAMESPACE', 'default')
condor_secret_name = "condor-token"
#condor_user = 'submituser@submit.condorsub.cmsaf-dev.svc.cluster.local'
condor_user = '%s@%s' % (nb_user, uid_domain)
#issuer = socket.gethostbyname('condor.cmsaf-dev.svc.cluster.local')
# Site settings, overridable via `jupyterhub.custom.*`; the defaults are the
# UNL values these used to be hard-coded to.
# Issuer of the HTCondor token; must match the pool's TRUST_DOMAIN.
issuer = get_config('custom.condorTrustDomain', 'unl.edu')
# Signing key id of the HTCondor token ('POOL' = the pool password secret).
kid = get_config('custom.condorTokenKid', 'POOL')

xcache_secret_name = 'xcache-token'
# Macaroon location of the XCache token.
xcache_location_name = get_config('custom.xcacheLocation', 'T2_US_Nebraska')
xcache_user_name = nb_user

servicex_secret_name = 'servicex-token'
servicex_user = '%s@%s' % (nb_user, uid_domain)
servicex_issuer = get_config('custom.servicexIssuer', 'cmsaf-jh.unl.edu')
servicex_user_name = nb_user
# Base URL of a ServiceX instance with OAuth enabled against the same IdP as
# the hub (e.g. CMS IAM), reachable from the hub, e.g.
# http://<release>-servicex-app:8000. When set, each spawn exchanges the
# user's IdP access token at <url>/bearer-token-exchange for their ServiceX
# token and stores it as `servicex_token` in the user's secret. Unset = off.
servicex_exchange_url = get_config('custom.servicexExchangeUrl', None)

# Hub-minted credentials in each user's secret (condor_token, xcache_token,
# .servicex) expire, and the hub re-mints them for every running server, so a
# token copied out of a server stops working within `tokenLifetimeSeconds`.
#   tokenLifetimeSeconds        HTCondor IDTOKEN and legacy ServiceX token
#                               lifetime; 0 = never expire (old behaviour)
#   xcacheTokenLifetimeSeconds  XCache macaroon lifetime (was 52 weeks)
#   tokenRefreshSeconds         how often running servers get fresh tokens
#   condorTokenScope            authorizations of the HTCondor token; "" = all
#                               of its identity's (old behaviour)
token_lifetime = int(get_config('custom.tokenLifetimeSeconds', 24 * 3600))
xcache_token_lifetime = int(get_config('custom.xcacheTokenLifetimeSeconds', 7 * 24 * 3600)) or 52 * 7 * 24 * 3600
token_refresh_period = int(get_config('custom.tokenRefreshSeconds', 3600))
if token_lifetime and token_refresh_period * 2 > token_lifetime:
    # A server must get a new token well before the old one expires.
    token_refresh_period = max(60, token_lifetime // 4)
condor_token_scope = get_config('custom.condorTokenScope', 'condor:/READ condor:/WRITE')

# Marks the secret of a running server: the refresher only updates these, and
# post_stop_hook removes the mark together with the tokens.
REFRESH_LABEL = 'coffea-casa.io/refresh-tokens'
HUB_MINTED_KEYS = ('condor_token', 'xcache_token', '.servicex')

# Annotate the traefik service with each user's Dask hostnames for
# external-dns.
external_dns = bool(get_config('custom.externalDns', False))
dask_base_domain = os.environ.get('DASK_BASE_DOMAIN', 'coffea.example.edu')
condor_settings = strtobool(os.environ.get('CONDOR_ENABLED', 'True'))
servicex_settings = strtobool(os.environ.get('SERVICEX_ENABLED', 'True'))

set_config_if_not_none(c.KubeSpawner, 'gid', 'singleuser.gid')

##############################################################################
async def hub_minted_tokens(api):
    '''Fresh hub-signed credentials for a user secret (all users share the
    nbUser identity, so they do not depend on the user).'''
    tokens = {'xcache_token': await generate_xcache(
        api, K8S_NAMESPACE, xcache_secret_name, xcache_location_name,
        xcache_user_name, lifetime=xcache_token_lifetime)}
    if condor_settings is True:
        tokens['condor_token'] = await generate_condor(
            api, K8S_NAMESPACE, condor_secret_name, issuer, condor_user, kid,
            lifetime=token_lifetime, scope=condor_token_scope)
    if servicex_settings is True:
        tokens['.servicex'] = await generate_servicex(
            api, K8S_NAMESPACE, servicex_secret_name, servicex_issuer,
            servicex_user, lifetime=token_lifetime)
    return tokens


async def refresh_running_tokens(log=None):
    '''Re-mint the hub-signed tokens in the secret of every running server.
    The secret volume (and the cmsaf-secrets-chown sidecar copy) picks up
    the change without a restart. Returns the number of secrets updated.'''
    log = log or logging.getLogger('JupyterHub')
    # Own client, closed after each round (a bare CoreV1Api() leaks its
    # HTTP session every time).
    async with client.ApiClient() as api_client:
        api = client.CoreV1Api(api_client)
        secrets = await api.list_namespaced_secret(
            K8S_NAMESPACE, label_selector='%s=true' % REFRESH_LABEL)
        if not secrets.items:
            return 0
        tokens = await hub_minted_tokens(api)
        updated = 0
        for item in secrets.items:
            try:
                await api.patch_namespaced_secret(
                    item.metadata.name, K8S_NAMESPACE, {'stringData': tokens})
                updated += 1
            except client.exceptions.ApiException as e:
                log.warning('Could not refresh tokens in secret %s: %s', item.metadata.name, e)
        return updated


async def _token_refresh_loop():
    log = logging.getLogger('JupyterHub')
    while True:
        await asyncio.sleep(token_refresh_period)
        try:
            n = await refresh_running_tokens(log)
            log.info('Refreshed hub-minted tokens in %d user secret(s)', n)
        except Exception:
            # Keep going: the next round may succeed, and tokens stay valid
            # for token_lifetime meanwhile.
            log.exception('Refreshing hub-minted tokens failed')


_token_refresher = None

def ensure_token_refresher():
    '''Start the refresh loop once, on the hub's event loop. Called when this
    file is loaded (inside JupyterHub's async initialize) and again on every
    spawn, in case it could not be started then.'''
    global _token_refresher
    if not token_lifetime:
        return  # tokens never expire: nothing to refresh
    if _token_refresher is not None and not _token_refresher.done():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    _token_refresher = loop.create_task(_token_refresh_loop())

ensure_token_refresher()

##############################################################################
async def exchange_servicex_token(spawner, access_token):
    '''Trade the user's IdP access token for their ServiceX token.

    ServiceX looks the user up by the token's email (userinfo endpoint) and
    creates the account on first use. Returns the token, or None on any
    failure: ServiceX trouble must never block a spawn.
    '''
    url = '%s/bearer-token-exchange' % servicex_exchange_url.rstrip('/')
    try:
        response = await AsyncHTTPClient().fetch(
            url,
            headers={'Authorization': 'Bearer %s' % access_token},
            request_timeout=15,
        )
        data = json.loads(response.body)
    except Exception as e:
        spawner.log.warning('ServiceX token exchange failed for %s: %s',
                            spawner.user.name, e)
        return None
    if data.get('pending'):
        spawner.log.warning('ServiceX account of %s is pending approval; '
                            'no ServiceX token provisioned', spawner.user.name)
        return None
    return data.get('jwt')

##############################################################################
def get_dask_params(username, base_domain):
    params = {}

    euser = escape_username(username)

    # Limitation on length of metadata.name is 63 symbols: https://www.rfc-editor.org/rfc/rfc1123
    limit = 63
    params['name'] = ('dask-%s' % euser)[:limit]

    # Hostnames for dask manager and worker
    # Eg. user-40example-2eedu.dask.coffea.casa
    #     user-40example-2eedu.dask-worker.coffea.casa
    params['sched-hostname']  = '%s.dask.%s'        % (euser, base_domain)
    params['worker-hostname'] = '%s.dask-worker.%s' % (euser, base_domain)

    return params

def escape_username(input_name):
    result = ''
    for character in input_name:
        if character.isalnum():
            result += character
        else:
            result += '-%0x' % ord(character)
    return result

def username_to_secretname(username):
    euser = escape_username(username)
    return 'jupyter-%s' % euser

# JupyterHub user -> CMS store/user (HyperNews) username, for the per-user
# cms-store-user subPath. Set `jupyterhub.custom.cmsUserMap` to replace this
# fallback mapping.
DEFAULT_CMS_USER_MAP = {
    'jthiltges@unl.edu': 'jthiltge',
    'andrew.steven.wightman@cern.ch': 'awightma',
    'john.thiltges@cern.ch': 'jthiltge',
    'sam.albin@unl.edu': 'salbin',
    'samuel.albin@cern.ch': 'salbin',
    'oksana.shadura@cern.ch': 'oshadura',
    'clundstedt@unl.edu': 'clundst',
    'btovar@nd.edu': 'btovarlo',
}
cms_user_map = get_config('custom.cmsUserMap', None)
if cms_user_map is None:
    cms_user_map = DEFAULT_CMS_USER_MAP

def user_to_cmsuser(user):
    '''Map jhub user to CMS store/user (HyperNews) username'''
    return cms_user_map.get(user, None)

async def pre_spawn_hook(spawner):

    ensure_token_refresher()
    api = client.CoreV1Api()
    euser = escape_username(spawner.user.name)

    # Detect if there are tokens for this user - if so, add them as volume mounts.
    #spawner.environment["BEARER_TOKEN_FILE"] = "/etc/cmsaf-secrets/xcache_token"
    #c.KubeSpawner.environment["XCACHE_HOST"] = "red-xcache1.unl.edu"
    #spawner.environment["XRD_PLUGINCONFDIR"] = "/opt/conda/etc/xrootd/client.plugins.d/"
    spawner.environment["LD_LIBRARY_PATH"] = "/opt/conda/lib/"

    ##########################################################################
    # Generate secret
    secret_name = username_to_secretname(spawner.user.name)
    secret = client.V1Secret(
        metadata=client.V1ObjectMeta(
            name=secret_name,
            # running server: refresh its tokens (removed by post_stop_hook)
            labels={REFRESH_LABEL: 'true'},
        ),
        string_data = {}
    )

    ca_key_bytes, ca_cert_bytes, server_bytes, user_bytes = generate_x509()

    # Hub-signed tokens (xcache_token always; condor_token / .servicex if enabled)
    secret.string_data.update(await hub_minted_tokens(api))
    secret.string_data['ca.key'] = ca_key_bytes.decode('utf-8')
    secret.string_data['ca.pem'] = ca_cert_bytes.decode('utf-8')
    secret.string_data['hostcert.pem'] = server_bytes.decode('utf-8')
    secret.string_data['usercert.pem'] = user_bytes.decode('utf-8')


    # Set access token (if available)
    auth_state = await spawner.user.get_auth_state()
    if auth_state:
        # Requires config.Authenticator.enable_auth_state: true
        access_token = auth_state.get('access_token', None)
        if access_token:
            secret.string_data['access_token'] = access_token
            if servicex_exchange_url:
                servicex_token = await exchange_servicex_token(spawner, access_token)
                if servicex_token:
                    secret.string_data['servicex_token'] = servicex_token

    try:
        # Create the secret...
        await api.create_namespaced_secret(K8S_NAMESPACE, secret)
    except client.exceptions.ApiException as e:
        if e.status == 409: # already exists
            # ... but if it's already there, update it
            await api.patch_namespaced_secret(secret_name, K8S_NAMESPACE, secret)
        else:
            raise e
    spawner.log.info('Secret configured for %s' % spawner.user.name)

    ##########################################################################
    # Mount secrets into pod
    #spawner.volume_mounts.extend([{"name": "cmsaf-secrets", "mountPath": "/etc/cmsaf-secrets"}])
    # The spawner state is retained across spawn attempts
    # Remove old volume config if present, preventing duplication (and failure)
    # z2jh >= 4 / KubeSpawner >= 7 configure volumes as a dict keyed by name
    cmsaf_secrets_volume = {"name": "cmsaf-secrets", "secret": {"secretName": secret_name}}
    if isinstance(spawner.volumes, dict):
        spawner.volumes = {k: v for k, v in spawner.volumes.items() if v.get('name', k) != 'cmsaf-secrets'}
        # Add volume for secrets
        spawner.volumes['cmsaf-secrets'] = cmsaf_secrets_volume
    else:
        spawner.volumes = [v for v in spawner.volumes if not v.get('name', None)=='cmsaf-secrets']
        # Add volume for secrets
        spawner.volumes.append(cmsaf_secrets_volume)

    ##########################################################################
    # Create a service to serve the Dask scheduler to the outside world
    dask_params = get_dask_params(spawner.user.name, dask_base_domain)
    service = client.V1Service(
        metadata=client.V1ObjectMeta(
            name=dask_params['name'],
            labels={'app':'dask'},
        ),
        spec=client.V1ServiceSpec(
            selector={"jhub_user": euser},
            ports = [
                client.V1ServicePort(port = 8785, target_port = 8785, name = "dask-dashboard-backup"),
                client.V1ServicePort(port = 8786, target_port = 8786, name = "dask-scheduler"),
                client.V1ServicePort(port = 8787, target_port = 8787, name = "dask-dashboard"),
                client.V1ServicePort(port = 8788, target_port = 8788, name = "dask-worker"),
            ]
        ),
    )

    # Hub role has create/delete, but no update/patch
    with contextlib.suppress(client.exceptions.ApiException):
        # Delete existing service, ignoring absence
        await api.delete_namespaced_service(dask_params['name'], K8S_NAMESPACE)
    # Create service
    await api.create_namespaced_service(K8S_NAMESPACE, service)
    spawner.log.info('Dask service configured for %s' % spawner.user.name)

    ##########################################################################
    # Create Shared Volume Mount
    # Get CMS username (if available, else None)
    cmsuser = user_to_cmsuser(spawner.user.name)
    # Set subPath to limit cms-store access to individual user
    volume_mounts = spawner.volume_mounts
    if isinstance(volume_mounts, dict):
        volume_mounts = volume_mounts.values()
    for mnt in volume_mounts:
        if mnt.get('name') == 'cms-store-user':
            if cmsuser:
                # We have a CMS user. Set the path.
                mnt['subPath'] = cmsuser
            else:
                # Map user to "nobody" directory
                # And make read-only
                mnt['subPath'] = 'nobody'
                mnt['readOnly'] = True
    # Also limit subPath to on extraContainers
    for con in spawner.extra_containers:
        if 'volumeMounts' not in con: continue
        for mnt in con['volumeMounts']:
            if mnt['name'] == 'cms-store-user':
                if cmsuser:
                    mnt['subPath'] = cmsuser
                else:
                    mnt['subPath'] = 'nobody'
                    mnt['readOnly'] = True
    
    spawner.pod_security_context['fsGroupChangePolicy'] = 'OnRootMismatch'

    ##########################################################################
    if external_dns:
        # Add hostname to Traefik for this service
        result = await api.read_namespaced_service('traefik', K8S_NAMESPACE)

        try:
            hostnames = result.metadata.annotations['external-dns.alpha.kubernetes.io/hostname'].split(',')
        except KeyError:
            hostnames = []

        host_update = False
        if dask_params['sched-hostname'] not in hostnames:
            hostnames.append(dask_params['sched-hostname'])
            host_update = True
        if dask_params['worker-hostname'] not in hostnames:
            hostnames.append(dask_params['worker-hostname'])
            host_update = True

        if host_update:
            await api.patch_namespaced_service('traefik', K8S_NAMESPACE,
                body={'metadata': {'annotations':
                         {'external-dns.alpha.kubernetes.io/hostname': ','.join(sorted(hostnames))}}})

    ##########################################################################
    # Create a IngressRequestTCP with TLS routes to find the Dask instances
    api_crd = client.CustomObjectsApi()
    ingress = {'apiVersion': 'traefik.containo.us/v1alpha1',
               'kind': 'IngressRouteTCP',
               'metadata': {'name': dask_params['name']},
               'spec': {'entryPoints': ['dask', 'daskworker'],
                        'routes': [{'match': 'HostSNI(`%s`)' % dask_params['sched-hostname'],
                                    'services': [{'name': dask_params['name'], 'port': 8786}]},
                                   {'match': 'HostSNI(`%s`)' % dask_params['worker-hostname'],
                                    'services': [{'name': dask_params['name'], 'port': 8788}]}],
                        'tls': {'passthrough': True}}}

    with contextlib.suppress(client.exceptions.ApiException):
        await api_crd.delete_namespaced_custom_object(
            'traefik.containo.us', 'v1alpha1',
            K8S_NAMESPACE, 'ingressroutetcps', dask_params['name']
        )
    await api_crd.create_namespaced_custom_object(
            'traefik.containo.us', 'v1alpha1', K8S_NAMESPACE, 'ingressroutetcps',
            ingress)
    spawner.log.info('Ingress configured for %s' % spawner.user.name)

##############################################################################
def modify_pod_hook(spawner, pod):

    dask_params = get_dask_params(spawner.user.name, dask_base_domain)

    # Add host IP to the pod envvars (to scheduler and sidecar)
    for container in range(len(pod.spec.containers)):
        pod.spec.containers[container].env.append(
            client.V1EnvVar("HOST_IP", dask_params['sched-hostname'])
        )
        pod.spec.containers[container].env.append(
            client.V1EnvVar("WORKER_IP", dask_params['worker-hostname'])
        )

    return pod

##############################################################################
async def post_stop_hook(spawner):
    api = client.CoreV1Api()
    api_crd = client.CustomObjectsApi()

    secret_name = username_to_secretname(spawner.user.name)
    dask_params = get_dask_params(spawner.user.name, dask_base_domain)

    with contextlib.suppress(client.exceptions.ApiException):
        #await api.delete_namespaced_secret(secret_name, K8S_NAMESPACE)
        await api.delete_namespaced_service(dask_params['name'], K8S_NAMESPACE)
        await api_crd.delete_namespaced_custom_object(
            'traefik.containo.us', 'v1alpha1',
            K8S_NAMESPACE, 'ingressroutetcps', dask_params['name']
        )

    # Stopped server: no more refreshes, and drop the hub-signed tokens.
    with contextlib.suppress(client.exceptions.ApiException):
        await api.patch_namespaced_secret(secret_name, K8S_NAMESPACE, {
            'metadata': {'labels': {REFRESH_LABEL: None}},
            'data': {key: None for key in HUB_MINTED_KEYS},
        })

c.KubeSpawner.pre_spawn_hook = pre_spawn_hook
c.KubeSpawner.modify_pod_hook = modify_pod_hook
c.KubeSpawner.post_stop_hook = post_stop_hook
