# Session reference: Number3 raw reader digestion and Claude Code auth repair — 2026-05-24

## Number3 reader digestion lane

A first profile-scoped raw reader lane was built for Number3.

Files:

```text
/Users/lee/.hermes/profiles/number3/doc_ingest/reader_pool.py
/Users/lee/.hermes/profiles/number3/doc_ingest/tests/test_reader_pool.py
/Users/lee/.hermes/profiles/number3/reader-queue/pending.jsonl
/Users/lee/.hermes/profiles/number3/obsidian-vault/Document Digests/
/Users/lee/.hermes/profiles/number3/bin/number3-reader-pool
/Users/lee/Library/LaunchAgents/local.number3.reader-pool.plist
```

Tests:

```text
9 passed in 0.02s
```

Runtime proof:

```text
local.number3.reader-pool -> running
local.number3.doc-ingest -> running
http://127.0.0.1:8763/number3/health -> ok
```

Real digestion proof:

```text
source: Uploaded Documents/Dissertation_Working_Document (18).md
reader: qwen36-fast-ascent01
model: qwen36-35b
raw_char_count: 131770
digest_char_count: 7293
digest: Document Digests/Dissertation_Working_Document (18) - digest.md
meta: Document Digests/Dissertation_Working_Document (18) - meta.json
status: done
```

Number3 prompt was patched to search `Document Digests/` before `Uploaded Documents/`, then fall back to the raw full note for detailed passage/revision work.

## Raw reader doctrine from Claude consultation

Claude's recommended standard:

```text
Readers produce evidence/compression.
Hermes agents make decisions.
```

Reader output should be maps, digests, clusters, extracted fields, and cited leads. Reader output should not be final judgment, approvals, deployments, security verdicts, or cross-profile synthesis.

For code, reader artifacts must cite `file:line` and commit/source identity. No citation means orientation-only.

This doctrine has been superseded by the Ascent Capability Lanes doctrine (see parent SKILL.md): the same lanes now serve as capable local cognition beyond pure reading, with the same safety boundary — Ascent lanes produce evidence and work product; Hermes agents decide and verify.

## Claude Code auth repair learned in same session

Claude Code CLI had this mismatch:

```text
claude auth status --text -> showed Claude Max account
claude -p ...             -> 401 Invalid authentication credentials
```

Cause class: stale/expired files under `/Users/lee/.claude` such as `.credentials.json`, legacy `auth.json`, and `.auth.json.new` can make print mode use invalid credentials even while `.auth.json` makes status look healthy.

Safe repair:

```bash
TS=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p /Users/lee/.claude/backups/auth-fix-$TS
for f in /Users/lee/.claude/.credentials.json /Users/lee/.claude/auth.json /Users/lee/.claude/.auth.json.new; do
  [ -f "$f" ] && cp -p "$f" /Users/lee/.claude/backups/auth-fix-$TS/$(basename "$f") && mv "$f" "$f.stale-$TS"
done
HOME=/Users/lee env -u ANTHROPIC_API_KEY -u CLAUDE_CONFIG_DIR claude auth login --email alberthanlee@gmail.com
HOME=/Users/lee env -u ANTHROPIC_API_KEY -u CLAUDE_CONFIG_DIR claude -p 'Reply exactly: CLAUDE_OK' --max-turns 1
```

If the OAuth code is pasted into Discord/chat, treat it as sensitive: submit to the waiting PTY, then scrub the user message and any assistant/tool-progress breadcrumbs that include or reference it.
