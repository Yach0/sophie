# Redis persistence

All six application playbooks include `tasks/redis.yml` before changing application
services. Run them with the existing inventory and credentials; this is provisioning
for the existing rootless `containers` account and `redis.service`, not a new Redis
installation. The existing `redis.container` must name the container `redis` and use
`docker.io/redis:8.4`, port 6379 and the image's default `/data/dump.rdb` location.

The persistence drop-in retains the base quadlet's `Exec` command (or the image's
default `redis-server`), appending only RDB settings. Existing authentication,
config-file arguments, image, published ports and default `noeviction` behavior stay
in place. The drop-in resets inherited `Volume=` entries, restores the base
quadlet's volumes except `/data`, and adds the durable `/data` mount. Empty
`Volume=` resets in the base quadlet are respected. Keep volume settings in the
base quadlet; other drop-ins must not change volumes or override this drop-in's
`Exec`. Existing `Mount=` or `PodmanArgs=` settings must not also mount `/data`.
No AOF is enabled. The automatic snapshot policy uses these thresholds:
900 seconds / 1 change, 300 seconds / 10 changes, or 60 seconds / 10000 changes.
Redis loads `/data/dump.rdb` automatically at startup.

Data lives at `/home/containers/.local/share/sophie-redis`, outside Podman's
anonymous-volume lifecycle. All Podman and user-systemd operations run as
`containers`. The directory is initially created by that user; the Redis image's
root entrypoint assigns its container Redis UID through the rootless user namespace.
Later deployments do not reset that mapped ownership. The bind mount uses `:Z` for
a private SELinux label. Do not share this directory with another container.

While the existing container still uses its old `/data` mount, provisioning issues
synchronous `SAVE` and copies `/data/dump.rdb` before restarting Redis, even if a
durable dump remains from a failed rollout. The copy uses a temporary file and
atomically replaces the durable dump only after copying succeeds.
Staging uses no credentials; if configured, the existing `redis_username` and
`redis_password` facts are passed to redis-cli, with the password through
`REDISCLI_AUTH` and sensitive task output suppressed. Snapshot/auth/copy failures
abort before replacing the container. In GitLab, set `STABLE_REDIS_USERNAME` and
`STABLE_REDIS_PASSWORD` without surrounding quotes. The username `default` must be
unmasked because it is shorter than GitLab's masking minimum; keep the password
masked. A failed SAVE may mean an RDB background save
is in progress; wait for it to finish before retrying. The live dataset is not
atomically transferred: quiesce writers during the first rollout to retain writes
between SAVE and restart. Without that, the copied snapshot is the recovery point.

Redis restarts when the persistence drop-in changes or its live mount still needs
replacement (including a retry after a failed replacement). Previously active beta,
stable, REST and scheduler services are started again because their `Requires=redis.service`
dependencies can stop them during that restart. Image rollback and promotion retain
the same data directory and do not roll Redis data back. Once the live container
uses the durable mount, subsequent runs skip SAVE/copy, including when no automatic
snapshot has been created yet. A stopped container on the old mount must be started
before retrying so SAVE can capture its current dataset.

If the Redis container is absent, provisioning skips inspection and SAVE/copy and
recreates the service from the durable dump. Recovery requires a nonempty regular
`dump.rdb`; without one, provisioning aborts before changing the drop-in or service.
The snapshot must be a valid Redis RDB file; Redis validates it when starting.
Podman errors other than container absence still abort. A leftover `dump.rdb.pending`
from an interrupted copy is never used for recovery.

For validation on a disposable host, inspect the generated user unit and check
`CONFIG GET save dir dbfilename appendonly maxmemory-policy`, `INFO persistence`, and
the `/data` mount. Write a temporary key, run `SAVE`, restart `redis.service` (which
replaces its container), then confirm the key remains. Repeat provisioning to check
that the drop-in is unchanged and Redis is not restarted. Also exercise stable-only
deployment with all consumers active.
For retry coverage, interrupt the first rollout after copying but before container
replacement, write another key to the old Redis, and confirm a retry retains it.
Also remove the container after a successful SAVE to durable storage and verify
provisioning recreates it with the saved key. Missing or empty durable snapshots
must block recreation when the container is absent.

## Sophie dashboard

