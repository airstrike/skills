#!/usr/bin/env node
// Sets a Cargo workspace to one new version, offline and in well under a second.
//
//   node plan/bump-cargo.mjs <x.y.z>
//
// The old version is the root manifest's ([package] or [workspace.package]).
// Every workspace member at the old version moves to the new one: its own
// literal version, the root's [workspace.package] version, every path
// dependency's version pin on a moved member, and the members' entries in
// Cargo.lock. Members at another version (vendored forks, fixtures) keep
// theirs. Only versions change, so the lock is edited in place rather than by
// cargo. Everything is checked before anything is written.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function sections(text) {
  const out = [];
  let name = null, start = 0;
  const lines = text.split("\n");
  lines.forEach((line, i) => {
    const header = /^\s*\[([^\]]+)\]\s*$/.exec(line);
    if (header) {
      out.push({ name, start, end: i });
      name = header[1].trim();
      start = i;
    }
  });
  out.push({ name, start, end: lines.length });
  return { lines, out };
}

// The literal `version = "x"` line of a section, as [index, version].
function versionLine(text, section) {
  const { lines, out } = sections(text);
  const s = out.find((x) => x.name === section);
  if (!s) return null;
  for (let i = s.start; i < s.end; i++) {
    const m = /^\s*version\s*=\s*"([^"]+)"/.exec(lines[i]);
    if (m) return [i, m[1]];
  }
  return null;
}

function setLine(text, index, version) {
  const lines = text.split("\n");
  lines[index] = lines[index].replace(/"[^"]+"/, `"${version}"`);
  return lines.join("\n");
}

function main([next]) {
  if (!/^\d+\.\d+\.\d+$/.test(next ?? "")) throw new Error("usage: node plan/bump-cargo.mjs <x.y.z>");
  const rootManifest = join(ROOT, "Cargo.toml");
  const rootText = readFileSync(rootManifest, "utf8");
  const own = versionLine(rootText, "package") ?? versionLine(rootText, "workspace.package");
  if (!own) throw new Error("the root Cargo.toml has no [package] or [workspace.package] version");
  const old = own[1];
  if (old === next) throw new Error(`the workspace is already at ${next}`);

  const meta = JSON.parse(execFileSync("cargo", ["metadata", "--no-deps", "--offline", "--format-version", "1"], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28 }));
  const moved = meta.packages.filter((p) => p.version === old && meta.workspace_members.includes(p.id));
  if (!moved.length) throw new Error(`no workspace member is at ${old}`);
  const names = new Set(moved.map((p) => p.name));

  const writes = new Map();
  const text = (path) => writes.get(path) ?? readFileSync(path, "utf8");
  // The root's [workspace.package] version, which members may inherit.
  const ws = versionLine(text(rootManifest), "workspace.package");
  if (ws && ws[1] === old) writes.set(rootManifest, setLine(text(rootManifest), ws[0], next));
  for (const p of moved) {
    const own = versionLine(text(p.manifest_path), "package");
    if (own && own[1] === old) writes.set(p.manifest_path, setLine(text(p.manifest_path), own[0], next));
  }
  // Version pins on moved members in path dependencies, inline or in a table.
  const manifests = new Set([rootManifest, ...meta.packages.filter((p) => meta.workspace_members.includes(p.id)).map((p) => p.manifest_path)]);
  const pin = new RegExp(`(version\\s*=\\s*"[=^~]?)${escape(old)}"`);
  for (const path of manifests) {
    const lines = text(path).split("\n");
    let changed = false;
    let table = null;
    lines.forEach((line, i) => {
      const header = /^\s*\[([^\]]+)\]\s*$/.exec(line);
      if (header) {
        table = header[1].trim();
        return;
      }
      const inline = new RegExp(`^\\s*([\\w-]+)\\s*=\\s*\\{(.*)\\}`).exec(line);
      const dep = inline && (names.has(inline[1]) || [...names].some((n) => new RegExp(`package\\s*=\\s*"${escape(n)}"`).test(inline[2])));
      const tableDep = table && /dependencies\.([\w-]+)$/.exec(table)?.[1];
      if ((dep && /path\s*=/.test(inline[2])) || (tableDep && names.has(tableDep))) {
        if (pin.test(line)) {
          lines[i] = line.replace(pin, `$1${next}"`);
          changed = true;
        }
      }
    });
    if (changed) writes.set(path, lines.join("\n"));
  }
  const lockPath = join(ROOT, "Cargo.lock");
  if (existsSync(lockPath)) {
    let lock = readFileSync(lockPath, "utf8");
    for (const name of names) {
      // A workspace member's entry has no `source` line; a registry crate's does.
      const entry = new RegExp(`^(name = "${escape(name)}"\\nversion = )"${escape(old)}"$(?!\\nsource = )`, "m");
      if (!entry.test(lock)) throw new Error(`Cargo.lock has no entry for ${name} ${old}; run \`cargo update -w\` and retry`);
      lock = lock.replace(entry, `$1"${next}"`);
      // A dependency list names a member as "name version" when another crate
      // in the graph shares its name (a registry crate, say). A workspace
      // member's reference has no "(source)" suffix after the version.
      const reference = new RegExp(`"${escape(name)} ${escape(old)}"`, "g");
      lock = lock.replace(reference, `"${name} ${next}"`);
    }
    writes.set(lockPath, lock);
  }
  for (const [path, value] of writes) writeFileSync(path, value);
  console.log(`${old} -> ${next} (${[...names].join(", ")})`);
}

try {
  main(process.argv.slice(2));
} catch (error) {
  console.error(`bump-cargo: ${error.message}`);
  process.exitCode = 1;
}
