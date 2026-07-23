# Karakeep AI Quality Gateway

[Türkçe README](README.tr.md)

An update-independent, OpenAI-compatible quality gateway for **Karakeep** AI tagging and summarization, plus an idempotent automation that converts AI-generated `liste:<category>` tags into real manual list memberships.

> Community project. Not affiliated with or endorsed by the Karakeep project.

## Why this exists

Karakeep already supports OpenAI-compatible inference providers. This project inserts a small validation layer between Karakeep and an upstream model server so that model output can be constrained, normalized, retried, and transformed without patching Karakeep's release container.

It solves four practical problems:

- structured output can be syntactically valid but semantically weak;
- Turkish lowercasing can corrupt foreign names that contain ASCII `I`;
- a model can create unnecessary near-duplicate list categories;
- a frequent list automation can repeatedly call the list-membership API for bookmarks that are already members.

## Architecture

```text
Karakeep
   │ OpenAI-compatible /v1/chat/completions
   ▼
Karakeep AI Quality Gateway
   ├─ request routing
   ├─ strict internal JSON schemas
   ├─ Turkish-aware normalization
   ├─ semantic validation
   ├─ one corrective retry / constrained category decision
   └─ optional summary-only Gemini fallback
   │
   ▼
OpenAI-compatible upstream (normally Ollama)

Karakeep REST API ◀── systemd list automation
                         ├─ reads liste:<category> AI tags
                         ├─ reuses or creates manual lists
                         └─ skips existing memberships
```

The gateway is a separate Docker Compose project. It does not modify Karakeep's image, database, volumes, or source tree.

## Features

### Tagging quality gate

The model produces an internal object:

```json
{
  "listCategory": "Yazılım Geliştirme",
  "primaryTag": "Karakeep",
  "secondaryTags": ["self hosted", "yer imi yönetimi"]
}
```

The gateway validates and returns Karakeep's expected external contract:

```json
{
  "tags": [
    "liste:yazılım-geliştirme",
    "karakeep",
    "self-hosted",
    "yer-imi-yönetimi"
  ]
}
```

Quality controls include:

- exactly one category, one primary tag, and two secondary tags;
- natural 1–3 word phrases;
- duplicate and near-duplicate rejection;
- generic and incomplete-phrase rejection;
- removal of accidental `liste:` prefixes, hyphens, and underscores from internal output;
- NFC normalization;
- Turkish-aware slugging while preserving ASCII `I` in foreign names such as `OpenAI`, `CTI`, and `Threat Intelligence`;
- extraction of existing `liste:` categories from the Karakeep prompt;
- filtering of instructional placeholders such as `liste:ana-kategori`;
- a constrained second decision that can only choose an existing category or explicitly keep the new category.

### Summary quality gate

The model produces four semantic fields:

- `subject`
- `mainPoint`
- `keyDetail`
- `significance`

The gateway composes them into a natural paragraph and enforces:

- 120–260 words;
- 7–10 sentences;
- field-level word and sentence ranges;
- no Markdown scaffolding;
- no excessive cross-field repetition;
- at most two Qwen attempts;
- optional Gemini fallback only after local validation failures;
- `(QW)` or `(GEM)` as a suffix indicating the successful source.

### Idempotent list automation

The included systemd job:

1. reads successful bookmarks and AI `liste:` tags through the official Karakeep REST API;
2. matches exact normalized manual-list names;
3. refuses to create a manual list when the same name is already a smart list;
4. reads current list membership once per list and caches it;
5. emits `ZATEN LİSTEDE` and skips the `PUT` when the bookmark already belongs to the list;
6. creates or adds only missing resources.

Karakeep's membership endpoint is itself idempotent. The extra read/cache step reduces repeated API traffic and misleading “added” logs when a short timer interval is used.

## Compatibility

The reference implementation was validated against Karakeep API documentation for v0.32.0 and the OpenAI-compatible provider configuration available on 23 July 2026.

- Karakeep provider configuration: <https://docs.karakeep.app/configuration/different-ai-providers/>
- Environment variables: <https://docs.karakeep.app/configuration/environment-variables/>
- REST API: <https://docs.karakeep.app/api/karakeep-api/>

