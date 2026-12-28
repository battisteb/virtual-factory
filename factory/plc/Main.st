PROGRAM Main
VAR_INPUT
  Start : BOOL;
  StopPb : BOOL;
  ResetPb : BOOL;
  EStopOk : BOOL;
  IoFault : BOOL;
  InspectEye : BOOL;
  DivertEye : BOOL;
  RejectEye : BOOL;
  BeltMoving : BOOL;
  PartColour : INT;
  ExternalVision : BOOL;
  ExtBeat : INT;
  ExtVerdictId : INT;
  ExtVerdict : INT;
  Health : INT;
  SimDead : BOOL;
  SimMute : BOOL;
  SimWrongId : BOOL;
END_VAR
VAR_OUTPUT
  BeltRun : BOOL;
  FeedRun : BOOL;
  PusherOut : BOOL;
  PhotoRequest : BOOL;
  PartId : INT;
  State : INT;
  FaultCode : INT;
  GoodCount : INT;
  RejectCount : INT;
  Lamps : INT;
END_VAR
VAR
  Camera : VisionSim;
  Line : LineControl;
  Beat : INT;
  Id : INT;
  Answer : INT;
END_VAR

Camera(Request := PhotoRequest, PartId := PartId, Colour := PartColour,
       Dead := SimDead, Mute := SimMute, WrongId := SimWrongId);
IF ExternalVision THEN
  Beat := ExtBeat; Id := ExtVerdictId; Answer := ExtVerdict;
ELSE
  Beat := Camera.Beat; Id := Camera.VerdictId; Answer := Camera.Verdict;
END_IF;

Line(Start := Start, Stop := StopPb, Reset := ResetPb, EStopOk := EStopOk, IoFault := IoFault,
     InspectEye := InspectEye, DivertEye := DivertEye, RejectEye := RejectEye,
     BeltMoving := BeltMoving, VisionBeat := Beat, VerdictId := Id, Verdict := Answer,
     Health := Health);

BeltRun := Line.Belt;
FeedRun := Line.Feed;
PusherOut := Line.Pusher;
PhotoRequest := Line.PhotoRequest;
PartId := Line.PartId;
State := Line.State;
FaultCode := Line.FaultCode;
GoodCount := Line.GoodCount;
RejectCount := Line.RejectCount;
Lamps := Line.Lamps;
END_PROGRAM
