(* Stand-in for the camera, for automatic tests only. It reads the part colour (red = defect,
   blue = uncertain) and answers after 250 ms. The Sim inputs reproduce a failing vision system.
   In live runs ExternalVision is TRUE and the Python vision program answers instead. *)
FUNCTION_BLOCK VisionSim
VAR_INPUT
  Request : BOOL;
  PartId : INT;
  Colour : INT;          (* 1 red, 3 blue, 0 anything else *)
  Dead : BOOL;
  Mute : BOOL;           (* alive but never answers *)
  WrongId : BOOL;        (* answers for the previous part *)
END_VAR
VAR_OUTPUT
  Beat : INT;
  VerdictId : INT;
  Verdict : INT;
END_VAR
VAR
  Tick : TON;
  Think : TON;
END_VAR

Tick(IN := NOT Tick.Q AND NOT Dead, PT := T#200ms);
IF Tick.Q THEN
  Beat := (Beat + 1) MOD 1000;
END_IF;

Think(IN := Request AND NOT Dead AND NOT Mute, PT := T#250ms);
IF Think.Q THEN
  VerdictId := PartId;
  IF WrongId THEN
    VerdictId := PartId - 1;
  END_IF;
  Verdict := 1;
  IF Colour = 1 THEN Verdict := 2; END_IF;
  IF Colour = 3 THEN Verdict := 3; END_IF;
END_IF;
END_FUNCTION_BLOCK