Karakeep is under active development. Run the post-update check after every Karakeep upgrade and review API changes before enabling automation on a new major version.

## Quick start

### Prerequisites

- Docker Engine with the Compose plugin;
- a working Karakeep installation;
- an OpenAI-compatible upstream, normally Ollama;
- a model that supports JSON-schema structured output;
- Python 3.11+ for the list automation;
- systemd if the provided timer is used.

### 1. Clone and configure the gateway

```bash
git clone https://github.com/bingoweb/karakeep-ai-quality-gateway.git
cd karakeep-ai-quality-gateway
cp .env.example .env
```

Edit `.env` and set at minimum:

```dotenv
UPSTREAM_BASE_URL=http://ollama:11434/v1
TEXT_MODEL=qwen3.6:35b-a3b
KARAKEEP_DOCKER_NETWORK=karakeep_default
```

Ensure the external Docker network exists:

```bash
docker network inspect karakeep_default >/dev/null
```

Start the gateway:

```bash
docker compose up -d --build
```

The default Compose file does **not** publish a host port. Run the health check from the container:

```bash
docker compose exec -T gateway python - <<'PY'
import json, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10) as r:
    print(json.loads(r.read()))
PY
```

### 2. Point Karakeep at the gateway

In the Karakeep web service environment, configure:

```dotenv
OPENAI_API_KEY=local-gateway
OPENAI_BASE_URL=http://karakeep-ai-gateway:8000/v1
INFERENCE_TEXT_MODEL=qwen3.6:35b-a3b
```

Recreate only the Karakeep service whose environment changed. Do not patch files inside the release container.

### 3. Configure the Karakeep prompts

See [docs/KARAKEEP_PROMPTS.md](docs/KARAKEEP_PROMPTS.md). The tagging prompt must expose existing tags to the gateway so it can extract existing `liste:` categories.

### 4. Install the optional list automation

Create an API key in **Karakeep → Settings → API Keys**. Store it in a root-only file; never put it in this repository.

```bash
sudo install -d -m 0700 /etc/karakeep-list-automation
sudo sh -c 'umask 077; cat > /etc/karakeep-list-automation/api-key'
# Paste the key, press Enter, then Ctrl-D.
```

Install the script and units:

```bash
sudo install -m 0755 list-automation/karakeep-list-automation.py \
  /usr/local/sbin/karakeep-list-automation.py
sudo install -m 0644 systemd/karakeep-list-automation.service \
  /etc/systemd/system/karakeep-list-automation.service
sudo install -m 0644 systemd/karakeep-list-automation.timer \
  /etc/systemd/system/karakeep-list-automation.timer
sudo systemctl daemon-reload
sudo systemctl enable --now karakeep-list-automation.timer
```

Run once and inspect logs:

```bash
sudo systemctl start karakeep-list-automation.service
sudo journalctl -u karakeep-list-automation.service -n 100 --no-pager
```

## Tests

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_*.py' -v
```

The repository currently contains 24 unit tests covering slugging, category reuse, constrained decisions, normalization, routing, summary contracts, and list-membership idempotency.

## Documentation

- [Installation](docs/INSTALL.md)
- [Configuration reference](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Karakeep prompts](docs/KARAKEEP_PROMPTS.md)
- [Validation and testing](docs/VALIDATION.md)
- [Operations](docs/OPERATIONS.md)
- [Upgrades and rollback](docs/UPGRADE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## Important limitations

- Request routing is tailored to Karakeep-style tagging and summary prompts. Test custom prompts before production use.
- Existing-list reuse is exact after normalization; it is not a semantic taxonomy or synonym engine.
- The gateway does not authenticate clients by itself. Keep it on a trusted private Docker network or add a reverse proxy/authentication layer.
- The list automation can create manual lists. Review its behavior in a test account before enabling the timer.
- Gemini fallback is optional and sends summary source text to Google's API when enabled.
- Image inference is passed through; this package focuses on text tagging and summarization.

## Security

Never commit:

- `.env`;
- Karakeep API keys;
- Gemini or provider API keys;
- database files;
- backup archives;
- Cloudflare tokens;
- real production logs containing personal bookmark data.

See [SECURITY.md](SECURITY.md) for the disclosure process and deployment guidance.

## License

MIT. See [LICENSE](LICENSE).
