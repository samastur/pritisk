# Deployment

Pritisk runs as one process with one SQLite file, behind a reverse proxy. The
image is built by GitHub, and `deploy.sh` starts, upgrades and rolls it back
with Docker Compose.

- [Setting up the server](#setting-up-the-server)
- [Setting up GitHub](#setting-up-github)
- [Releasing](#releasing)
- [Rolling back and restoring](#rolling-back-and-restoring)
- [Backups](#backups)
- [Configuration](#configuration)

## Setting up the server

Do this once, as the user that runs Docker.

1. Make a folder, say `/srv/pritisk`, with an empty `data` folder inside. Copy
   there from `deploy/`:

   | File | As |
   |---|---|
   | `compose.yaml` | `compose.yaml` |
   | `deploy.sh` | `deploy` |
   | `env.example` | `.env`, with mode 600 |

2. Fill in `.env`. Make a secret key with `openssl rand -base64 48`, and leave
   `PRITISK_TAG` empty.
3. Let the container write to `data`:
   - with rootless Docker, uncomment `user: "0:0"` in `compose.yaml`;
   - with ordinary Docker, run `sudo chown 10001:10001 data`.
4. Add the site from `deploy/nginx.conf.example` and get its certificate with
   `sudo certbot --nginx -d pritisk.zen.si`.
5. After the first release is running, create the administrator:

   ```bash
   docker compose exec app python manage.py createsuperuser
   ```

   Then add accounts in the admin, as the
   [user guide](user-guide.md#for-administrators) describes.

The proxy is not optional. It provides HTTPS, without which nobody can sign in,
and it limits how often somebody can try a password. Pritisk counts no failed
attempts itself.

## Setting up GitHub

This lets a pushed tag deploy itself. Without it, you can still run `deploy` on
the server by hand.

1. On the server, make a key with
   `ssh-keygen -t ed25519 -N '' -f pritisk-deploy` and add the public half to
   `~/.ssh/authorized_keys`, tied to the script:

   ```
   command="/srv/pritisk/deploy --ssh",restrict ssh-ed25519 AAAA... github
   ```

   Whoever steals the key can start one of the published releases and nothing
   else.
2. On GitHub, under Settings, Environments, make an environment called
   `production`. Allow it for the branch `main` and for tags `v*`.
3. Give the environment these secrets:

   | Secret | Value |
   |---|---|
   | `DEPLOY_HOST`, `DEPLOY_USER` | Where to connect, and as whom |
   | `DEPLOY_SSH_KEY` | The private half of the key |
   | `DEPLOY_KNOWN_HOSTS` | The output of `ssh-keyscan -t ed25519 <host>` |
   | `DEPLOY_PORT` | Only if SSH does not listen on 22 |

   Then delete the private key from the server.
4. After the first push to `main`, make the `pritisk` package public, so that
   the server can pull it without signing in. The image holds only what is in
   this repository.
5. Under Settings, Rules, let only yourself create tags named `v*`.

## Releasing

1. Change `version` in `pyproject.toml`, run `uv lock` and commit both files.
2. Tag the commit with the same version and push it:

   ```bash
   git tag -a v0.1.0 -m "Pritisk 0.1.0"
   git push origin main v0.1.0
   ```

CI runs all tests, builds the image, starts it on an empty folder to see that
it works, publishes it as `ghcr.io/samastur/pritisk:v0.1.0` and asks the server
to deploy it. A tag that does not match the version is refused. Pushes to
`main` are published too, as `main` and `sha-<commit>`, but never deployed.

To deploy by hand, run `./deploy v0.1.0` on the server.

Each time a release starts, it

1. refuses a database that a newer release has already migrated;
2. takes a snapshot of the database, if another release ran before it;
3. migrates;
4. writes itself down in `releases.json`;
5. serves.

If it is not healthy within 90 seconds, `deploy` puts the snapshot back and
starts the previous release again. Nobody could have used the failed one, so
nothing is lost.

## Rolling back and restoring

```bash
./deploy status                 # the releases that ran, and the snapshots
./deploy v0.1.0                 # go back to a release
./deploy restore <snapshot>     # go back to a snapshot and its release
```

**Going back to a release** keeps the readings. The newer release takes a
snapshot, undoes its own migrations and makes way for the older one. If undoing
them fails, the database is put back and the newer release goes on.

From GitHub, do the same with Actions, CI, Run workflow and the tag.

**Restoring a snapshot** loses everything entered since it was taken.

## Backups

All that matters is in `data`:

```
data/
  db.sqlite3       the database; -wal and -shm belong to it
  releases.json    which release ran, and its migrations
  backups/         snapshots, the newest ten
```

Copy `data/backups` somewhere else, not `db.sqlite3`: a copy made while the app
runs can be broken, but every snapshot is a complete database. Snapshots are
only taken for releases, so take one every night as well, for example with
cron:

```
15 3 * * * cd /srv/pritisk && docker compose exec -T app python manage.py backup --prune
```

The snapshots hold everybody's readings. Keep the copies as safe as the server.

## Configuration

Everything comes from the environment, which Compose reads from `.env`.

| Variable | Needed | Meaning |
|---|---|---|
| `PRITISK_SECRET_KEY` | yes | Long and random. Changing it signs everybody out. |
| `PRITISK_ALLOWED_HOSTS` | yes | The host names to answer to, with commas. |
| `PRITISK_BEHIND_PROXY` | behind a proxy | `1` to believe `X-Forwarded-Proto`. |
| `PRITISK_TAG` | yes | The release to run. `deploy` sets it. |
| `PRITISK_PORT` | no | The port on the server, 8001 by default. |
| `PRITISK_BACKUP_KEEP` | no | How many snapshots to keep, 10 by default. |
| `PRITISK_SESSION_DAYS` | no | How long a browser stays signed in, 180 by default. |
| `PRITISK_DEFAULT_TIME_ZONE` | no | For new accounts, `Europe/Ljubljana` by default. |

`/healthz` answers `ok` when the database does. Errors go to the log, which
`docker compose logs app` shows.
