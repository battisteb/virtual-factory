"""Two live runs at real speed with the real vision program: a normal one, and one where it is killed."""
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from build_tests import NO_DEFECT_OUT, NO_GOOD_REJECTED, always, reached  # noqa: E402

ROOT = pathlib.Path(__file__).parents[1]
CASES = {
    "normal": (24, None, [always("FaultCode", 0, 0, 24), {"at": 24, "tag": "GoodCount", "min": 2},
                          {"at": 24, "tag": "BinCount", "equals": 1}, NO_DEFECT_OUT, NO_GOOD_REJECTED]),
    "vision killed": (20, 8, [always("FaultCode", 0, 0, 7.5), {"at": 7.5, "tag": "GoodCount", "equals": 1},
                           reached("FaultCode", 1, 7.5, 11), always("BeltRun", False, 11, 20)]),
}


def run(name, port, results):
    seconds, kill_at, checks = CASES[name]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(checks, f)
    line = subprocess.Popen(["node", "live/factory.mjs", str(seconds), str(port), f.name], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    vision = subprocess.Popen([sys.executable, "vision/serve.py", "--port", str(port), "--source", "synthetic"],
                              cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log = []
    for text in line.stdout:
        log.append(text.rstrip())
        if kill_at and text.startswith("running"):
            threading.Timer(kill_at, vision.kill).start()
    code = line.wait()
    vision.kill()
    pathlib.Path(f.name).unlink()
    results[name] = (code, log, vision.stdout.read())


sys.stdout.reconfigure(encoding="utf-8")
results = {}
threads = [threading.Thread(target=run, args=(name, 5601 + i, results)) for i, name in enumerate(CASES)]
for t in threads:
    t.start()
    time.sleep(0.5)
for t in threads:
    t.join()
for name, (code, log, vision) in results.items():
    print(f"== {name}: {'passed' if code == 0 else 'FAILED'}", *log, "vision:", vision, sep="\n  ")
sys.exit(any(code for code, *_ in results.values()))
