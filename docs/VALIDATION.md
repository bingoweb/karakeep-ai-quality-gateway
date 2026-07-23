# Validation

## Unit tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Coverage includes:

- Turkish and foreign-name slugging;
- result normalization without input mutation;
- existing-list extraction and deduplication;
- placeholder filtering;
- constrained category decisions;
- request routing that ignores article-body keywords;
- summary word/sentence contract and source suffix;
- existing and missing list memberships.

## Static checks

```bash
python3 -m py_compile app.py list-automation/karakeep-list-automation.py
bash -n scripts/*.sh
```

## Gateway health

```bash
docker compose ps
docker compose exec -T gateway python - <<'PY'
import json, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10) as r:
    body = json.loads(r.read())
print(body)
assert r.status == 200
assert body["status"] == "ok"
PY
```

## Read-only real-record test

Use a small balanced sample covering, for example:

- historical/academic content;
- cybersecurity/product content;
- Android/Linux content;
- a self-hosted software repository.

Send the **actual worker prompt** to the live gateway but do not write the
returned tags to Karakeep. Record:

- selected category;
- matching existing list;
- whether a new list would be created;
- tag naturalness;
- duplicate/near-duplicate status;
- retries.

## Summary regression

Validate the plain summary before appending the marker:

- 120–260 words;
- 7–10 sentences;
- successful source suffix at the end;
- marker not counted as a separate sentence.

Never modify the summary validator merely to satisfy a test whose assumptions
do not match the actual contract.

## List automation live check

1. Snapshot manual list membership through `GET /lists/:id/bookmarks`.
2. Run the oneshot service once.
3. Expect existing records to log `ZATEN LİSTEDE`.
4. Snapshot again.
5. Compare canonical JSON or hashes.
6. Require no new list, no membership difference, and service result `success`.

## Reference results

The originating deployment passed:

- 18 gateway tests at deployment time;
- 2 list-automation tests;
- 4/4 existing-list matches on real records;
- zero new-list risk in that sample;
- a 129-word, 10-sentence `(QW)` regression;
- zero redundant membership `PUT` calls after the fix.

The public package adds request-routing tests and currently contains 24 tests.
These are reference results, not a guarantee for every model or prompt.
