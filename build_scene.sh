#!/usr/bin/env bash
# Rebuilds factory/scene.json from scratch with the simulator's own commands.
set -e
cd "$(dirname "$0")"; P="$PWD/factory"; command -v cygpath >/dev/null && P="$(cygpath -m "$P")"
rm -rf factory/scene.json factory/project.json factory/parts
cd .oip
npm run -s add-part -- "$P" \
 oip.belt-conveyor --id belt --at 0,0.8,0 --params 'segments=[[6,0]],width=0.8,speed=0.5,fpmUnits=false,runTag=BeltRun,runningTag=BeltMoving,guardOpenings=[[3.4,4.6,1]]' \
 oip.box-spawner --id feeder --at 0.4,1.0,0 --params 'boxesPerMinute=12,keepSpacing=true,length=0.3,width=0.3,height=0.3,mass=2,runTag=FeedRun,boxColors=#ffffff,#ffffff,#ff0000' \
 oip.diffuse-sensor --id inspect_eye --at 2.5,0.83,-0.5 --params 'maxRange=0.9,tag=InspectEye' \
 oip.color-sensor --id colour_eye --at 2.4,0.83,-0.5 --params 'maxRange=0.9,colorTag=PartColour' \
 oip.diffuse-sensor --id divert_eye --at 4.3,0.83,-0.5 --params 'maxRange=0.9,tag=DivertEye' \
 oip.diverter --id pusher --at 4.0,0.6,-1.55 --rot 180 --params 'tag=PusherOut,divertDistance=0.9,divertTime=0.5' \
 oip.diffuse-sensor --id reject_eye --at 3.4,0.65,0.68 --rot 90 --params 'maxRange=1.4,tag=RejectEye' \
 oip.despawner --id reject_bin --at 4.1,0,0.95 --params 'length=1.2,width=0.8,height=0.3,countTag=BinCount' \
 oip.despawner --id good_exit --at 6.6,0,0 --params 'length=0.9,width=1,height=0.7,countTag=ExitCount' \
 oip.push-button --id estop --at 1.6,0.72,0.47 --params 'emergencyStop=true,tag=EStopOk' \
 oip.stack-light --id lights --at 2.9,0.8,-0.6 --params 'tag=Lamps'

npm run -s set-program -- "$P" "$P/plc/LineControl.st" "$P/plc/VisionSim.st" "$P/plc/Main.st"
