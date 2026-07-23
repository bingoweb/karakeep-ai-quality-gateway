# Troubleshooting

## Karakeep skips inference

Check that Karakeep has an inference provider configured and that the web/worker
service was recreated after environment changes. For the gateway route,
`OPENAI_API_KEY` must be non-empty and `OPENAI_BASE_URL` must point to the
network-reachable gateway `/v1` base.

## Gateway is unreachable

- Verify both services share the same Docker network.
- Do not use `localhost` from one container to reach another.
- Resolve `karakeep-ai-gateway` from inside the Karakeep container.
- Confirm the gateway container is healthy.

## Upstream connection errors

Check `UPSTREAM_BASE_URL`. From inside the gateway, the Ollama service is
normally `http://ollama:11434/v1`, not the host's loopback address.

## HTTP 422 from the gateway

A 422 means both permitted model attempts failed local validation. Inspect the
sanitized `details` list. Common causes:

- too many words in a tag;
- duplicate/near-duplicate fields;
- generic tags;
- invalid JSON;
- summary below 120 words or outside 7–10 sentences;
- model that does not reliably support JSON Schema.

Do not loosen validation globally until the failure is reproduced and the rule
is shown to reject a valid result.

## Unexpected new lists

- Confirm existing manual categories appear as `liste:` tags in the worker
  prompt.
- Check custom prompt placeholder expansion.
- Verify category spelling and normalization.
- Remember that reuse is exact after normalization, not semantic synonym
  matching.
- Temporarily disable the timer while investigating.

## Repeated `LİSTEYE EKLENDİ` logs

The installed automation may predate the membership cache. Run unit tests and
verify the installed script contains `get_list_bookmark_ids` and prints
`ZATEN LİSTEDE` for existing members.

## Timer appears stuck

Use timeout and disable pagers:

```bash
SYSTEMD_PAGER=cat timeout 10s systemctl --no-pager show \
  karakeep-list-automation.timer
```

The oneshot service being `inactive/dead` after a successful run is expected.
Check `Result` and `ExecMainStatus`.

## `docker diff` reports many files

S6-based containers create runtime state under `/run`; browser and application
work can create `/tmp` files; `/data` is normally a mount. Filter those paths
before declaring the release layer patched. Any unexpected change under `/app`
or another persistent image path deserves investigation.

## Gemini fallback does not run

It requires both `GEMINI_API_KEY` and `GEMINI_FALLBACK_MODEL`. By design it is
not used for tag failures and is not used solely because the Qwen transport is
unreachable.
