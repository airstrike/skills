"""Collect independent answers to one evidence-backed question using three headless agents."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile


def consult(agent, question, output):
    model = {"opus": "claude-opus-5-5", "fable": "claude-fable-5-2"}.get(agent)
    with tempfile.TemporaryDirectory(prefix="icedxdy-oracle-") as workdir:
        if model:
            command = ["claude", "-p", "--model", model, "--no-session-persistence",
                       "--strict-mcp-config", "--tools", "", "--output-format", "json"]
        else:
            command = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--sandbox",
                       "read-only", "--skip-git-repo-check", "--json", "-"]
        proc = subprocess.run(command, input=question, text=True, capture_output=True, cwd=workdir)
    record = {"agent": agent, "exit": proc.returncode}
    if model and proc.stdout.strip():
        payload = json.loads(proc.stdout)
        usage = [key for key, stats in payload.get("modelUsage", {}).items()
                 if stats.get("outputTokens", 0)]
        record.update(requested_model=model, reported_models=usage, answer=payload.get("result", ""),
                      success=not payload.get("is_error") and proc.returncode == 0 and model in usage)
    elif not model:
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        answers = [e["item"]["text"] for e in events if e.get("type") == "item.completed"
                   and e.get("item", {}).get("type") == "agent_message"]
        record.update(answer="\n".join(answers), success=bool(answers) and proc.returncode == 0)
    if not record.get("success"):
        record["error"] = (proc.stderr or proc.stdout)[-2000:]
    (output / f"{agent}.json").write_text(json.dumps(record, indent=2) + "\n")
    return agent, record.get("success", False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--agents", choices=("codex", "opus", "fable"), nargs="+",
                        default=["codex", "opus", "fable"])
    args = parser.parse_args()
    question = args.brief.read_text()
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(len(args.agents)) as pool:
        futures = [pool.submit(consult, a, question, args.out) for a in args.agents]
        results = [f.result() for f in futures]
    for agent, ok in results:
        print(f"{agent}: {'answered' if ok else 'unavailable; see record'}")
    if not all(ok for _, ok in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
