# Security Policy

## Supported versions

Security fixes are applied to the latest revision of the `main` branch. Until
formal releases are published, older commits are not guaranteed to receive
backports.

## Reporting a vulnerability

Please do not open a public issue containing credentials, private bookmark
content, server addresses, database samples, or a working exploit. Use GitHub's
private vulnerability reporting feature when it is enabled for the repository,
or contact the maintainer privately through the contact method on the GitHub
profile.

Include:

- affected component and commit;
- deployment topology;
- reproduction steps with sanitized data;
- impact;
- suggested mitigation, if known.

## Deployment threat model

The gateway is designed for a trusted, private Docker network. It does not
implement client authentication or rate limiting. Publishing port 8000 to the
internet without an authenticating reverse proxy is unsupported.

The gateway receives the source text Karakeep sends for tagging or
summarization. Anyone who can reach it may be able to cause that text to be
forwarded to the configured upstream model provider.

When Gemini fallback is enabled, summary source text is sent to Google's API.
Administrators must make that privacy decision explicitly and comply with their
own data-processing requirements.

## Secret handling

Never commit or log:

- `.env` files;
- provider API keys;
- Karakeep API keys;
- `NEXTAUTH_SECRET`, `MEILI_MASTER_KEY`, webhook secrets, or Cloudflare tokens;
- production database/queue files;
- unsanitized production logs or bookmark exports.

Use a root-only file for the list automation key:

```bash
sudo install -d -m 0700 /etc/karakeep-list-automation
sudo install -m 0600 /dev/null /etc/karakeep-list-automation/api-key
```

The systemd unit is intentionally hardened with `NoNewPrivileges`,
`PrivateTmp`, `ProtectSystem=strict`, and `ProtectHome=true`.

## Safe update practice

Before changing production code:

1. create a timestamped backup;
2. record SHA-256 values;
3. run unit tests;
4. run read-only real-record tests;
5. deploy only the gateway service;
6. run the post-update check;
7. keep a tested rollback command.

Do not patch the Karakeep release container. Do not use broad cleanup commands
such as `docker system prune -a`, `docker volume prune`, or `apt autoremove` as
part of this project's maintenance process.
