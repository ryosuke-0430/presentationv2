"""Run from a clean pre-demo tree: python -m tests.rehearse [--asgi [--pipe-wakeup]]."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from scripts import demo

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asgi", action="store_true")
    parser.add_argument("--pipe-wakeup", action="store_true")
    parser.add_argument("--evidence", type=Path, help="New directory for UTF-8 logs")
    args = parser.parse_args()
    if args.pipe_wakeup and (not args.asgi or os.name != "nt"):
        parser.error("--pipe-wakeup requires --asgi on Windows")
    if any((demo.APP_B / name).exists() for name in demo.FILES.values()):
        raise SystemExit("Start with B absent. Review existing files before reset-b.")
    evidence = args.evidence or Path(tempfile.mkdtemp(prefix="reuse-demo-"))
    if args.evidence:
        evidence.mkdir(parents=True, exist_ok=False)
    evidence = evidence.resolve()
    print(f"Evidence directory: {evidence}",flush=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", DEMO_PYTHON=sys.executable)
    py = sys.executable
    npm = shutil.which("npm.cmd" if os.name=="nt" else "npm")
    if not npm:
        raise SystemExit("npm is required")
    mode = (["--asgi"] if args.asgi else []) + (["--pipe-wakeup"] if args.pipe_wakeup else [])
    steps = []
    def execute(label, command, timeout=90):
        start=time.monotonic()
        with (evidence / (label+".log")).open("wb") as log:
            result=subprocess.run(command,cwd=demo.ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        steps.append({"step":label,"exit":result.returncode,"seconds":round(time.monotonic()-start,2)})
        print(label, result.returncode, flush=True)
        result.check_returncode()
    def launch(stack,label,which):
        def stop(p):
            if p.poll() is None:
                p.terminate()
                try: p.wait(8)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        for i,cmd in enumerate(demo.service_commands(which)):
            log=stack.enter_context((evidence/f"{label}-service-{i}.log").open("wb"))
            child=subprocess.Popen(cmd,cwd=demo.ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            stack.callback(stop,child)
    def ready(url):
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            try:
                with urlopen(url,timeout=2) as response:
                    if response.status==200:return
            except OSError:
                time.sleep(.25)
        raise RuntimeError("Service readiness timed out: "+url)
    success=False
    try:
        if not args.asgi:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1",0))
                probe.listen()
                with socket.create_connection(probe.getsockname(),timeout=2):
                    pass
        execute("unit",[py,"-m","unittest","discover","-s","tests","-v"])
        execute("view-build",[npm,"run","build:view"])
        execute("a-build",[npm,"run","build:a"])
        for cycle in (1,2):
            prefix=f"round-{cycle}-"
            execute(prefix+"baseline",[py,"scripts/demo.py","baseline"])
            with ExitStack() as stack:
                if not args.asgi:
                    launch(stack,prefix+"mcp","mcp")
                    launch(stack,prefix+"a","a")
                    ready("http://127.0.0.1:8001/health")
                    ready("http://127.0.0.1:5173/")
                execute(prefix+"a-alone",["node","tests/browser.mjs","--only-a",*mode])
                # Presentation stage 1: App B's screen wired to the shared search only.
                execute(prefix+"create-b-search",[py,"scripts/demo.py","create-b-search"])
                stack.callback(demo.reset)
                execute(prefix+"compare-search",[py,"scripts/demo.py","compare"])
                if not args.asgi:
                    with ExitStack() as stage1:
                        launch(stage1,prefix+"b-search","b")
                        ready("http://127.0.0.1:8002/health")
                        ready("http://127.0.0.1:5174/")
                        execute(prefix+"browser-search",["node","tests/browser.mjs","--search-only"])
                # Stage 2: add the new feature on top of stage 1.
                execute(prefix+"create-b",[py,"scripts/demo.py","create-b"])
                execute(prefix+"b-build",[npm,"run","build:b"])
                if not args.asgi:
                    launch(stack,prefix+"b","b")
                    deadline=time.monotonic()+25
                    while True:
                        try:
                            with socket.create_connection(('127.0.0.1',9001),timeout=1): break
                        except OSError:
                            if time.monotonic()>deadline: raise
                            time.sleep(.25)
                    ready("http://127.0.0.1:8002/health")
                    ready("http://127.0.0.1:5174/")
                execute(prefix+"integration",[py,"-m","tests.integration",*mode])
                execute(prefix+"browser",["node","tests/browser.mjs",*mode])
                execute(prefix+"compare",[py,"scripts/demo.py","compare"])
            assert not any((demo.APP_B/n).exists() for n in demo.FILES.values())
            steps.append({"step":prefix+"reset","absent":True})
        success=True
    finally:
        report={"mode":"ASGI + browser relay" if args.asgi else "loopback TCP","ok":success,
                "finishedUTC":datetime.now(timezone.utc).isoformat(),"steps":steps}
        (evidence/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    main()

