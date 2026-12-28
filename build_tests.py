"""Writes the acceptance tests: one normal run and one file per provoked failure."""
import json, pathlib

OUT = pathlib.Path(__file__).parent / "factory" / "tests"
START, WAIT, DIVERT, PUSH, FAULT, EMERGENCY, STOPPED = 1, 2, 3, 4, 5, 6, 0


def press(tag, at):
    return [{"at": at, "tag": tag, "value": True}, {"at": round(at + 0.2, 2), "tag": tag, "value": False}]


def hold(tag, at, until):
    return [{"at": at, "tag": tag, "value": True}, {"at": until, "tag": tag, "value": False}]


def at(t, tag, value):
    return {"at": t, "tag": tag, "equals": value}


def reached(tag, value, start, until):
    return {"eventually": True, "from": start, "until": until, "tag": tag, "equals": value}


def always(tag, value, start, until):
    return {"always": True, "from": start, "until": until, "tag": tag, "equals": value}


# What must stay true whatever breaks. Zones are where the parts physically are, not what the program believes.
EXIT = {"min": [5.0, 0.8, -0.5], "max": [5.2, 1.5, 0.5]}
NO_DEFECT_OUT = {"always": True, "max": 0, "probe": {"count": {"zone": EXIT, "color": "red"}}}
CHUTE = {"min": [3.2, 0, 0.55], "max": [4.6, 0.75, 1.5]}
NO_GOOD_REJECTED = {"always": True, "max": 0, "probe": {"count": {"zone": CHUTE, "color": "#ffffff"}}}


def test(name, title, duration, checks, inputs=(), faults=(), uses=(), invariants=(NO_DEFECT_OUT,)):
    spec = {"name": title, "duration": duration, "inputs": press("Start", 0.5) + list(inputs)}
    if faults:
        spec["faults"] = list(faults)
    if uses:
        spec["uses"] = list(uses)
    spec["checks"] = list(checks) + list(invariants)
    (OUT / f"{name}.test.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


def recovers(reset, back, end):
    """After Reset the line waits for Start, then produces again."""
    return press("ResetPb", reset) + press("Start", back), [
        at(round(back - 0.1, 2), "State", STOPPED), at(round(back - 0.1, 2), "BeltRun", False),
        at(end, "FaultCode", 0)]


def failure(name, title, code, trip_by, trip_from, reset, end, checks=(), inputs=(), faults=(), uses=()):
    """The line trips with the right code, stays down until Reset then Start, and produces again."""
    restart, back = recovers(reset, reset + 1, end)
    test(name, title, end, [
        reached("FaultCode", code, trip_from, trip_by),
        always("BeltRun", False, trip_by, reset + 0.9), always("FaultCode", code, trip_by, reset - 0.1),
        *back, *checks], inputs=list(inputs) + restart, faults=faults, uses=uses)


def least(t, tag, value):
    return {"at": t, "tag": tag, "min": value}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.test.json"):
        old.unlink()

    test("00-normal", "Good parts leave, defects are rejected", 60, [
        always("FaultCode", 0, 0, 60),
        {"at": 60, "tag": "GoodCount", "min": 4}, {"at": 60, "tag": "RejectCount", "min": 2},
        {"at": 60, "tag": "BinCount", "equals": {"tag": "RejectCount"}},
        {"eventually": True, "tag": "ExitCount", "min": 3},
    ], invariants=(NO_DEFECT_OUT, NO_GOOD_REJECTED))

    failure("01-vision-dead", "Vision program dies", 1, 8.5, 7, 15, 45, [least(45, "GoodCount", 4)],
            inputs=hold("SimDead", 7, 14))
    failure("02-vision-mute", "Vision is alive but never answers", 2, 8, 4, 13, 40, [least(40, "GoodCount", 3)],
            inputs=hold("SimMute", 3, 12))
    failure("03-wrong-part", "Verdict carries another part's number", 2, 8, 4, 13, 40, [least(40, "GoodCount", 3)],
            inputs=hold("SimWrongId", 3, 12))
    failure("04-uncertain", "Vision is not sure: a person decides", 3, 10.3, 9, 14, 20, [least(20, "GoodCount", 2)],
            inputs=[{"at": 8, "tag": "PartColour", "value": 3}, {"at": 13, "tag": "PartColour", "value": 0}])
    failure("05-inspection-eye-blind", "A defect passes the blind inspection eye", 5, 19.2, 16, 21, 45,
            [least(45, "BinCount", 1)],
            faults=[{"at": 12, "until": 19, "part": "inspect_eye", "kind": "sensorStuck", "value": False}])

    first, _ = recovers(14, 15, 0)
    second, back = recovers(22, 23, 50)
    test("06-jam", "A part jams, then is no longer trusted", 50, [
        reached("FaultCode", 4, 5, 9), always("BeltRun", False, 9, 14.9),
        reached("FaultCode", 5, 15, 20), always("BeltRun", False, 20, 22.9),
        *back, least(50, "BinCount", 1)], inputs=first + second,
        faults=[{"at": 5, "until": 13, "kind": "jam", "zone": {"min": [2.9, 0.8, -0.5], "max": [3.3, 1.4, 0.5]}}])

    failure("07-pusher-dead", "Pusher does not move", 6, 21.3, 18, 25, 50, [least(50, "BinCount", 1)],
            faults=[{"at": 15, "until": 24, "part": "pusher", "kind": "actuatorDead"}])
    failure("08-belt-motor-dead", "Belt motor trips", 8, 7.6, 6, 12, 45, [least(45, "GoodCount", 3)],
            faults=[{"at": 6, "until": 11, "part": "belt", "kind": "actuatorDead"}])
    failure("09-network-loss", "I/O network drops while rejecting", 7, 19.2, 18.9, 24, 50, [least(50, "BinCount", 1)],
            inputs=press("ResetPb", 20), faults=[{"at": 18.9, "until": 22, "kind": "commsLoss", "statusTag": "IoFault"}])

    restart, back = recovers(24, 25, 50)
    test("10-estop-while-rejecting", "Emergency stop during a rejection", 50, [
        reached("State", EMERGENCY, 18.9, 19.1), always("BeltRun", False, 19.1, 24.9),
        always("PusherOut", False, 19.1, 24.9), *back, least(50, "BinCount", 1)],
        inputs=press("ResetPb", 20) + restart, uses=[{"at": 18.9, "part": "estop"}, {"at": 22, "part": "estop"}])

    test("11-stop-and-restart", "Normal stop with a defect on the belt", 45, [
        always("FaultCode", 0, 0, 45), always("BeltRun", False, 16.7, 19.9), least(45, "BinCount", 1),
        {"at": 45, "tag": "BinCount", "equals": {"tag": "RejectCount"}}],
        inputs=press("StopPb", 16.5) + press("Start", 20), invariants=(NO_DEFECT_OUT, NO_GOOD_REJECTED))

    test("12-diverter-eye-blind", "Defect lost: the belt stops before the exit", 40, [
        reached("FaultCode", 4, 18, 19.6), always("BeltRun", False, 19.6, 40)],
        faults=[{"at": 14, "part": "divert_eye", "kind": "sensorStuck", "value": False}])
    failure("13-machine-health", "Vibration alarm stops the line between two parts", 10, 6.5, 6, 12, 45,
            [least(45, "GoodCount", 3)],
            inputs=[{"at": 6, "tag": "Health", "value": 3}, {"at": 11, "tag": "Health", "value": 1}])


if __name__ == "__main__":
    main()
