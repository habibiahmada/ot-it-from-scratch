# Filler FX-200 Operator and Maintenance Manual

> Fictional manual written for the ot-it-from-scratch lessons. The FX-200, its
> alarm codes and its values do not belong to any real manufacturer.

## 1. Machine overview

The FX-200 is a rotary filling and capping machine for 500 ml PET bottles. Bottles enter on the infeed conveyor, pass the light sensor that counts them, are filled by 12 volumetric nozzles, and leave through the capping head. The rated speed is 60 bottles per minute, which is an ideal cycle time of 1.0 second per bottle. The control panel shows the bottle count, the motor temperature and the active alarm.

## 2. Start-up procedure

Check that compressed air pressure is between 6.0 and 7.0 bar on the gauge next to the main valve. Check that the product tank level is above the minimum mark. Close all guard doors; the machine will not start with a door open. Press RESET to clear old alarms, then press START. The conveyor run command turns on and the first bottles reach the nozzles after about 20 seconds.

## 3. Alarm A12: low air pressure

Alarm A12 appears when compressed air pressure drops below 5.5 bar for more than 3 seconds. Low pressure makes the capping head and the reject pusher too weak. Check the main air valve and the plant compressor. Check the air hose to the capping head for leaks; a hissing sound near the quick coupling is the most common cause. The machine stops at the end of the current cycle and restarts with RESET and START once pressure is above 6.0 bar.

## 4. Alarm A17: fill level low

Alarm A17 appears when the vision check or the weight check finds three under-filled bottles in a row. The usual cause is a dripping or blocked nozzle. Stop the machine, open the nozzle guard and inspect the nozzle O-rings for cuts. Replace a damaged O-ring with part FX-OR-12. Run 10 bottles in manual mode and weigh them before returning to automatic mode.

## 5. Alarm A21: capper torque fault

Alarm A21 appears when the capping head cannot reach the set torque of 1.8 N·m or exceeds 2.6 N·m. Too little torque leaves the cap loose or tilted; too much torque cracks the cap. The most common cause is worn gripper inserts in the capping chuck, which slip on the cap. Other causes are caps from a new supplier lot with a different size, and low air pressure (see alarm A12). Fix: stop the machine, lock out the capping head, and check the gripper inserts. Replace inserts every 400 operating hours or when the rubber surface is shiny and smooth. After replacing, run the torque test in section 9. Repeated A21 alarms within one shift usually mean the inserts are worn out, not that the sensor is faulty.

## 6. Alarm A30: conveyor jam

Alarm A30 appears when the infeed light sensor stays blocked for more than 2 seconds, which means a bottle is stuck or has fallen over. The conveyor run command is switched off automatically. Remove the fallen bottle by hand only after pressing STOP. Check the guide rails: rails set too narrow for the bottle size cause repeated jams after a changeover.

## 7. Alarm A40: motor over-temperature

Alarm A40 appears when the main drive motor temperature exceeds 70.0 °C. The normal running temperature is 40 to 55 °C. A slow rise over several days usually means the cooling fan filter is blocked or the gearbox needs oil. Clean the fan filter weekly. If the temperature is above 60 °C during normal running, plan a maintenance stop before it reaches the alarm level.

## 8. Changeover between bottle sizes

A changeover from 500 ml to 1000 ml bottles takes 25 minutes when done by a trained operator. Steps: empty the product tank, swap the star wheels, adjust the guide rails, change the capping chuck size, and set the fill volume on the panel. Record the changeover as planned downtime with reason code CHANGEOVER. A changeover longer than 40 minutes should be reported to the shift leader with the cause.

## 9. Capping torque test

Use the torque tester at the inspection table. Cap 5 bottles in manual mode and measure the removal torque of each. All values must be between 1.6 and 2.4 N·m. If any value is outside this range, check the gripper inserts and the air pressure again before restarting production.

## 10. Daily and weekly maintenance

Daily: wipe the nozzles, check the air pressure, empty the reject bin and record the number of rejected bottles. Weekly: clean the motor fan filter, check the gripper inserts for wear, lubricate the star wheel bearings with food-grade grease. Every 400 operating hours: replace the gripper inserts in the capping chuck.

## 11. Cleaning in place (CIP)

Run the CIP program at the end of each production day and after every product change. CIP takes 35 minutes: 5 minutes water rinse, 20 minutes caustic wash at 75 °C, 10 minutes final rinse. Record CIP as planned downtime with reason code CIP.

## 12. Reject station

Bottles that fail the cap inspection camera or the fill check are pushed off the conveyor by a pneumatic pusher into the reject bin. Each push adds 1 to the reject counter on the panel. If the reject counter rises quickly, look at the active alarms first: a rise in rejects together with alarm A21 points to the capping head.
