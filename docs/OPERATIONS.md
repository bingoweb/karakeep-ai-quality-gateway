# Operations

## Daily status

```bash
cd /srv/stacks/karakeep-ai-gateway
sudo docker compose ps
sudo docker compose logs --since 24h --no-color gateway
systemctl is-active karakeep-list-automation.timer
systemctl is-enabled karakeep-list-automation.timer
systemctl show karakeep-list-automation.service -p Result -p ExecMainStatus
```

Avoid printing complete environments because they may contain secrets.

## Expected service states

Gateway:

- container status: running;
- health: healthy;
- restart count: normally 0.

List automation:

- timer: `active (waiting)`;
- oneshot service after completion: `inactive (dead)` is normal;
- `Result=success`;
- `ExecMainStatus=0`.

## Log meanings

- `tagging_validation_success`: a tag result passed local validation.
- `tagging_validation_failed`: a model attempt failed and may be retried; not
  necessarily an operational outage.
- `summary_validation_success`: source, attempt, words, and sentences accepted.
- `ZATEN LİSTEDE`: no write was sent for an existing membership.
- `LİSTEYE EKLENDİ`: a missing membership was added.
- `LİSTE OLUŞTURULDU`: a new manual list was created.
- `ATLANDI`: a safety condition prevented processing.

## Backup discipline

Before changing `app.py` or the automation script:

```bash
stamp=$(date -u +%Y%m%dT%H%M%SZ)
sudo cp --preserve=mode,ownership,timestamps app.py \
  "backups/app.py.before-change.${stamp}"
sha256sum app.py "backups/app.py.before-change.${stamp}"
```

Store rollback commands with the change record.

## Resource monitoring

A large local model can consume most GPU memory. Monitor model and container
health with tools appropriate to the host, such as `ollama ps`, `nvidia-smi`,
and `docker stats`. Do not increase parallelism or context length without
measuring memory headroom.

## Data privacy

Gateway logs should contain validation reasons and tag output, not full source
content. Treat tags and titles as potentially sensitive. Restrict log access and
retention accordingly.
