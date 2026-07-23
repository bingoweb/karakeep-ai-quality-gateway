# Installation

## 1. Inventory the current deployment

Record these values before changing anything:

```bash
docker compose -f /path/to/karakeep/docker-compose.yml ps
docker network ls
```

Identify:

- the Karakeep Compose project name;
- the web service/container;
- the Ollama service address;
- the shared Docker network;
- where Karakeep environment variables are defined.

Do not display secret values in support logs.

## 2. Install the gateway files

Clone the repository or extract a release archive:

```bash
sudo install -d -m 0755 /srv/stacks/karakeep-ai-gateway
sudo cp -a . /srv/stacks/karakeep-ai-gateway/
cd /srv/stacks/karakeep-ai-gateway
sudo cp .env.example .env
sudo chmod 0600 .env
```

Edit `.env` with the correct network, model, and upstream URL.

## 3. Join the Karakeep network

The Compose file declares an external network:

```yaml
networks:
  karakeep:
    external: true
    name: ${KARAKEEP_DOCKER_NETWORK:-karakeep_default}
```

Verify it before starting:

```bash
docker network inspect karakeep_default >/dev/null
```

If Karakeep uses another network name, set `KARAKEEP_DOCKER_NETWORK` rather than
creating an unrelated network.

## 4. Start and verify the gateway

```bash
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose exec -T gateway python - <<'PY'
import json, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10) as r:
    body = json.loads(r.read())
print(body)
assert body["status"] == "ok"
PY
```

## 5. Configure Karakeep

Karakeep officially supports OpenAI-compatible providers through
`OPENAI_BASE_URL`. Set the web/worker inference environment to the gateway's
network address:

```dotenv
OPENAI_API_KEY=local-gateway
OPENAI_BASE_URL=http://karakeep-ai-gateway:8000/v1
INFERENCE_TEXT_MODEL=qwen3.6:35b-a3b
```

The exact Compose override structure depends on your Karakeep installation.
Recreate only the service whose environment changed, then verify the effective
non-secret values from inside that service.

## 6. Configure prompts

Apply and review [KARAKEEP_PROMPTS.md](KARAKEEP_PROMPTS.md). Run a read-only test
with a small sample before regenerating any production bookmarks.

## 7. Install list automation

Generate a Karakeep API key in the web UI. Create the protected file:

```bash
sudo install -d -m 0700 /etc/karakeep-list-automation
sudo sh -c 'umask 077; cat > /etc/karakeep-list-automation/api-key'
```

Install components:

```bash
sudo install -m 0755 list-automation/karakeep-list-automation.py \
  /usr/local/sbin/karakeep-list-automation.py
sudo install -m 0644 systemd/karakeep-list-automation.service \
  /etc/systemd/system/karakeep-list-automation.service
sudo install -m 0644 systemd/karakeep-list-automation.timer \
  /etc/systemd/system/karakeep-list-automation.timer
sudo systemctl daemon-reload
```

Edit the service if Karakeep is not reachable at
`http://127.0.0.1:3000/api/v1`.

Run once before enabling the timer:

```bash
sudo systemctl start karakeep-list-automation.service
sudo systemctl show karakeep-list-automation.service \
  -p Result -p ExecMainStatus
sudo journalctl -u karakeep-list-automation.service -n 100 --no-pager
```

Only after the result is understood:

```bash
sudo systemctl enable --now karakeep-list-automation.timer
```

## 8. Production acceptance

Complete the checklist in [VALIDATION.md](VALIDATION.md). Do not perform a mass
retag or direct database write as part of installation.
