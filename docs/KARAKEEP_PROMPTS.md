# Karakeep Prompt Guidance

Karakeep custom prompts are version-sensitive. Preserve a database backup and
record the current prompt text before changing them.

## Goal

The gateway needs the tagging request to contain existing tags so it can see
existing `liste:<category>` values. Karakeep prompt placeholders such as
`$tags`, `$aiTags`, and `$userTags` may be used when supported by your version.

## Suggested tagging prompt

Use this as a starting point, not as an unconditional replacement for every
Karakeep version:

```text
Analyze the source content and suggest useful Turkish tags.

Existing tags: $tags
Existing AI tags: $aiTags
Existing user tags: $userTags

Return only the JSON shape requested by the application. The gateway will
produce exactly one list category, one primary tag, and two complementary
secondary tags. Prefer a relevant existing liste: category when it accurately
fits the source. Create a new category only when the existing categories are
materially inadequate.
```

The literal example `liste:ana-kategori` should not be placed in the active
prompt unless necessary; the gateway filters it as an instructional placeholder,
but avoiding ambiguous examples is clearer.

## Suggested summary prompt

```text
Produce a detailed and factual Turkish summary. Preserve concrete names, dates,
findings, examples, and technical relationships from the source. Do not invent
facts. Return only the response format requested by the application.
```

The gateway overrides short “3–4 sentence” instructions with its own validated
7–10 sentence contract.

## Backup before changing prompts

For SQLite-based installations, stop before using any direct database write.
Create a consistent backup using the method documented for your Karakeep
installation. Record its SHA-256 and a rollback command.

## Verification

After prompt changes:

1. test a small, balanced sample;
2. confirm exactly four external tags;
3. confirm exactly one `liste:` tag;
4. inspect existing-category reuse;
5. confirm no instructional placeholder became a real list;
6. run summary regression;
7. do not mass-regenerate until the sample passes.
