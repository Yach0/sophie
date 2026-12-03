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

GitLab checks the dashboard and its API contract, then publishes two dashboard
images from the default branch. The image tags are
`<commit-sha>-dashboard-staging` and `<commit-sha>-dashboard-production`.
Both use the same registry as the bot runtime.

Dashboard deployments use the existing `SSHKEY` and `ANSIBLE_INV` variables
and the rootless Podman account. Set `DASHBOARD_BOT_NAME` separately for the
`dashboard/staging` and `dashboard/production` GitLab environment scopes.
Use the public Telegram username of the bot used by that environment's REST
API, without the leading `@`. GitLab embeds this value at build time.

Configure the dashboard's HTTPS virtual host on the Sophie host before enabling
deployment. For Caddy running with host networking, substitute the actual
dashboard hostname in this example:

```caddyfile
dashboard.example.com {
    handle_path /api/* {
        reverse_proxy 127.0.0.1:8075
    }
    handle {
        reverse_proxy 127.0.0.1:8076
    }
}
```

Register the domain for the matching Telegram login widget in BotFather. Verify
that `/login` serves the dashboard and `/api/health` reaches Sophie REST.

Set the project-level CI variables to enable rollout:

- `DASHBOARD_STAGING_ENABLED=true` enables automatic deployment to `sstaging`
  once the matching REST deployment and dashboard image build pass.
- `DASHBOARD_PRODUCTION_ENABLED=true` enables the manual production dashboard
  job on the default branch. For API changes, deploy the matching stable REST
  image before running that job.

To roll back the dashboard, rerun the previous successful deploy job or run
`deploy/dashboard.yml` with `DASHBOARD_IMAGE` set to the previous dashboard image
and the appropriate inventory limit. The playbook checks the login route after
restarting the service.
