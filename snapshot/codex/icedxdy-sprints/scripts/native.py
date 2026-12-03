"""Capture icedxdy's actual registered browser preview in light and dark (run from repository)."""
import argparse
import hashlib
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from PIL import Image


def native_binary(repo, cache, template=None):
    # Let Cargo pick the current feature set, patches, target and exact rlibs.
    output = subprocess.run(
        ["cargo", "test", "--locked", "--offline", "-p", "browser", "--test", "forms",
         "--no-run", "--message-format=json"],
        cwd=repo, stdout=subprocess.PIPE, check=True, text=True,
    ).stdout
    libraries = {}
    for line in output.splitlines():
        event = json.loads(line)
        if event.get("reason") == "compiler-artifact":
            for file in event["filenames"]:
                if file.endswith(".rlib"):
                    libraries[event["target"]["name"]] = Path(file)
    deps = libraries["browser"].parent
    # Cargo releases its exclusive target lock before rustc links this probe.
    # Concurrent sprinters may immediately refresh the same rlibs.
    lock_path = deps.parent / ".cargo-lock"
    with lock_path.open("rb") as build_lock:
        fcntl.flock(build_lock, fcntl.LOCK_SH)
        return link_probe(repo, cache, template, libraries, deps)


def link_probe(repo, cache, template, libraries, deps):
    registry = (repo / "examples/browser/src/app.rs").read_text()
    constructors = re.findall(r"^\s*(\w+)::(\w+)::new,\s*$", registry, re.M)
    if not constructors:
        raise RuntimeError("No component constructors found in browser registry")
    arms = "\n".join(f'"{module}" => component::{module}::{cls}::new(0),' for module, cls in constructors)
    template = template or Path(__file__).with_name("native.rs")
    source = template.read_text().replace("/* PAGE_CONSTRUCTORS */", arms)
    flags = ["rustc", "--edition=2024", "-C", "debuginfo=0", "-L", f"dependency={deps}"]
    fingerprint = hashlib.sha256(source.encode())
    for name in ["browser", "iced", "iced_widget", "iced_test", "icedxdy"]:
        file = libraries[name]
        fingerprint.update(f"{file}:{file.stat().st_mtime_ns}".encode())
        flags.extend(["--extern", f"{name}={file}"])
    for directory in (deps.parent / "build").glob("*/out"):
        if any(directory.glob("*.a")):
            flags.extend(["-L", f"native={directory}"])
    executable = cache / fingerprint.hexdigest()[:24]
    if not executable.exists():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            rust = Path(tmp) / "capture.rs"
            rust.write_text(source)
            binary = Path(tmp) / "capture"
            subprocess.run([*flags, str(rust), "-o", str(binary)], check=True)
            os.replace(binary, executable)
    # A long sprint can produce hundreds of 80 MB binaries. Age protects a
    # runner between selecting its binary and spawning it. Frozen baselines
    # have their own hard links, so eviction cannot remove those copies.
    now = time.time()
    try:
        os.utime(executable, None)
    except FileNotFoundError:
        return link_probe(repo, cache, template, libraries, deps)
    versions = []
    for entry in cache.iterdir():
        if entry != executable and re.fullmatch(r"[0-9a-f]{24}", entry.name):
            try:
                versions.append((entry.stat().st_mtime, entry))
            except FileNotFoundError:
                continue
    for last_use, entry in sorted(versions, reverse=True)[3:]:
        if now - last_use > 90:
            entry.unlink(missing_ok=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--example", default="*")
    parser.add_argument("--width", type=int, default=560)
    parser.add_argument("--height", type=int, default=320)
    parser.add_argument("--window-width", type=float, help="App window width for viewport-dependent previews; independent of the content box")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--fonts", type=Path, default=Path.home() / "Library/Caches/fount/google/fonts/Geist")
    args = parser.parse_args()
    if not args.list and (not args.out or min(args.width, args.height) < 1):
        parser.error("capture requires --out and positive size")
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    cache = repo / "target/fidelity"
    cache.mkdir(exist_ok=True, parents=True)
    binary = native_binary(repo, cache)
    if args.list:
        subprocess.run([binary, args.component, "--list"], check=True)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        command = [binary, args.component, args.example, str(args.width), str(args.height), tmp, args.fonts]
        if args.window_width is not None:
            if not 0 < args.window_width < float("inf"):
                parser.error("--window-width requires a positive finite width")
            command.append(str(args.window_width))
        subprocess.run(command, check=True)
        for raw in Path(tmp).glob("*.rgba"):
            image = Image.frombytes("RGBA", (args.width, args.height), raw.read_bytes())
            image.save(args.out / (raw.stem + ".png"))


if __name__ == "__main__":
    main()
