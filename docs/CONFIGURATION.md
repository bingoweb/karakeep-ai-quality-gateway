# Configuration Reference

## Gateway environment

| Variable | Default | Purpose |
|---|---|---|
| `UPSTREAM_BASE_URL` | `http://ollama:11434/v1` | OpenAI-compatible upstream base URL |
| `TEXT_MODEL` | `qwen3.6:35b-a3b` | Model forced for tag and summary requests |
| `UPSTREAM_TIMEOUT_SECONDS` | `240` | Upstream HTTP timeout |
| `LOG_LEVEL` | `INFO` | Python log level |
| `KARAKEEP_DOCKER_NETWORK` | `karakeep_default` | Existing external Docker network |
| `GEMINI_API_KEY` | empty | Optional summary-only fallback credential |
| `GEMINI_FALLBACK_MODEL` | empty | Optional Gemini model name |

Real secrets belong in `.env`, a Docker secret, or another protected secret
store. `.env` is ignored by Git.

## Karakeep environment

The essential Karakeep-side variables are:

```dotenv
OPENAI_API_KEY=local-gateway
OPENAI_BASE_URL=http://karakeep-ai-gateway:8000/v1
INFERENCE_TEXT_MODEL=qwen3.6:35b-a3b
```

Karakeep requires either an OpenAI or Ollama inference configuration to enable
AI jobs. This integration deliberately uses the OpenAI-compatible route.

Keep `OPENAI_BASE_URL` on the `/v1` base. The gateway itself appends
`/chat/completions` when talking to its upstream.

## Automation environment

The unit file sets:

| Variable | Default |
|---|---|
| `KARAKEEP_API_BASE` | `http://127.0.0.1:3000/api/v1` |
| `KARAKEEP_API_KEY_FILE` | `/etc/karakeep-list-automation/api-key` |
| `KARAKEEP_PAGE_SIZE` | `100` in the script |

Use a systemd drop-in for local overrides:

```bash
sudo systemctl edit karakeep-list-automation.service
```

Example:

```ini
[Service]
Environment=KARAKEEP_API_BASE=https://karakeep.example.com/api/v1
Environment=KARAKEEP_PAGE_SIZE=50
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl restart karakeep-list-automation.timer
```

## Timer interval

The example uses:

```ini
OnBootSec=2min
OnUnitActiveSec=2min
AccuracySec=15s
```

Two minutes is a validated reference, not a universal recommendation. Increase
it for large accounts or remote APIs. The membership cache is per execution;
it does not persist between timer runs.

## Model choice

The package defaults to `qwen3.6:35b-a3b` because the originating deployment
validated it for Turkish tags and summaries. Other models can work if they:

- support the OpenAI-compatible chat endpoint;
- respect strict JSON schemas;
- have enough context for Karakeep source text;
- produce good Turkish.

Changing the model requires running the full validation matrix.

## Gemini fallback

To enable it:

```dotenv
GEMINI_API_KEY=replace-in-private-env
GEMINI_FALLBACK_MODEL=your-supported-gemini-model
```

The fallback is used only for summaries after two locally invalid Qwen outputs.
It is not used for tags. Leaving either variable empty disables it.
