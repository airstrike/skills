# Running these skills in Claude Code or Codex

The skills in `~/.agents/skills` serve both harnesses. Claude Code reads them through symlinks in `~/.claude/skills/`, and Codex reads `~/.agents/skills/` directly. Where a skill names a mechanism, use your harness's equivalent from this table.

| Need | Claude Code | Codex |
|---|---|---|
| Project instructions | `CLAUDE.md`, which can import `AGENTS.md` | `AGENTS.md` |
| Run a long command without blocking | Bash with `run_in_background`; you are notified when it exits | A background terminal session, or `cmd > log 2>&1 &` with the output read on a later turn |
| Start a builder agent | The Agent tool with a brief | A subagent, where the build has one; otherwise a separate `codex` session in the lane's worktree, started with the brief file |
| Message a running agent | SendMessage | A follow-up to that agent or session; otherwise append to its brief file and say so in the next prompt |
| Resume an agent a usage limit stopped | SendMessage once the limit lifts | Resume the session (`codex resume`) |
| A recurring prompt (sit-rep, now-and-next) | `/loop`, or CronCreate in the session | A Codex automation (`~/.codex/automations/<id>/automation.toml`) |
| Watch for a condition | Monitor | Run the command and read its exit status; never poll in a loop |
| Read another vendor's opinion (Oracle) | `codex exec -s read-only -c model_reasoning_effort=xhigh "<prompt>"` | `claude -p --permission-mode plan "<prompt>"`, or a subagent on another model |
| Show the user a file | SendUserFile, or name the path | Name the path |
| Reload an MCP server | `/reload-plugins` | Start a new session |

## Rules that hold in both

- **Waiting:** no `until`, `while pgrep` or `sleep` polling loops. Run the command and read its exit status.
- **Builds:** never pipe cargo to `grep`, `head` or `tail`; read the full output from a log instead.
- **Git:**
  - never `git restore`, `git clean`, `git checkout -- .`, `reset --hard` or `checkout -f` over uncommitted work;
  - never `--no-verify`.
- **Records:** agents never edit the plan records. The root applies their JSON proposals.

Claude Code enforces some of these with hooks in `~/.claude/settings.json`. In Codex, `~/.codex/hooks.json` enforces only the cargo-pipe rules unless the others are added there.
