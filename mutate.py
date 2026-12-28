"""Removes one protection at a time from the PLC program: the matching test must then fail."""
import os, pathlib, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).parent
MUTANTS = [
    ("01-vision-dead", "IF BeatStale.Q THEN", "IF FALSE THEN"),
    ("02-vision-mute", "IF VerdictLate.Q THEN", "IF FALSE THEN"),
    ("03-wrong-part", "VerdictId = PartId AND", ""),
    ("05-inspection-eye-blind", "Trip := F_UNINSPECTED;", ""),
    ("07-pusher-dead", "IF NoConfirm.Q THEN", "IF FALSE THEN"),
    ("08-belt-motor-dead", "IF MotorSilent.Q THEN", "IF FALSE THEN"),
    ("09-network-loss", "IF IoFault THEN", "IF FALSE THEN"),
    ("12-diverter-eye-blind", "IF Travel.Q OR", "IF"),
]


def run(mutant):
    name, old, new = mutant
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "factory"
        shutil.copytree(ROOT / "factory", copy, ignore=shutil.ignore_patterns("shots"))
        program = copy / "plc" / "LineControl.st"
        text = program.read_text(encoding="utf-8")
        assert old in text, old
        program.write_text(text.replace(old, new), encoding="utf-8")
        cmd = f'npm run -s test-project -- "{copy.as_posix()}" --test {name}.test.json'
        code = subprocess.run(cmd, cwd=ROOT / ".oip", shell=True, capture_output=True).returncode
    return name, code  # 1 = the test failed as it should, 0 = protection not covered, 3 = could not run


with ThreadPoolExecutor(3) as pool:
    results = list(pool.map(run, MUTANTS))
for name, code in results:
    print({1: "caught  ", 0: "MISSED  "}.get(code, f"ERROR {code} "), name)
sys.exit(any(code != 1 for _, code in results))
