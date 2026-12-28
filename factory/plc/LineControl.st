(* Inspection line control: one part at a time is stopped, judged and either released or rejected.

   The vision system advises, this program decides. A part leaves the inspection point only with
   a verdict that carries its own part number, and nothing restarts without Reset then Start. *)
FUNCTION_BLOCK LineControl
VAR_INPUT
  Start : BOOL;
  Stop : BOOL;
  Reset : BOOL;
  EStopOk : BOOL;        (* normally closed contact: FALSE when struck or when the wire breaks *)
  IoFault : BOOL;        (* I/O network lost *)
  InspectEye : BOOL;
  DivertEye : BOOL;
  RejectEye : BOOL;      (* a part has physically entered the reject chute *)
  BeltMoving : BOOL;     (* motor feedback *)
  VisionBeat : INT;      (* changes while the vision system is alive *)
  VerdictId : INT;
  Verdict : INT;         (* 1 good, 2 defect, 3 uncertain *)
  Health : INT;          (* 0 unknown, 1 normal, 2 watch, 3 alarm *)
END_VAR
VAR_OUTPUT
  Belt : BOOL;
  Feed : BOOL;
  Pusher : BOOL;
  PhotoRequest : BOOL;
  PartId : INT;
  State : INT;           (* 0 stopped, 1 run, 2 wait verdict, 3 to diverter, 4 push, 5 fault, 6 emergency *)
  FaultCode : INT;
  GoodCount : INT;
  RejectCount : INT;
  Lamps : INT;           (* bit 0 green, bit 1 amber, bit 2 red *)
END_VAR
VAR CONSTANT
  STOPPED : INT := 0;
  RUNNING : INT := 1;
  WAIT_VERDICT : INT := 2;
  TO_DIVERTER : INT := 3;
  PUSHING : INT := 4;
  FAULT : INT := 5;
  EMERGENCY : INT := 6;

  F_VISION_LOST : INT := 1;
  F_VERDICT_LATE : INT := 2;
  F_UNCERTAIN : INT := 3;
  F_JAM : INT := 4;
  F_UNINSPECTED : INT := 5;
  F_REJECT_UNCONFIRMED : INT := 6;
  F_IO : INT := 7;
  F_MOTOR : INT := 8;
  F_NO_PART : INT := 9;
  F_HEALTH : INT := 10;
END_VAR
VAR
  InspectEdge : R_TRIG;
  DivertEdge : R_TRIG;
  StartEdge : R_TRIG;
  LastBeat : INT;
  BeatStale : TON;
  VerdictLate : TON;
  InspectBlocked : TON;
  DivertBlocked : TON;
  Travel : TON;
  NoConfirm : TON;
  Retract : TON;
  MotorSilent : TON;
  Starved : TON;
  Resume : INT := 1;     (* where Start continues after a stop or a fault *)
  InTransit : INT;       (* parts judged good, between inspection and the diverter eye *)
  Confirmed : BOOL;
  Trip : INT;
END_VAR

InspectEdge(CLK := InspectEye);
DivertEdge(CLK := DivertEye);
StartEdge(CLK := Start);
Trip := 0;

