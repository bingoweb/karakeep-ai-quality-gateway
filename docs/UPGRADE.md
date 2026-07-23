# Upgrade and Rollback

## Upgrading Karakeep

Upgrade Karakeep according to its official instructions. The gateway should not
be rebuilt merely because Karakeep was upgraded.

Afterwards run:

```bash
./scripts/post-update-check.sh
```

The check verifies:

- gateway Compose project independence;
- shared network;
- health endpoint;
- configured model/upstream;
- test suite;
- absence of suspicious persistent changes in the Karakeep release container.

Runtime paths such as `/run`, `/tmp`, and mounted `/data` are expected in
`docker diff`; they are not evidence of an application-layer patch.

## Upgrading the gateway

1. Save the current source and hashes.
2. Pull or unpack the new version.
3. Run all tests before deployment.
4. Rebuild only the gateway:

```bash
sudo docker compose up -d --build --no-deps --force-recreate gateway
```

5. Wait for healthy status.
6. Run the post-update check.
7. Run read-only real-record tag and summary regressions.

## Gateway rollback

```bash
sudo cp --preserve=mode,ownership,timestamps \
  backups/app.py.before-change.TIMESTAMP app.py
sudo docker compose up -d --build --no-deps --force-recreate gateway
```

Then re-run health and tests.

## Automation upgrade

Run unit tests against the candidate script before replacing the installed file:

```bash
python3 -m unittest tests.test_membership -v
sudo cp --preserve=mode,ownership,timestamps \
  /usr/local/sbin/karakeep-list-automation.py \
  backups/karakeep-list-automation.py.before-change.TIMESTAMP
sudo install -m 0755 list-automation/karakeep-list-automation.py \
  /usr/local/sbin/karakeep-list-automation.py
```

If unit files changed, run `systemctl daemon-reload`. If only the script changed,
a daemon reload is unnecessary.

## Automation rollback

```bash
sudo cp --preserve=mode,ownership,timestamps \
  backups/karakeep-list-automation.py.before-change.TIMESTAMP \
  /usr/local/sbin/karakeep-list-automation.py
```

Run the service once and compare list membership before re-enabling normal
operation.
