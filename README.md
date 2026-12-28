# Virtual factory: an inspection line that fails safely

A simulated conveyor line stops each part, asks a vision system for a verdict, then releases the part or rejects it.
The interesting half is what happens when something breaks.

![The line rejects a defect, then stops when the vision program dies](docs/line.gif)

[Same film, sharper, 30 seconds](docs/line.mp4)

## What works today

- PLC program in IEC 61131-3 Structured Text (`factory/plc/`)
- 3D physical simulation in [Open Industry Project](https://github.com/Open-Industry-Project/Open-Industry-Project) (MIT licence, its parts are copied in `factory/parts/`)
- 14 automated acceptance tests: 1 normal run, 1 stop and restart, 12 provoked failures
- 8 mutation checks: remove one protection from the program, and its test must fail

- A Python vision program that learns from good parts only and judges the parts while the line runs (`vision/`, `live/`)
- The same program running on an external controller, [OpenPLC Runtime](https://github.com/Autonomy-Logic/openplc-runtime) v4, wired to the plant over Modbus TCP (28 signals)
- 2 live tests at real speed: a normal run, and one where the vision program is killed

**Not proven yet:** the vision program has only seen drawn bottle caps. Its accuracy on real parts is unknown until real photos are taken.

The 14 fast tests replace the camera with a sensor that reads the colour of the part, so they stay exact and repeatable. The live tests use the vision program.

## Rules the line must never break

1. No defect reaches the exit: checked in all 14 tests.
2. A verdict only counts if it carries the number of the part being judged.
3. A part that was never judged is treated as a defect.
4. Nothing restarts without Reset, then Start.

## Failures covered

| Test | Failure | Reaction |
|---|---|---|
| 01 | Vision program dies | Stop within about 1 s |
| 02 | Vision alive but silent | Stop after 3 s |
| 03 | Verdict for another part | Ignored, then stop |
| 04 | Vision unsure | Stop, a person decides |
| 05 | Inspection eye blind | Unjudged part stopped, then rejected |
| 06 | Part jammed | Stop; the part is no longer trusted |
| 07 | Pusher dead | Stop, rejection retried after restart |
| 08 | Belt motor dead | Stop within about 1 s |
| 09 | I/O network lost | Stop, Reset refused until it returns |
| 10 | Emergency stop while rejecting | Stop, rejection finished after restart |
| 12 | Diverter eye blind | Belt stops before the exit |
| 13 | Vibration alarm | Stop between two parts |

## Run it

Needs Node.js, Python 3 and Git (Git Bash on Windows).

```sh
bash setup.sh        # simulator, pinned version
bash check.sh        # wiring, layout, 14 tests
python mutate.py     # do the tests really catch a missing protection?

pip install -r requirements.txt
python vision/train.py --synthetic   # learn from drawn caps
python live/test_live.py             # vision and line together, about a minute
```

With [OpenPLC Runtime 4.4.1](https://github.com/Autonomy-Logic/openplc-runtime/releases) for Windows installed:

```sh
node live/openplc.mjs                # the line driven by the external controller, about 2 minutes
```

With real parts, such as drinks cans seen from above:

```sh
python vision/check.py folder        # a few trial photos: is the part found, is there glare?
python vision/train.py data/raw      # one folder per can: data/raw/can1/good, data/raw/can1/defect
```

Each can is judged by a model that never saw it. Turning one can ten times is still one can.

## Known limits

- Simulation only: no real machine, and the emergency stop is not a certified safety function.
- On OpenPLC, one scenario is tested: sorting, then the loss of the vision program. The other failures, and a cut of the Modbus link itself, are tested only inside the simulator or not yet.
- After test 12 the position of the defect is unknown. An operator must remove it before restarting; the program cannot check that they did.

## How it was built

I set the goals and direct the project; AI agents write the code, the scene and the tests.
Every claim above comes from a command you can run.
