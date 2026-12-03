"""One-shot, checkpointed monitor/sprinter campaign. Run from the icedxdy worktree."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from uuid import UUID


SCRIPT = Path(__file__).resolve()
SKILL = SCRIPT.parent.parent
DEFAULT_LANES = ("sprinter_one", "sprinter_two", "sprinter_three")
FIDELITY = Path("plan/fidelity")
CONTROL = FIDELITY / "control"
BOARD = FIDELITY / "clipboard.md"
ROW = re.compile(r"^\| (\w+) \| (in|deferred|out) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \|$", re.M)
# Pages whose examples depend on user input, focus, navigation or scrolling.
LIVE = frozenset("""
    accordion alert_dialog attachment avatar badge breadcrumb bubble button button_group calendar
    carousel checkbox code_block collapsible combobox command context_menu data_table date_picker
    dialog drawer dropdown_menu field hover_card input input_group input_otp item kbd label menubar
    message native_select navigation_menu pagination popover progress questionnaire radio_group
    resizable scroll_area scroller select sheet sidebar slider sonner switch table tabs textarea
    toggle toggle_group tooltip trace
""".split())


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temp.write_text(content)
    os.replace(temp, path)


def save(path, obj):
    write(path, json.dumps(obj, indent=2) + "\n")


def load(path):
    return json.loads(path.read_text())


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            try:
                yield True
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)


def rows():
    return {m[1]: m.groups() for m in ROW.finditer(BOARD.read_text())}


def log(msg):
    print(f"{now()} {msg}", flush=True)
    with (CONTROL / "events.log").open("a") as f:
        print(f"{now()} {msg}", file=f)


def row(component, **changes):
    # Caller holds the clipboard writer lease. Replace only this row.
    fields = ("component", "scope", "status", "owner", "baseline", "latest", "report", "revision")
    doc = BOARD.read_text()
    found = next(m for m in ROW.finditer(doc) if m[1] == component)
    values = dict(zip(fields, found.groups()))
    values.update(changes)
    updated = "| " + " | ".join(values[key] for key in fields) + " |"
    write(BOARD, doc[:found.start()] + updated + doc[found.end():])


def journal(heading, text):
    doc = BOARD.read_text()
    if f"\n### {heading}\n" not in doc:
        write(BOARD, doc + f"\n### {heading}\n\n{text.strip()}\n")


def head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def status_path(lane):
    return CONTROL / f"{lane}.json"


def roster():
    runtime = load(CONTROL / "runtime.json")
    lanes = runtime.get("lanes", list(DEFAULT_LANES))
    if not isinstance(lanes, list) or not lanes or not all(
        isinstance(lane, str) and re.fullmatch(r"sprinter_[a-z0-9]+", lane) for lane in lanes
    ) or len(set(lanes)) != len(lanes):
        raise ValueError("runtime.json lanes must be distinct sprinter_<name> identifiers")
    omitted = {p.stem for p in CONTROL.glob("sprinter_*.json")} - set(lanes)
    if omitted:
        raise ValueError(f"Roster omits existing lane checkpoints: {sorted(omitted)}")
    return lanes


def preflight():
    entries = rows()
    if not entries or "chart" not in entries or entries["chart"][1:3] == ("in", "pending"):
        raise ValueError("Missing registered board or Chart deferral")
    for exe in ("codex", "claude", "cargo", "git"):
        if not shutil.which(exe):
            raise ValueError(f"Missing {exe}")
    for name in ("native.py", "native.rs", "web.py", "oracle.py"):
        if not (SCRIPT.parent / name).is_file():
            raise ValueError(f"Missing {name}")
    if load(CONTROL / "runtime.json")["sandbox"] not in ("workspace-write", "danger-full-access"):
        raise ValueError("Set runtime.json to the allowed project execution environment")
    lanes = roster()
    if all((CONTROL / f"{lane}.ready").exists() or status_path(lane).exists() for lane in lanes):
        reservations(lanes)
    print(f"{len(entries)} registered rows, {len(lanes)} sprinters, skills and CLIs present, revision {head()}", flush=True)


def run_job(directory):
    # Job processes survive supervisor restarts. The independent lease excludes duplicates.
    with lock(directory / "lock") as acquired:
        if not acquired or (directory / "result.json").exists():
            return
        request = load(directory / "request.json")
        save(directory / "pid.json", {"pid": os.getpid(), "started": now()})
        last = (directory / "answer.txt").resolve()
        memory = directory.parent / "sprinter-session"
        persistent = request.get("retain_owner", False)
        if persistent and memory.exists():
            session = str(UUID(memory.read_text().strip()))
            cmd = ["codex", "exec", "--sandbox", request["sandbox"], "resume", "--json", "-o", str(last), session, "-"]
        else:
            cmd = ["codex", "exec", "--json", "--sandbox", request["sandbox"], "-C", str(Path.cwd()), "-o", str(last)]
            if not persistent:
                cmd.append("--ephemeral")
            cmd.append("-")
        # Existing job requests predate the per-role effort field.
        effort = request.get("effort") or ("high" if directory.name.startswith(("baseline-", "improve-")) else "medium")
        cmd[2:2] = ["-c", "model_reasoning_effort=" + effort]
        with (directory / "events.jsonl").open("w") as stdout, (directory / "stderr.log").open("w") as stderr:
            proc = subprocess.run(cmd, input=request["prompt"], text=True, stdout=stdout, stderr=stderr)
        if persistent and not memory.exists():
            with (directory / "events.jsonl").open() as log_file:
                for line in log_file:
                    try:
                        event = json.loads(line)
                        if event.get("type") == "thread.started":
                            write(memory, str(UUID(event["thread_id"])))
                            break
                    except (ValueError, KeyError):
                        continue
        text = last.read_text().strip() if last.exists() else ""
        try:
            result = json.loads(text.removeprefix("```json").removesuffix("```").strip())
        except (ValueError, TypeError):
            result = None
        save(directory / "result.json", {"exit": proc.returncode, "response": result, "ended": now()})


def job(directory, prompt, sandbox="read-only", retain_owner=False, effort="medium"):
    directory.mkdir(parents=True, exist_ok=True)
    result = directory / "result.json"
    if result.exists():
        return load(result)
    with lock(directory / "lock") as available:
        if available:
            # Throttle launch race between ticks; the child takes its own lease after spawn.
            marker = directory / "launched"
            if not marker.exists() or time.time() - marker.stat().st_mtime > 20:
                save(directory / "request.json", {"prompt": prompt, "sandbox": sandbox, "retain_owner": retain_owner, "effort": effort})
                marker.touch()
                subprocess.Popen([sys.executable, SCRIPT, "--job", directory], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return None


def assign(lane, component, resume=False, note=""):
    path = FIDELITY / component
    path.mkdir(exist_ok=True)
    values = rows()[component]
    if values[1] != "in" or values[2] == "accepted" or values[3] not in ("—", "-", lane):
        raise ValueError(f"Invalid reservation {values}")
    published = re.fullmatch(r"\d+\.\d{3}", values[4]) is not None
    state = {"component": component, "phase": "improve" if published else "baseline", "attempt": 1,
             "starting_revision": head(), "baseline": float(values[4]) if published else None,
             "note": note or ("Continue from existing owner evidence." if resume else ""), "resume": resume}
    save(status_path(lane), state)
    row(component, status="improving" if published else "auditing", owner=lane,
        report=f"[Report]({component}/README.md)")
    log(f"{lane} selected {component} ({state['phase']})")


def prompt(lane, s, live_path=None):
    component = s["component"]
    folder = FIDELITY / component
    common = (
        f"{lane} owns {component}. Follow AGENTS.md. Compare against pinned Nova and the cached examples. "
        f"Use the open items in {folder}/STATUS.txt or the latest review. Keep one short checklist. "
        "Fix the visible differences, then test what changed. Reuse prior passing evidence. "
        "Put browser requests in STATUS.txt for the shared rawr monitor. Keep QA material under plan/fidelity/. "
        "Inspect and commit only this component’s product paths; preserve concurrent edits. JSON reply."
    )
    if s["phase"] == "baseline":
        task = (f"Inventory the examples once. Put the actual gaps and paired starting score in {folder}/BASELINE.md. "
                'Return {"state":"baseline","score":number,"summary":"gaps"}.')
    elif s["phase"] == "improve":
        task = (f"Start from the existing inventory (baseline {s['baseline']}). Fix open defects in this pass. "
                f"Update changed checklist entries in {folder}/README.md, including the commit. "
                'Return {"state":"candidate","score":number,"revision":"sha","summary":"fixes"}. '
                "If only live checks remain, include needs_live:true and live_only_checks (check IDs and outcomes). "
                "Resolve routine decisions from the source. Use an oracle only for a genuine unresolved architectural choice.")
    else:
        task = (f"Verify {s['candidate']['revision']}, the latest changed checks and the candidate diff. "
                "Carry forward passing checks with unchanged inputs. Recompute the established 3/3/2/2 score. "
                'Return {"state":"accepted" or "rework","revision":"sha","score":number,'
                '"dimensions":[[credit,total],[credit,total],[credit,total],[credit,total]],"summary":"result or specific fix"}.')
    evidence = f"Monitor evidence: {live_path}." if live_path else ""
    return "\n".join(x for x in (common, task, s.get("note", ""), evidence) if x)


def revise(lane, state, **changes):
    state.update(changes)
    if "monitor_owner" in state:
        save(review_path(state), state)
    else:
        save(status_path(lane), state)


def review_path(state):
    return CONTROL / "reviews" / state["component"] / f"attempt-{state['handoff_attempt']}.json"


def handoff(lane, state):
    # The single clipboard writer checkpoints custody before releasing this slot.
    record = dict(state, monitor_owner=lane, handoff_attempt=state["attempt"],
                  handed_off=now(), report=f"{state['component']}/README.md")
    path = review_path(record)
    if not path.exists():
        save(path, record)
        log(f"Monitor took {lane}'s {state['component']} candidate "
            f"{state['candidate']['revision'][:10]}; {record['report']}")
    revise(lane, state, phase="done")


def checkpoints():
    return sorted((CONTROL / "reviews").glob("*/attempt-*.json"))


def accept_rework(lane, path, record):
    # Recover either side of an interrupted transfer by leaving a receipt on the lane.
    state = dict(record, returned_from=str(path))
    for key in ("monitor_owner", "handoff_attempt", "handed_off", "report"):
        state.pop(key, None)
    save(status_path(lane), state)
    row(state["component"], status="improving")
    revise(lane, record, phase="returned")
    log(f"{lane} resumed {state['component']} for monitor rework")


def recover_return(lane, s):
    if "returned_from" in s:
        path = Path(s["returned_from"])
        record = load(path)
        if record["phase"] == "improve":
            row(s["component"], status="improving")
            revise(lane, record, phase="returned")
        del s["returned_from"]
        revise(lane, s)


def next_assignment(lane):
    returned = [record for path in checkpoints()
                if (record := load(path))["monitor_owner"] == lane and record["phase"] == "improve"]
    if returned:
        record = min(returned, key=lambda r: r["handed_off"])
        accept_rework(lane, review_path(record), record)
        return
    path = CONTROL / "reservations.json"
    priorities = load(path) if path.exists() else {}
    available = [name for name, values in rows().items()
                 if values[1:3] == ("in", "pending") and priorities.get(name, lane) == lane]
    pending = next((name for name in available if priorities.get(name) == lane), next(iter(available), None))
    if pending:
        assign(lane, pending)


def notify_accepted(record):
    # Reserve this disposition durably before delivery: an interrupted subprocess must not replay a banner.
    if (CONTROL / "PAUSE").exists():
        return
    try:
        if load(CONTROL / "runtime.json").get("notify_accepted") is not True:
            return
        marker = review_path(record).with_suffix(".notified")
        with marker.open("x") as f:
            f.write(f"{now()} {record['verified_revision']} {record['verified_score']:.3f}\n")
        title = record["component"].replace("_", " ").title()
        message = f"Accepted at {record['verified_score']:.3f}/10"
        notifier = shutil.which("terminal-notifier")
        if notifier:
            cmd = [notifier, "-title", title, "-message", message]
        else:
            program = 'on run argv\n display notification (item 2 of argv) with title (item 1 of argv)\nend run'
            cmd = ["/usr/bin/osascript", "-e", program, "--", title, message]
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       check=True, timeout=3)
    except FileExistsError:
        return
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        log(f"Desktop notice unavailable for {record['component']}: {error}")


def monitor_reviews():
    for path in checkpoints():
        record = load(path)
        if record["phase"] in ("review", "oracle"):
            advance(record["monitor_owner"], record)



def verify_rev(revision):
    return bool(re.fullmatch(r"[0-9a-f]{7,40}", str(revision))) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", revision, "HEAD"], capture_output=True).returncode == 0


def same_commit(left, right):
    if not all(isinstance(rev, str) and re.fullmatch(r"[0-9a-f]{7,40}", rev) for rev in (left, right)):
        return False
    if left == right:
        return True
    # Resolve abbreviations so an ambiguous SHA cannot authorize a review.
    if not (left.startswith(right) or right.startswith(left)):
        return False
    commits = subprocess.run(["git", "rev-parse", "--verify", min((left, right), key=len) + "^{commit}"],
                             capture_output=True, text=True)
    return commits.returncode == 0 and commits.stdout.strip().startswith(max((left, right), key=len))


def read_observation(folder, phase, revision, path):
    try:
        data = load(path)
        if not isinstance(data, dict) or not same_commit(data.get("revision"), revision):
            return None
        if not all(isinstance(data.get(key), str) and data[key].strip() for key in ("action", "observed")):
            return None
        if data.get("state", "observed") not in ("observed", "verified", "accepted", "rework"):
            return None
        if not isinstance(data.get("captures"), list):
            return None
        captures = set()
        for name in data["captures"]:
            if not isinstance(name, str) or Path(name).parts[:1] != ("rawr",):
                return None
            image = (folder / name).resolve()
            if not image.is_relative_to((folder / "rawr").resolve()) or image.suffix.lower() != ".png":
                return None
            with image.open("rb") as png:
                if png.read(8) != b"\x89PNG\r\n\x1a\n":
                    return None
            captures.add(image)
        if len(captures) >= (2 if phase == "review" else 1):
            return data
    except (OSError, ValueError):
        pass
    return None


def live_check_labels(candidate):
    checks = candidate.get("live_only_checks")
    if not isinstance(checks, list) or not checks:
        return []
    labels = []
    for check in checks:
        if isinstance(check, str) and check.strip():
            labels.append(check.strip())
            continue
        if not isinstance(check, dict):
            return []
        ids = check.get("ids", check.get("id"))
        if isinstance(ids, str):
            ids = [ids]
        outcome = check.get("outcome")
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i.strip() for i in ids):
            return []
        if not isinstance(outcome, str) or not outcome.strip():
            return []
        labels.append(", ".join(ids) + ": " + outcome.strip())
    return labels


def shared_observation(lane, component, phase, revision, checks=()):
    folder = FIDELITY / component
    receipt = folder / "rawr" / f"{phase}.json"
    queue = CONTROL / "rawr-queue" / component / f"{phase}.json"
    # A baseline may already demonstrate the unchanged candidate's interaction.
    sources = [receipt]
    if phase == "review" and not checks:
        sources.append(folder / "rawr" / "baseline.json")
    for path in sources:
        observed = read_observation(folder, phase, revision, path)
        if observed and (not checks or observed.get("requested_checks") == list(checks)):
            queue.unlink(missing_ok=True)
            return path, observed

    request = {"lane": lane, "component": component, "phase": phase, "revision": revision,
               "evidence": str(receipt),
               "checklist": str(folder / "STATUS.txt"),
               "instruction": f"Read MONITOR REQUESTS in {folder}/STATUS.txt if present, and exercise the requested actions in the current window. "
                              "Use the shared rawr MCP window, verify loaded revision and compare to cached rendered upstream. "
                              "Inspect below-fold examples and try a representative action. Record input, visible outcome "
                              "and revision-specific PNGs. Sample dark periodically or for theme changes."}
    if checks:
        request["checks"] = list(checks)
        request["instruction"] += " Check these outstanding items: " + " | ".join(checks)
    try:
        existing = load(queue)
    except (FileNotFoundError, ValueError):
        existing = None
    # Preserve monitor-added priorities and case-specific instructions across requests.
    if isinstance(existing, dict) and all(existing.get(key) == request[key] for key in ("lane", "component", "phase", "revision")):
        if existing.get("checklist") == request["checklist"] and (not checks or existing.get("checks") == list(checks)):
            return None, None
        prior_instruction = existing.get("instruction", "")
        if existing.get("checks"):
            prior_instruction = prior_instruction.split(" Check these outstanding items: ", 1)[0]
        if checks:
            prior_instruction += " Check these outstanding items: " + " | ".join(checks)
        request = dict(existing, checklist=request["checklist"], instruction=prior_instruction or request["instruction"])
        if checks:
            request["checks"] = list(checks)
    if existing != request:
        save(queue, request)
        log(f"{lane} queued shared rawr {phase} inspection for {component} at {revision[:10]}")
    return None, None


def retry(lane, state, why, directory):
    attempts = state["attempt"]
    delay = min(1800, 15 * 2 ** min(attempts, 7))
    for file in ("stderr.log", "events.jsonl"):
        if (directory / file).is_file():
            with (directory / file).open("rb") as f:
                f.seek(max(0, f.seek(0, 2) - 32768))
                tail = f.read().decode(errors="replace").lower()
            if any(x in tail for x in ("rate_limit", "usage limit", "rate limit", "quota exceeded")):
                delay = max(delay, 600)
    log(f"{lane} {state['component']} {state['phase']} retry in {delay}s: {why}")
    revise(lane, state, attempt=attempts + 1, retry_at=time.time()+delay, note=str(why) + ". Preserve previous checkpoints and verified evidence.")


def consult(lane, s):
    directory = Path(s["oracle"])
    path = directory / "decision.txt"
    if not path.exists():
        missing = [a for a in ("codex", "opus", "fable") if not (directory / f"{a}.json").exists()
                   or not load(directory / f"{a}.json").get("success")]
        if missing:
            # One helper launches the three independent voters. Keep other lanes moving.
            with lock(directory / "panel.lock") as available:
                marker = directory / "started"
                if available and (not marker.exists() or time.time() - marker.stat().st_mtime > 300):
                    marker.touch()
                    subprocess.Popen([sys.executable, SCRIPT, "--panel", directory], start_new_session=True,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        reports = {a: load(directory / f"{a}.json")["answer"] for a in ("codex", "opus", "fable")}
        brief = (directory / "brief.txt").read_text()
        attempt_path = directory / "synthesis-attempt"
        attempt = int(attempt_path.read_text()) if attempt_path.exists() else 1
        if attempt_path.exists() and time.time() - attempt_path.stat().st_mtime < 60:
            return
        result = job(directory / f"synthesis-{attempt}", "You are the monitor. Synthesize the three real votes into an issue, 2-3 option tradeoff table, recommendation and rationale. Include each attributed vote. JSON only {\"decision\":\"markdown text\"}. No tool calls.\n" + brief + "\n" + json.dumps(reports))
        if result is None:
            return
        dec = (result.get("response") or {}).get("decision")
        if not dec:
            write(attempt_path, str(attempt+1))
            return
        write(path, dec)
    links = " · ".join(f"[{a}]({directory.relative_to(FIDELITY)}/{a}.json)" for a in ("codex", "opus", "fable"))
    journal(f"Oracle {directory.name}", path.read_text() + "\n\n" + links)
    revise(lane, s, phase=s["return_phase"], note=path.read_text(), attempt=s["attempt"]+1)
    log(f"{lane} {s['component']} oracle recorded")


def advance(lane, s):
    if time.time() < s.get("retry_at", 0):
        return
    if s["phase"] == "oracle":
        consult(lane, s)
        return
    component, phase = s["component"], s["phase"]
    if phase == "review" and "monitor_owner" not in s:
        handoff(lane, s)
        return
    folder = FIDELITY / component
    directory = CONTROL / "jobs" / component / f"{phase}-{s['attempt']}"
    live_path = observation = None
    if phase == "baseline":
        live_path, observation = shared_observation(lane, component, phase, s["starting_revision"])
    if phase == "review":
        # Publish authorized corrections even while the GUI is unavailable.
        published = f"{s['baseline']:.3f}"
        if rows()[component][4] != published:
            row(component, baseline=published)
            log(f"{lane} {component} corrected paired baseline to {published}")
        # A pending baseline look is superseded by the current candidate. Keep its evidence.
        (CONTROL / "rawr-queue" / component / "baseline.json").unlink(missing_ok=True)
        candidate = s["candidate"]
        needs_credit = isinstance(candidate.get("score"), (int, float)) and candidate["score"] < 9
        missing = live_check_labels(candidate)
        live_only = bool(missing) and not candidate.get("blocked_on")
        pending_dependency = bool(candidate.get("blocked_on")) and candidate.get("needs_live") is True
        await_observation = live_only or pending_dependency
        if await_observation or (not needs_credit and (component in LIVE or candidate.get("needs_live"))):
            live_path, observation = shared_observation(lane, component, phase, candidate["revision"], missing)
        if needs_credit and not await_observation:
            reason = f"Candidate {candidate['revision'][:10]} scored {candidate['score']:.3f}. " + candidate.get("summary", "")
            row(component, status="rework queued")
            revise(lane, s, phase="improve", attempt=s["attempt"]+1,
                   note=reason + " Repair documented differences and reuse existing evidence.")
            log(f"{lane} {component} queued for owner rework before independent approval. {reason}")
            return
        if component in LIVE or candidate.get("needs_live") or await_observation:
            if observation is None:
                return
            if observation.get("state") == "rework":
                reason = f"{observation['action']} {observation['observed']} See {live_path}."
                row(component, status="rework queued")
                revise(lane, s, phase="improve", attempt=s["attempt"]+1, note=reason)
                log(f"{lane} {component} needs rework. {reason}")
                return
    # A returning owner has its inventory and review on disk. Start the fix from
    # that checkpoint instead of replaying every previous tool call.
    retain_context = phase == "baseline" or (phase == "improve" and
        (s["attempt"] == 1 or not (folder / "README.md").is_file()))
    data = job(directory, prompt(lane, s, live_path), load(CONTROL / "runtime.json")["sandbox"], retain_owner=retain_context,
               effort="high" if phase in ("baseline", "improve") else "medium")
    if data is None:
        return
    response = data.get("response")
    if data["exit"] or not isinstance(response, dict):
        retry(lane, s, "CLI ended without a structured disposition", directory)
        return
    outcome = response.get("state")
    if outcome == "oracle" and response.get("question"):
        institution = FIDELITY / "oracles" / f"{component}-{phase}-{s['attempt']}"
        write(institution / "brief.txt", response["question"])
        revise(lane, s, phase="oracle", return_phase=phase, oracle=str(institution))
        log(f"{component} asked oracle: {response['question'][:180]}")
        return
    score = response.get("score")
    if not isinstance(score, (float, int)) or not 0 <= score <= 10:
        retry(lane, s, "No valid numeric score", directory)
        return
    summary = str(response.get("summary", ""))
    if phase == "review" and outcome == "accepted":
        try:
            dimensions = response["dimensions"]
            assert len(dimensions) == 4
            for credit,total in dimensions:
                assert isinstance(total,int) and total > 0
                assert isinstance(credit,(int,float)) and 0 <= credit <= total
                assert float(credit*2).is_integer()
            exact = sum(w*credit/total for w,(credit,total) in zip((3,3,2,2),dimensions))
            assert abs(score-exact) < 0.00051
        except (AssertionError, KeyError, ValueError, TypeError):
            retry(lane, s, "Independent monitor must return matching score and four valid credit/total pairs", directory)
            return
        score = exact
        if not same_commit(response.get("revision"), s["candidate"]["revision"]) or not verify_rev(response.get("revision")):
            retry(lane, s, "Independent review must identify the exact candidate commit", directory)
            return
    if phase == "baseline" and outcome == "baseline" and (folder / "BASELINE.md").is_file():
        row(component, status="improving", baseline=f"{score:.3f}", latest=f"{score:.3f}",
            revision=f"`{s['starting_revision'][:10]}`")
        revise(lane, s, phase="improve", attempt=1, baseline=score, note="")
        log(f"{lane} {component} baseline {score:.3f}; improving. {summary}")
    elif phase == "improve" and outcome == "candidate" and (folder / "README.md").is_file() and verify_rev(response.get("revision")):
        row(component, status="verifying")
        revise(lane, s, phase="review", attempt=s["attempt"], candidate=response, note="")
        log(f"{lane} {component} candidate {score:.3f}; monitor verification")
    elif phase == "review" and outcome == "accepted" and score >= 9:
        row(component, status="accepted", baseline=f"{s['baseline']:.3f}", latest=f"{score:.3f}",
            revision=f"`{s['candidate']['revision'][:10]}`")
        if observation:
            links = " · ".join(f"[{Path(name).stem}]({component}/{name})" for name in observation["captures"])
            journal(f"Native browser — {component} {s['candidate']['revision'][:10]}",
                    f"{observation['action']} {observation['observed']}  {links}")
        write(folder / "MONITOR.md", f"{now()} · {lane} · {score:.3f}\n\n{summary}\n")
        revise(lane, s, phase="done", verified_score=score, verified_revision=response["revision"])
        log(f"{lane} {component} accepted {score:.3f}. {summary}")
        notify_accepted(s)
    elif phase == "review" and outcome in ("rework", "accepted"):
        row(component, status="rework queued")
        revise(lane, s, phase="improve", attempt=s["attempt"]+1, note=summary)
        log(f"{lane} {component} needs rework. {summary}")
    else:
        retry(lane, s, f"Missing evidence, verified revision, or valid disposition: {response}", directory)


def reservations(lanes):
    board = rows()
    occupied = set()
    new = {}
    for lane in lanes:
        state_file = status_path(lane)
        if state_file.exists():
            state = load(state_file)
            if state["phase"] == "done":
                continue
            name = state["component"]
            if name in occupied or name not in board or board[name][1] != "in":
                raise ValueError(f"Invalid active assignment for {lane}: {name}")
        else:
            ready = load(CONTROL / f"{lane}.ready")
            name = ready["component"]
            if (name in occupied or name not in board or board[name][1] != "in"
                    or board[name][2] == "accepted" or board[name][3] not in ("—", "-", lane)):
                raise ValueError(f"Invalid handoff for {lane}: {ready}")
            if ready.get("wait_for") and not re.fullmatch(r"[a-z0-9_-]+", ready["wait_for"]):
                raise ValueError(f"Invalid handoff gate for {lane}")
            new[lane] = ready
        occupied.add(name)
    return new


def prepare(lanes):
    for lane, ready in reservations(lanes).items():
        name = ready["component"]
        if ready.get("wait_for"):
            gate = ready["wait_for"]
            if not re.fullmatch(r"[a-z0-9_-]+", gate):
                raise ValueError(f"Invalid handoff gate: {gate}")
            save(status_path(lane), {"component":name, "phase":"interactive", "gate":gate})
            log(f"{lane} remains with interactive owner on {name}; awaiting {gate}")
        else:
            assign(lane, name, ready.get("resume", False), ready.get("note", ""))


def final_checks():
    # Called only after every in-scope component passed individual monitor review.
    directory = CONTROL / "integrated"
    directory.mkdir(exist_ok=True)
    with (directory / "workspace.log").open("w") as f:
        commands = [["cargo", "fmt", "--all", "--check"], ["cargo", "test", "--locked", "--offline", "--workspace", "--quiet"]]
        for cmd in commands:
            print(" ".join(cmd), file=f, flush=True)
            if subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode:
                return False
    return True


def supervise():
    preflight()
    lanes = roster()
    with lock(CONTROL / "supervisor.lock") as active:
        if not active:
            print("Campaign supervisor already running.")
            return
        save(CONTROL / "supervisor.json", {"pid": os.getpid(), "started": now(), "skill": str(SKILL)})
        log("Supervisor ready; waiting for explicit clipboard writer transfer.")
        while not (CONTROL / "TRANSFER").exists() or not all((CONTROL / f"{l}.ready").is_file() for l in lanes):
            time.sleep(4)
        with lock(CONTROL / "writer.lock") as owns_board:
            if not owns_board:
                raise RuntimeError("Another monitor holds the clipboard lease")
            prepare(lanes)
            log(f"CLI monitor took clipboard lease and verified {len(lanes)} lane reservations.")
            while True:
                if (CONTROL / "PAUSE").exists():
                    time.sleep(5)
                    continue
                monitor_reviews()
                for lane in lanes:
                    s = load(status_path(lane))
                    recover_return(lane, s)
                    if s["phase"] == "interactive":
                        release = CONTROL / s["gate"]
                        if release.exists():
                            verified = load(release)
                            assign(lane, s["component"], resume=True)
                            state = load(status_path(lane))
                            if verified.get("revision") and verify_rev(verified["revision"]):
                                revise(lane, state, phase="review", candidate=verified)
                                row(s["component"], status="verifying")
                            log(f"{lane} interactive owner handed {s['component']} back to monitor")
                    elif s["phase"] == "done":
                        next_assignment(lane)
                    else:
                        advance(lane, s)
                if all(v[2] == "accepted" for v in rows().values() if v[1] == "in"):
                    if final_checks():
                        save(CONTROL / "COMPLETE.json", {"time": now(), "revision": head()})
                        log("Campaign complete; all rows accepted and integrated formatting/tests pass.")
                        break
                    # Ask the monitor to attribute an integrated regression, then return it to its owner.
                    integration = CONTROL / "integrated"
                    msg = f"Read {integration}/workspace.log, the worktree and {BOARD}. Identify an accepted in-scope component that owns the failure and a concrete fix; json only {{\"component\":\"name\",\"reason\":\"explanation and files\"}}. Read only."
                    attempt = int((integration / "attempt").read_text()) if (integration / "attempt").exists() else 1
                    result = None
                    while result is None:
                        result = job(integration / f"diagnose-{attempt}", msg)
                        if result is None:
                            time.sleep(5)
                    advice = result.get("response") or {}
                    name = advice.get("component")
                    write(integration / "attempt", str(attempt + 1))
                    if name in rows() and rows()[name][1] == "in":
                        lane = rows()[name][3]
                        row(name, status="improving")
                        assign(lane, name, resume=True)
                        s = load(status_path(lane))
                        # Avoid older successful job results when reopening a component.
                        revise(lane, s, attempt=int(time.time()), note=advice.get("reason", "See integration log."))
                        log(f"Integrated verification reopened {name}.")
                    else:
                        log("Integrated checks failed; retrying monitor diagnosis.")
                        time.sleep(120)
                time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--job", type=Path)
    parser.add_argument("--panel", type=Path)
    args = parser.parse_args()
    if args.check:
        preflight()
    elif args.job:
        run_job(args.job)
    elif args.panel:
        with lock(args.panel / "panel.lock") as active:
            if active:
                missing = [a for a in ("codex","opus","fable") if not (args.panel / f"{a}.json").exists()
                           or not load(args.panel / f"{a}.json").get("success")]
                if missing:
                    subprocess.run([sys.executable, SCRIPT.parent / "oracle.py", args.panel / "brief.txt",
                                    "--out", args.panel, "--agents", *missing])
    else:
        supervise()


if __name__ == "__main__":
    main()