BeatStale(IN := VisionBeat = LastBeat, PT := T#1s);
LastBeat := VisionBeat;

IF RejectEye THEN
  Confirmed := TRUE;     (* also seen while stopped: the part may fall just after a stop *)
END_IF;

CASE State OF
  0:
    IF StartEdge.Q THEN
      IF Resume = WAIT_VERDICT THEN
        IF InspectEye THEN
          PartId := PartId + 1;       (* new number, so the old verdict cannot be reused *)
        ELSE
          Resume := RUNNING;          (* the operator removed the part *)
        END_IF;
      ELSIF Resume = PUSHING AND NOT DivertEye THEN
        IF Confirmed THEN
          RejectCount := RejectCount + 1;
        END_IF;
        Resume := RUNNING;
      END_IF;
      State := Resume;
    END_IF;

  1:
    IF DivertEdge.Q THEN
      IF InTransit > 0 THEN
        InTransit := InTransit - 1;
      ELSE
        Trip := F_UNINSPECTED;
      END_IF;
    END_IF;
    IF InspectEdge.Q AND Trip = 0 THEN
      PartId := PartId + 1;
      State := WAIT_VERDICT;
    ELSIF Health = 3 AND NOT InspectEye THEN
      Trip := F_HEALTH;
    END_IF;

  2:
    IF VerdictId = PartId AND Verdict = 1 THEN
      GoodCount := GoodCount + 1;
      InTransit := InTransit + 1;
      State := RUNNING;
    ELSIF VerdictId = PartId AND Verdict = 2 THEN
      State := TO_DIVERTER;
    ELSIF VerdictId = PartId AND Verdict = 3 THEN
      Trip := F_UNCERTAIN;
    END_IF;

  3:
    IF DivertEdge.Q THEN
      IF InTransit > 0 THEN
        InTransit := InTransit - 1;   (* the good part ahead of the defect *)
      ELSE
        Confirmed := FALSE;
        State := PUSHING;
      END_IF;
    END_IF;

  4:
    IF Retract.Q THEN
      RejectCount := RejectCount + 1;
      State := RUNNING;
    END_IF;
END_CASE;

VerdictLate(IN := State = WAIT_VERDICT, PT := T#3s);
(* Inspection to diverter takes 3.6 s. Past 4.0 s the part is stuck or the eye is blind,
   and the belt must stop before the part can reach the exit. *)
Travel(IN := (State = TO_DIVERTER OR InTransit > 0) AND Belt, PT := T#4s);
NoConfirm(IN := State = PUSHING AND NOT Confirmed, PT := T#2s);
Retract(IN := State = PUSHING AND Confirmed, PT := T#600ms);
InspectBlocked(IN := Belt AND InspectEye, PT := T#2s);
DivertBlocked(IN := Belt AND DivertEye, PT := T#2s);
MotorSilent(IN := Belt AND NOT BeltMoving, PT := T#1s);
Starved(IN := State = RUNNING AND NOT InspectEye, PT := T#12s);

IF State >= RUNNING AND State <= PUSHING THEN
  IF VerdictLate.Q THEN Trip := F_VERDICT_LATE; END_IF;
  IF Travel.Q OR InspectBlocked.Q OR DivertBlocked.Q THEN Trip := F_JAM; END_IF;
  IF NoConfirm.Q THEN Trip := F_REJECT_UNCONFIRMED; END_IF;
  IF Starved.Q THEN Trip := F_NO_PART; END_IF;
  IF MotorSilent.Q THEN Trip := F_MOTOR; END_IF;
  IF BeatStale.Q THEN Trip := F_VISION_LOST; END_IF;
  IF IoFault THEN Trip := F_IO; END_IF;

  IF Trip <> 0 OR Stop OR NOT EStopOk THEN
    Resume := State;     (* an unjudged part is inspected again, a defect is still rejected *)
    IF Trip = F_UNINSPECTED THEN
      Resume := PUSHING;            (* never judged: treated as a defect *)
      Confirmed := FALSE;
    ELSIF Travel.Q THEN
      InTransit := 0;               (* position lost: whatever arrives next is not trusted *)
    END_IF;
  END_IF;
  IF Trip <> 0 THEN
    FaultCode := Trip;
    State := FAULT;
  ELSIF Stop THEN
    State := STOPPED;
  END_IF;
END_IF;

IF NOT EStopOk AND NOT IoFault THEN
  State := EMERGENCY;
ELSIF Reset AND NOT IoFault AND (State = FAULT OR State = EMERGENCY) THEN
  FaultCode := 0;
  State := STOPPED;
END_IF;

Belt := State = RUNNING OR State = TO_DIVERTER;
Feed := State = RUNNING;
Pusher := State = PUSHING AND NOT Confirmed;
PhotoRequest := State = WAIT_VERDICT;

Lamps := 0;
IF Belt OR State = WAIT_VERDICT OR State = PUSHING THEN Lamps := Lamps + 1; END_IF;
IF State = STOPPED OR Health = 2 THEN Lamps := Lamps + 2; END_IF;
IF State >= FAULT THEN Lamps := Lamps + 4; END_IF;
END_FUNCTION_BLOCK
