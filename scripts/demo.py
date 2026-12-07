"""Launch local services and measure the App B presentation change."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
APP_B = ROOT / "apps/app_b"
SNIPPETS = ROOT / "demo_snippets"
BASELINE = ROOT / ".baseline.json"
FILES = {"app_b_business.py": "business.py", "app_b_main.py": "main.py", "app_b_main.jsx": "main.jsx", "app_b_workflow.py":"workflow.py", "app_b_mcp_service.py":"mcp_service.py", "app_b_review.js":"review.js", "app_b_review.html":"review.html", "app_b_layout.css":"layout.css"}
# Stage 1: App B's own screen plus the shared search. create-b then adds the new feature on top.
SEARCH_ONLY = {"app_b_main_search_only.py": "main.py", "app_b_main.jsx": "main.jsx", "app_b_layout.css": "layout.css"}
ASSETS = ["apps", "shared", "mcp_server", "view", "scripts", "demo_snippets"]
CONFIG = ["package.json", "package-lock.json", "requirements.txt", "requirements.lock", "vite.config.mjs"]

def snapshot():
    paths = [p for folder in ASSETS for p in (ROOT / folder).rglob("*")
             if p.is_file() and not {"__pycache__", "dist", "node_modules"}.intersection(p.parts)]
    paths.extend(ROOT / name for name in CONFIG if (ROOT / name).is_file())
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}

def baseline():
    if any((APP_B / name).exists() for name in FILES.values()):
        raise SystemExit("Reset App B before recording the baseline.")
    files = snapshot()
    BASELINE.write_text(json.dumps(files, indent=2), encoding="utf-8")
    print(f"Baseline recorded: {len(files)} files")

def compare():
    if not BASELINE.exists():
        raise SystemExit("Record baseline before create-b.")
    before = json.loads(BASELINE.read_text(encoding="utf-8"))
    after = snapshot()
    changed = sorted(p for p in before if before[p] != after.get(p))
    added = sorted(after.keys() - before.keys())
    expected = {"apps/app_b/" + name for name in FILES.values()}
    print("Existing assets changed:", len(changed), *changed, sep="\n" if changed else " ")
    total = 0
    for path in added:
        lines = len((ROOT / path).read_bytes().splitlines())
        total += lines
        print(f"+ {lines:3} lines  {path}")
    print(f"Added: {len(added)} files, {total} physical lines (including blanks)")
    stage1 = {"apps/app_b/" + name for name in SEARCH_ONLY.values()}
    return not changed and (set(added) in (expected, stage1) or not added)

def unmodified(dst, *mappings):
    content = (APP_B / dst).read_bytes()
    return any(content == (SNIPPETS / src).read_bytes() for m in mappings for src, name in m.items() if name == dst)

def at_search_only():
    present = {n for n in FILES.values() if (APP_B / n).exists()}
    return present == set(SEARCH_ONLY.values()) and all(unmodified(n, SEARCH_ONLY) for n in present)

def create(files=FILES):
    if files is FILES and at_search_only():
        for name in SEARCH_ONLY.values():
            (APP_B / name).unlink()
    targets = [APP_B / name for name in files.values()]
    if any(p.exists() for p in targets):
        raise SystemExit("App B files already exist. Check before resetting.")
    sources = {dst: (SNIPPETS / src).read_bytes() for src, dst in files.items()}
    created = []
    try:
        for dst, content in sources.items():
            path = APP_B / dst
            with path.open("xb") as stream:
                created.append(path)
                stream.write(content)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    print("Added App B: " + ", ".join(files.values()))

def reset():
    paths = []
    for dst in FILES.values():
        path = APP_B / dst
        if path.exists():
            if not unmodified(dst, FILES, SEARCH_ONLY):
                raise SystemExit(f"Refusing to delete modified file: {path}")
            paths.append(path)
    for path in paths:
        path.unlink()
    (ROOT / ".mcp-review.html").unlink(missing_ok=True)
    print(f"Reset App B: removed {len(paths)} files")

def service_commands(which):
    if which == "mcp":
        return [[sys.executable, "-m", "mcp_server.server"]]
    search_only = which == "b" and at_search_only()
    if which == "b" and not search_only and not all((APP_B / n).exists() for n in FILES.values()):
        raise SystemExit("Run create-b-search or create-b first.")
    frontend, api = ("5173", "8001") if which == "a" else ("5174", "8002")
    vite = ROOT / "node_modules/vite/bin/vite.js"
    if not vite.is_file() or not shutil.which("node"):
        raise SystemExit("Install Node and run npm ci first.")
    extra = []
    if which == "b" and not search_only:
        subprocess.run(["node", "scripts/build-view.mjs", "b"], cwd=ROOT, check=True)
        extra = [[sys.executable, "-m", "apps.app_b.mcp_service"]]
    return extra + [
        [sys.executable, "-m", "uvicorn", f"apps.app_{which}.main:app", "--host", "127.0.0.1", "--port", api],
        ["node", str(vite), f"apps/app_{which}", "--config", "vite.config.mjs", "--host", "127.0.0.1", "--port", frontend, "--strictPort"],
    ]

def serve(which):
    commands = service_commands(which)
    children = []
    try:
        for command in commands:
            children.append(subprocess.Popen(command, cwd=ROOT))
        print(f"Starting {which.upper()}. Press Ctrl+C to stop.", flush=True)
        while all(p.poll() is None for p in children):
            time.sleep(0.3)
        raise SystemExit("One service exited. See the preceding error.")
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()

if __name__ == "__main__":
    actions = {"baseline": baseline, "create-b-search": lambda: create(SEARCH_ONLY), "create-b": create, "reset-b": reset}
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=[*actions, "compare", "mcp", "a", "b"])
    action = parser.parse_args().action
    if action in actions:
        actions[action]()
    elif action == "compare":
        sys.exit(0 if compare() else 1)
    else:
        serve(action)

