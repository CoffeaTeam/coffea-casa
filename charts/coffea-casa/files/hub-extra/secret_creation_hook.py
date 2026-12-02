import contextlib
import json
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
# WIP (#224): give each JupyterHub user their own HTCondor identity,
# <escaped user>@<condorUserDomain>, instead of the shared condor_user. Unset
# = shared identity (current behaviour). Needs USER_IS_THE_NEW_OWNER = true on
# the schedd, and the domain must differ from UID_DOMAIN so HTCondor doesn't
# try to map the identity to a local Unix account: jobs then run with Owner
# "nobody" and only their User can condor_rm/condor_hold them.
condor_user_domain = get_config('custom.condorUserDomain', None)
if condor_user_domain is not None and condor_user_domain == uid_domain:
    raise ValueError(
        'custom.condorUserDomain must differ from custom.uidDomain (%s)' % uid_domain)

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

# Annotate the traefik service with each user's Dask hostnames for
# external-dns.
external_dns = bool(get_config('custom.externalDns', False))
dask_base_domain = os.environ.get('DASK_BASE_DOMAIN', 'coffea.example.edu')
condor_settings = strtobool(os.environ.get('CONDOR_ENABLED', 'True'))
servicex_settings = strtobool(os.environ.get('SERVICEX_ENABLED', 'True'))

set_config_if_not_none(c.KubeSpawner, 'gid', 'singleuser.gid')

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

def condor_identity(username):
    '''HTCondor identity (token subject) for a JupyterHub user'''
    if condor_user_domain is None:
        return condor_user
    return '%s@%s' % (escape_username(username), condor_user_domain)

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
            name=secret_name
        ),
        string_data = {}
    )

    ca_key_bytes, ca_cert_bytes, server_bytes, user_bytes = generate_x509()
    xcache_token = await generate_xcache(api, K8S_NAMESPACE, xcache_secret_name, xcache_location_name, xcache_user_name)

    # Required fields
    secret.string_data['xcache_token'] = xcache_token
    secret.string_data['ca.key'] = ca_key_bytes.decode('utf-8')
    secret.string_data['ca.pem'] = ca_cert_bytes.decode('utf-8')
    secret.string_data['hostcert.pem'] = server_bytes.decode('utf-8')
    secret.string_data['usercert.pem'] = user_bytes.decode('utf-8')

    # Optional fields
    if condor_settings is True:
        secret.string_data['condor_token'] = await generate_condor(
            api, K8S_NAMESPACE, condor_secret_name, issuer,
            condor_identity(spawner.user.name), kid)
    if servicex_settings is True:
        secret.string_data['.servicex'] = await generate_servicex(api, K8S_NAMESPACE, servicex_secret_name, servicex_issuer, servicex_user)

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

c.KubeSpawner.pre_spawn_hook = pre_spawn_hook
c.KubeSpawner.modify_pod_hook = modify_pod_hook
c.KubeSpawner.post_stop_hook = post_stop_hook
