# Skills

Andy's skills for Claude Code and Codex, and the guides they lean on.
Every change to a skill is a commit here, so its history shows what
changed and why.

## Layout

- `skills/<name>/SKILL.md`: one folder per skill, read by both Claude Code
  and Codex. A skill may carry extra files (`references/`, `scripts/`,
  `agents/openai.yaml` for Codex).
- `guides/`: the style guides some skills point to. They're installed to
  `~/.claude/guides` (and `~/.codex/guides`).
- `retired/`: skills no longer in use, kept for reference.

## On this machine

The harness folders point here, so editing a skill means editing this repo:

- `~/.agents/skills/<name>` links to `skills/<name>`.
- `~/.claude/skills/<name>` and `~/.codex/skills/<name>` link to it as well,
  wherever that harness had the skill.
- `~/.claude/guides/<GUIDE>.md` links to `guides/<GUIDE>.md`.

Third-party skills (Cloudflare's, Anthropic's synced ones, Codex's
`.system`) aren't kept here.

## Published

[airstrike.fyi](https://airstrike.fyi) publishes `iced`, `map`, `minimap`,
`handoff`, `goon` and `bro`, plus the five guides, through its installer:

```sh
curl -sL https://airstrike.fyi/install.sh | sh -s all
```

The first commit here is exactly what the site served. The commits after it
show every change since.

## Open

- `crystallize` has two rewrites, made a minute apart: `SKILL.md` (Claude's
  copy, 83 lines) and `SKILL.codex.md` (Codex's, 259 lines). Pick one and
  delete the other.
