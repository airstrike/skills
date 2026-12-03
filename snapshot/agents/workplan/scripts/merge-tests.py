#!/usr/bin/env python3
"""Resolve the commonest merge conflict when several agents work at once:
two branches that each appended tests to the same Rust test file.

    git merge --no-ff <branch>            # stops: conflict in the test file
    F=src/foo/tests.rs
    git show $(git merge-base HEAD MERGE_HEAD):$F > /tmp/base.rs
    git show HEAD:$F > /tmp/ours.rs
    git show MERGE_HEAD:$F > /tmp/theirs.rs
    python3 merge-tests.py /tmp/base.rs /tmp/ours.rs /tmp/theirs.rs $F
    cargo fmt --all && cargo test <the file's tests>   # must compile and pass
    git add $F && git commit --no-edit

It writes ours (main's file) plus what the branch added: each new `#[test]`
function, each test the branch changed that main left as it was, and each
new top-level helper (fn, const, static) the new tests need. It prints what
it took and what both sides changed. A test both sides changed keeps main's
copy, so check that list by hand.

Run it only when the test file is the sole conflict. Resolve code
conflicts by hand: keep both sides' behaviour, and never take one side
wholesale.

It splits at `#[test]` lines, so a helper written just above the branch's
first new test travels with the preceding test block. The helper pass finds
those by name and adds each once. It skips `fn main` and friends inside a
test's `r#"..."#` program text.

Still compile after it, since two other things go wrong: a helper both
sides added under one name (the duplicate check covers identical names),
and a semantic conflict elsewhere, such as a new field one branch added to
a struct the other constructs.
"""
import re
import sys


def tests(src):
    """Each `#[test] fn name` block, to the next `#[test]` or the end."""
    parts = re.split(r"(?m)^(?=#\[test\]\n)", src)
    return {re.search(r"#\[test\]\nfn (\w+)", p).group(1): p for p in parts if p.startswith("#[test]")}


def raw_spans(src):
    """Character ranges inside `r#"..."#` raw strings (test programs)."""
    spans, at = [], 0
    for m in re.finditer(r'r(#+)"', src):
        if m.start() < at:
            continue
        end = src.find('"' + m.group(1), m.end())
        if end < 0:
            break
        spans.append((m.start(), end))
        at = end
    return spans


def item_end(src, at):
    """Where a `const` or `static` starting before `at` ends: its `;` outside
    any string literal, so a multi-line string holding `;` isn't cut."""
    quoted = False
    i = at
    while i < len(src):
        c = src[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == ";":
            return i + 2 if src[i + 1:i + 2] == "\n" else i + 1
        i += 1
    return None


def helpers(src):
    """Top-level fn, const and static items outside raw strings and tests."""
    spans, out = raw_spans(src), {}
    item = re.compile(r"(?m)^((?:///[^\n]*\n)*)(?:pub(?:\([a-z]+\))? )?(fn|const|static) (\w+)")
    for m in item.finditer(src):
        if any(a <= m.start() <= z for a, z in spans):
            continue
        if src[max(0, m.start() - 8):m.start()].endswith("#[test]\n"):
            continue
        if m.group(2) == "fn":
            end = re.compile(r"(?m)^\}\n").search(src, m.end())
            stop = end.end() if end else None
        else:
            stop = item_end(src, m.end())
        if stop:
            out[m.group(3)] = src[m.start():stop]
    return out


def main():
    base_path, ours_path, theirs_path, out_path = sys.argv[1:5]
    base, ours, theirs = (open(p).read() for p in (base_path, ours_path, theirs_path))
    ot, tt, bt = tests(ours), tests(theirs), tests(base)
    th, bh = helpers(theirs), helpers(base)
    new = [n for n in tt if n not in bt and n not in ot]
    changed = [n for n in tt if n in bt and n in ot and tt[n] != bt[n] and ot[n] == bt[n]]
    both = [n for n in tt if n in bt and n in ot and tt[n] != bt[n] and ot[n] != bt[n] and tt[n] != ot[n]]
    out = ours
    for n in changed:
        out = out.replace(ot[n], tt[n])
    out = out.rstrip("\n") + "\n"
    for n in new:
        out += "\n" + tt[n].rstrip("\n") + "\n"
    defined = re.compile(r"(?m)^(?:pub(?:\([a-z]+\))? )?(?:fn|const|static) {}\b")
    added = []
    for n, text in th.items():
        if n in bh or re.search(defined.pattern.format(re.escape(n)), out):
            continue
        out += "\n" + text.rstrip("\n") + "\n"
        added.append(n)
    open(out_path, "w").write(out)
    print("new tests:", new)
    print("tests the branch changed:", changed)
    print("tests both changed (kept main's, check by hand):", both)
    print("helpers added:", added)


if __name__ == "__main__":
    main()