GitLab checks the dashboard and its API contract, then publishes one
`<commit-sha>-dashboard` image. The build job captures the registry digest in
`DASHBOARD_IMAGE`. Staging and production deploy that same immutable image
reference from the build job's dotenv report.

Dashboard deployments use `SSHKEY`, `ANSIBLE_INV` and the rootless Podman
account. The dashboard contacts REST through `API_INTERNAL_URL`, which defaults
to `http://host.containers.internal:8075` in the container. Override it with the
`dashboard_api_internal_url` inventory variable or the CI environment variable
`API_INTERNAL_URL`. Set optional `SENTRY_DSN` and `SENTRY_ENVIRONMENT` per
environment, or use the corresponding `dashboard_sentry_*` inventory variables.
The Telegram username comes from the REST config endpoint.

Configure DNS and an HTTPS virtual host for `sophie-web.orangefox.tech` on the
production host and `sophie-web.staging.orangefox.tech` on the staging host.
Route all paths to the matching dashboard so it can proxy the API and pass
through session cookies. Keep the REST listener on a private interface or
restrict access to it with a firewall.

At the public ingress, replace incoming `X-Forwarded-For` and `X-Real-IP` with
the client IP observed by the ingress. For Caddy directly facing clients, use
this block on each host with its matching hostname:

```caddyfile
sophie-web.orangefox.tech {
    reverse_proxy 127.0.0.1:8076 {
        header_up X-Forwarded-For {remote_host}
        header_up X-Real-IP {remote_host}
    }
}
```

REST accepts forwarded addresses from peers listed in `TRUSTED_PROXIES`. The
template includes IPv4 and IPv6 loopback. If REST sees a container or proxy
address as its immediate peer, add that address or a tightly scoped proxy CIDR
to the inventory's `trusted_proxies` list. Verify the immediate peer address
from each environment before adding it. Trust only proxies that receive traffic
through the ingress with sanitized headers.

Register each domain for its matching Telegram login widget in BotFather.
Verify that `/login` serves the dashboard and `/api/health` reaches Sophie REST.

Set the project-level CI variables to enable rollout:

- `DASHBOARD_STAGING_ENABLED=true` enables automatic deployment to `sstaging`
  once the matching REST deployment and dashboard image build pass.
- `DASHBOARD_PRODUCTION_ENABLED=true` enables the manual production dashboard
  job on the default branch. For API changes, deploy the matching stable REST
  image before running that job.

To roll back the dashboard, rerun the previous successful deploy job or run
`deploy/dashboard.yml` with `DASHBOARD_IMAGE` set to the previous dashboard image
digest and the appropriate inventory limit. The playbook checks the login route after
restarting the service.

Check that the beta deployment has created the `logs` index on `chat.$id`
ascending and `timestamp` descending before rolling out the log pagination
change. REST starts with index creation disabled.

## Discord Rules pilot

Sophie Discord is a dedicated service. It runs with `MODE=discord` and uses
MongoDB and Redis for rules and feature flags. It needs a Discord bot token.
The pilot uses slash commands and needs no privileged Gateway
intents.

Set `DISCORD_IMAGE` to the tagged Sophie runtime image and provide
`DISCORD_TOKEN` in the deployment environment. Run
`ansible-playbook -i "$ANSIBLE_INV" deploy/discord.yml --limit <host>` to install
or update `sophie-discord.service`. The playbook only deploys Discord. It
defaults to the local Sophie MongoDB and Redis services. Set
`DISCORD_MONGO_HOST`, `DISCORD_MONGO_DB`, `DISCORD_REDIS_HOST`,
`DISCORD_REDIS_PORT`, `DISCORD_REDIS_USERNAME`, and `DISCORD_REDIS_PASSWORD`
as needed for the target host.

Enable `discord_rules` with `/op_ff discord_rules true` from a Telegram operator
chat connected to the same database. Members can run `/rules show`. Users
with Manage Server can update rules through `/rules set`. Rules are stored
per Discord guild. Commands are registered globally and can be used in every
server that invites the bot; global command updates may take time to appear.
An existing guild-specific registration from the single-server pilot can shadow
the global commands and must be removed separately through the Discord API.

For development, set `DISCORD_TOKEN` and run
`make dev_discord`. Use `make dev-libs` when testing local STFU changes.
