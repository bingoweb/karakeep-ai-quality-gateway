# Architecture

## Design goals

1. Remain independent from Karakeep releases.
2. Preserve Karakeep's OpenAI-compatible request and response contracts.
3. Use deterministic local validation around probabilistic model output.
4. Limit cost and latency by allowing at most two Qwen calls per operation.
5. Keep external fallback optional and summary-only.
6. Avoid direct database writes.
7. Make all production changes reversible.

## Components

### Gateway

`app.py` exposes:

- `GET /health`
- `POST /v1/chat/completions`

The completion endpoint classifies a request as tagging, summary, or passthrough.
Classification prefers the caller's JSON schema and instruction prefix, not the
article body. This prevents an article that merely contains the word “tag” or
“summary” from being routed incorrectly.

### Upstream

The gateway talks to an OpenAI-compatible `/v1/chat/completions` server. Ollama
is the reference upstream, but another compatible service can be used if it
supports the requested JSON Schema format.

### List automation

The Python script uses the Karakeep REST API with a Bearer API key. It does not
open or modify Karakeep's SQLite database.

## Tag flow

```text
1. Receive Karakeep request
2. Extract existing liste:<category> tags from instruction context
3. Replace requested model with configured TEXT_MODEL
4. Request strict internal tag object
5. Parse and mechanically normalize
6. Validate semantic and structural rules
7a. Invalid -> one full correction attempt
7b. Valid but new category -> constrained category decision
8. Convert to Karakeep tags:string[]
9. Return an OpenAI-compatible response envelope
```

The category-decision schema enumerates only the existing categories plus
`__KEEP_NEW_CATEGORY__`. The model cannot invent a third choice during that
second call.

## Summary flow

```text
1. Receive summary request
2. Request four-field summary object from Qwen
3. Validate fields and combined contract
4. If invalid, perform one correction attempt
5. If both validated outputs fail and Gemini is configured, try Gemini
6. Append (QW) or (GEM) to significance
7. Compose one paragraph and return it in the OpenAI envelope
```

Transport failures do not automatically send data to Gemini. The fallback is
entered only after local validation failures, matching the privacy-first design.

## Update independence

The gateway has its own:

- source directory;
- Dockerfile;
- Compose project;
- image;
- lifecycle;
- tests;
- rollback files.

The only Karakeep-side integration is environment configuration and a shared
Docker network. Updating Karakeep does not overwrite gateway source files.

## Trust boundaries

- Karakeep and gateway share a trusted Docker network.
- Gateway trusts the upstream model endpoint.
- The list automation trusts the root-only Karakeep API key file.
- Enabling Gemini creates an additional external data-processing boundary.
