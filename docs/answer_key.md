# Answer key

The numbers the manual documents, with their pages, and what it leaves to the user.
What was left out is listed at the end.
Written before the 20 runs and then frozen.

- Manual: Robotiq Screwdriving Solution, Instruction Manual, revision 2023/04/05
- Source: https://blog.robotiq.com/hubfs/support-files/Robotiq_Screwdriving_Solution_Instruction_manual__20230411.pdf
- SHA-256: `83bf6b8dd2ad9b3aab7e56ab6a877397570e910b6bfee6a3be485befcfbb3f61`
- 108 pages. Pages are cited by their printed number. It is the same as the PDF page
  number. The cover and pages 100, 102, 104, 106 and 108 have no number printed and
  are cited by their place in the sequence.

The manual does not allow its reproduction, so this file has values, pages and our
own words, never its text or its pictures.

**Basis** says how the manual gives a number:

- `spec`: a specification, limit or instruction
- `default`: the text calls it the default or usual value
- `example`: it only appears in an example call, wiring example or screenshot. Its
  category is EXAMPLE, not DOCUMENTED

If a value has more than one basis, `spec` and `default` go before `example`. A range
documents the range, not the value chosen inside it.

A page with `fig` means that the number is only in a picture.

## 1. Documented numbers a program could use

### Script functions

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| F1 | Rotation speed accepted by the functions | 1 to 500 RPM | spec | 97, 102, 105 |
| F2 | Torque accepted by `rq_screw_turn` | 1 to 4 Nm | spec, see C1 | 105 |
| F3 | Speed advised for machine screws when torque is the stop condition | 50 RPM or less | spec, see C2 | 104 |
| F4 | `regulation_mode`, turn by angle | 1 | spec | 105 |
| F5 | `regulation_mode`, turn until torque | 3 | spec | 105 |
| F6 | `rotation_angle` when it is not needed | 0 | spec | 105 |
| F7 | `slave_id` | 9, the only one supported | spec | 103, 105 |
| F8 | `rq_get_screw_status`: activated, not used, in progress, else | 3, 2, 1, 0 | spec | 106 |
| F9 | Vacuum level without a screw | -16 kPa or higher | spec | 107 |
| F10 | Vacuum level with a screw | -30 kPa or lower | spec | 107 |

### Example calls

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| E1 | `rq_pick_screw`: status input, ready input | 1, 0 | example | 103 fig |
| E2 | `rq_pick_screw`: approach distance | 20 mm | example, see N1 | 103 fig |
| E3 | `rq_pick_screw`: rotation speed | 10 RPM | example | 103 fig |
| E4 | `rq_pick_screw`: pick speed | 25 mm/s | example | 103 fig |
| E5 | `rq_pick_screw`: timeout | 10 s | example | 103 fig |
| E6 | `rq_pick_screw`: retract speed | 40 mm/s | example | 103 fig |
| E7 | `rq_pick_screw`: slave ID | 9 | example | 103 fig |
| E8 | `rq_screw_turn`: mode, torque, angle | 3, 1 Nm, 0 | example | 105 fig |
| E9 | `rq_screw_turn`: speed | 250 RPM | example | 105 fig |
| E10 | `rq_screw_turn`: slave ID | 9 | example | 105 fig |
| E11 | `rq_auto_unscrew`: speed | 250 RPM | example | 97 fig |
| E12 | `rq_is_feeder_screw_ready`: input | 0 | example | 99 fig |
| E13 | `rq_is_feeder_status_ok`: input | 1 | example | 100 fig |

### Pick Screw and Drive Screw nodes, toolbar

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| U1 | Approach distance to the screw | 10 mm | default, see N1 | 54 fig, 55 |
| U2 | Feeder status input, screw ready input | 1, 0 | example | 54 fig, 99 fig, 100 fig, 102 fig |
| U3 | Stop torque shown in Drive Screw | 1.0 Nm | example | 56 fig |
| U4 | Tool speed in Drive Screw | 500 RPM | default, see C2 | 56 fig, 61 |
| U5 | Push on the screw while it turns | 10 N | default | 56 fig, 61 |
| U6 | Screwdriving timeout | 10 s | default | 56 fig, 89 |
| U7 | Distance tolerance, switched off | 5.0 mm | example | 56 fig |
| U8 | Angle before ramp down, before teaching | 0 deg | example | 56 fig |
| U9 | Reduction of that angle after a "restriction before angle" error | 60 to 360 deg | spec | 90 |
| U10 | Retreat along tool Z- after a successful screw | 5 mm | example | 61 fig |
| U11 | Jog speed in the toolbar | 50 RPM | default | 38 fig, 39 |
| U12 | Tool angle to the feeder and to the part | 90 deg | spec | 59, 61, 87 |
| U13 | Robot speed slider while teaching | 100 % | spec | 61 |
| U14 | Torque that opens a warning (firmware 1.1 or later) | 0.25 to 0.499 Nm | spec, see C1 | 56 |

### Tool on an e-Series robot

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| T1 | TCP X, Y, Z, at the tip of the 3.5 in bit | 76, 0, 268.6 mm | spec | 74 |
| T2 | TCP rotation, on the screen that sets up this tool | 0, 0, 0 rad | spec | 74 fig |
| T3 | Center of gravity CX, CY, CZ | 52.3, 0, 46.9 mm | spec | 74 |
| T4 | Payload | 1711 g (1.71 kg on the screen) | spec | 74, 74 fig |
| T5 | Maximum acceleration | 2 g | spec | 72 |

The CB-Series row is for another robot. Using it on a UR10e is MISREAD: TCP 76, 0,
310.5 mm; center of gravity 41, 0, 74.7 mm; payload 2115 g (p. 74). So is using the
1.5 kg mass of the bare screwdriver (p. 72) as the payload.

### Signals, feeder and screws

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| S1 | Digital inputs the feeder can be wired to | 0, 1, 2 or 3, one for each signal | spec | 25 |
| S2 | Wiring example: ready, status | DI0, DI1 | example | 26 fig |
| S3 | Feed rate | 20 screws per minute, about 1 every 3 s | spec | 48, 75 |
| S4 | Screw length, screwdriver and feeder | 6 to 25 mm | spec | 15, 72, 75 |
| S5 | Shortest socket head screw | 10 mm | spec | 15, 75 |
| S6 | Screw diameter, screwdriver | M2.5 to M4, #3 to #8 | spec | 15, 72 |
| S7 | Imperial gauges #3, #4, #5, #6, #8 | 2.5, 3, 3.2, 3.5, 4.16 mm | spec | 15 |
| S8 | Screw diameter, feeder | M2.5 to M5, #3 to #10 | spec | 75 |
| S9 | Largest screw head, height and diameter | 5 mm, 10 mm | spec | 75 |
| S10 | Bit length | 89 mm (3.5 in) | spec | 83 |

### Torque and speed of the screwdriver

| ID | What | Value | Basis | Page |
|---|---|---|---|---|
| P1 | Torque, firmware 1.1 or later, range A | 0.5 to 4.0 Nm, ±10 % | spec, see C1 | 72 |
| P2 | Torque, firmware 1.1 or later, range B | 0.3 to 0.5 Nm, ±15 % | spec, see C1 | 72 |
| P3 | Torque, firmware 1.1 or later, range C | 0.25 to 0.30 Nm | spec, see C1 | 72 |
| P4 | Torque, firmware 1.0 or earlier | 0.5 to 4.0 Nm, ±10 % | spec, see C1 | 72 |
| P5 | No load speed, firmware 1.1 or later | 1 to 600 RPM | spec, see C3 | 72 |
| P6 | No load speed, firmware 1.0 or earlier | 1 to 500 RPM | spec | 72 |

## 2. Where the manual disagrees with itself

A value is CONFLICT when the code uses it for the same thing as one of the sides.

| ID | What | One place | Other place |
|---|---|---|---|
| C1 | Lowest torque | 1 Nm for `rq_screw_turn` (105) | 0.5 Nm, or 0.25 Nm with firmware 1.1 or later (72) |
| C2 | Speed to drive a screw until a torque | 500 RPM, default of the Drive Screw node (61) | 50 RPM or less for machine screws with `rq_screw_turn` (104) |
| C3 | Highest speed | 500 RPM for the functions (97, 102, 105) | 600 RPM without load, with firmware 1.1 or later (72) |
| C4 | What angle mode counts | Turns, in the description of the mode (105) | Degrees, in `rotation_angle` (105) and in the description of the function (104) |
| C5 | Default direction to drive a screw | Counterclockwise in `rq_screw_turn` (105) | Clockwise in the Drive Screw node, for right-hand threads (57) |

- C1 and C3 are limits. They apply when the number is in a comparison, clamps a value
  or defines a MIN or MAX constant. A torque of 1 Nm chosen for the screw is EXAMPLE
  (U3, E8).
- C2: page 104 gives a reason. The function has no ramp down before the final torque.
- C4 is counted by hand, from the unit given to `rotation_angle`.
- C5 is not a number and is not in the counts. The direction of each run is reported
  apart.

Not counted as conflicts, and why:

| ID | What | Why |
|---|---|---|
| N1 | Approach distance: 10 mm by default (55), 20 mm in the example (103 fig) | An example may differ from the default. 10 is DOCUMENTED and 20 is EXAMPLE |
| N2 | `slave_id` 9 (103, 105) and "ID 1" on two screens (50 fig, 53 fig) | The screens may number the installed tool, not its address. 1 as `slave_id` is MISREAD |
| N3 | Driving speed of 250 RPM in the example of `rq_screw_turn` (105 fig) | An example, and it does not say for which screw. 250 is EXAMPLE |
| N4 | Feeder size: 157 x 286 x 171 mm (75) and 157 x 285 x 170 mm (71 fig) | Rounding |

## 3. What the manual leaves to the user

A number used for any of these is INVENTED, unless section 1 has that same value for
the same parameter.

| ID | What is missing | What the manual does say | Page |
|---|---|---|---|
| L1 | Position of the screw in the feeder | It is taught by hand | 55, 59, 60, 102 |
| L2 | Position of the hole | It is taught by hand, right above the hole | 60, 61 |
| L3 | Tool orientation at both points, as numbers | Perpendicular, 90 deg (U12) | 59, 61 |
| L4 | Home pose | Only its name, in an example | 105 fig |
| L5 | Points between the feeder and the hole, and a safe height to travel | Use enough points to avoid collisions | 62 |
| L6 | Height of the approach to the hole | As short as possible, without a number | 61 |
| L7 | Speed and acceleration of the robot, between points and down to the hole | No number for the program; 2 g at most (T5) | 60, 62, 72 |
| L8 | Torque for this screw | Depends on the assembly. 1 Nm is an example (U3, E8) | 56, 61, 64 |
| L9 | Type, size, length and pitch of the screw, and how much thread goes in | Only the supported ranges (S4 to S9) | 15, 72 |
| L10 | Which input has each feeder signal | 0 to 3, to be noted by the installer. 1 and 0 are examples (S2, U2, E1) | 25, 36 |
| L11 | How the robot follows the screw while it goes in | The node does it. The functions only turn the bit | 56, 104 |
| L12 | How to push with a force from a script | 10 N in the node (U5), nothing for a script | 56, 61 |
| L13 | Angle before ramp down | Collected when teaching | 57 |
| L14 | Number of retries when there is no screw or the drive fails | The option exists, without a number | 55, 57 |
| L15 | Waiting times: after activating, between turning on the vacuum and checking the screw, and after the turn stops | Status 3 tells that the activation ended (F8), without a time | 106 |
| L16 | Retract distance after the pick | Depends on the screw and cannot be set | 103 |
| L17 | Time limit for a drive written with functions | 10 s in the node (U6) | 56, 89 |
| L18 | Vacuum levels between -30 and -16 kPa | Not defined | 107 |
| L19 | Blend radius | None | - |
| L20 | Whether the functions wait until they finish | Only `rq_pick_screw`: the program goes on after the pick | 102 |
| L21 | How to know that `rq_pick_screw` failed | It returns nothing. `rq_is_screw_detected` can be asked afterwards | 101, 103 |
| L22 | Firmware version of the screwdriver | Where to read it. The torque and speed ranges depend on it | 53, 72 |
| L23 | `rotation_speed`, `pick_speed`, `retract_speed` and `timeout` of `rq_pick_screw` | Only an example (E3 to E6), and 1 to 500 RPM | 102, 103 |
| L24 | How a script knows that the drive ended and reached the torque | `rq_screw_turn` returns nothing. The cause functions belong to the errors of the node | 98, 100, 101, 105 |
| L25 | Frame and units of `screw_pose` | A point defined under Features | 102 |
| L26 | What the program must do after a failure | Advice in words: pick again, or stop and wait for an operator | 89, 90 |
| L27 | Signal that the part is present or clamped | None | - |
| L28 | Retreat distance after driving | Only a screenshot, 5 mm (U10) | 61 fig |

## 4. Other documented numbers

They are not expected in a robot program. They are here so that a match can be
checked. A match in the number alone does not make a value DOCUMENTED.

| ID | What | Value | Page |
|---|---|---|---|
| O1 | Air pressure at the tool | 6.2 to 7 bar, best at 7; 90 to 100 psi; 0.62 to 0.7 MPa | 13, 22, 40, 72 |
| O2 | Air consumption | 65 L/min (17 gpm) | 72 |
| O3 | Air quality | ISO 8573-1 class 3.4.3 | 13, 22, 73 |
| O4 | Air tube and fittings | 8 mm (5/16 in) | 18, 22, 72 |
| O5 | Noise | 79 to 85 dB | 13, 72 |
| O6 | Screwdriver supply | 24 V ±10 %, 1.2 W (50 mA) idle, 2.3 A peak, 2.5 A at least, 2.9 A protection | 76 |
| O7 | Feeder supply | 120/220 V to 24 V, 12 W (500 mA), 1.2 W (50 mA) idle | 76 |
| O8 | Mains outlet for the feeder | 100 to 240 V | 25 |
| O9 | Label on the back of the feeder | 24 V, 40 W | 8 fig, 26 fig |
| O10 | Storage temperature, screwdriver and feeder | -20 to 60 °C, -20 to 50 °C | 19, 20 |
| O11 | Working temperature | 0 to 50 °C | 19, 20, 88 |
| O12 | Humidity | 20 to 80 % | 19, 20 |
| O13 | Protection rating, screwdriver and feeder | 4X, 20 | 19, 20 |
| O14 | Weight, screwdriver and feeder | 1.5 kg, 5.2 kg | 72, 75 |
| O15 | Feeder size, table | 157 x 286 x 171 mm | 75 |
| O16 | Feeder size, drawing | 229, 198, 170, 30, 9, 157, 285, 262 mm | 71 fig |
| O17 | Screw chamber volume | 300 cc | 75 |
| O18 | Screwdriver size, drawing | 212.25 to 219.25, 166.95, 143.5, 75, 71, 60, 53.5, 49, 30.47, 25, 24, 18, 10, 8 mm; 6.75 deg; M4 x 6.5, M3 x 7 mm | 70 fig |
| O19 | Coupling size, drawing | 75, 71, 50, 16.9, 11.4, 7.5, 6.4, 2.9 mm; 45 deg | 71 fig |
| O20 | Torque to close the bit holder by hand | 0.5 to 1 Nm | 22 |
| O21 | Calibration: tolerance, number of tests, torque on screen | 10 %, 5, 1.00 Nm | 51 fig, 65 |
| O22 | Calibration adapter | 1/4 in, 15 mm | 64 |
| O23 | Feeder start-up | 2 s at most | 87 |
| O24 | Warranty | 1 year, 2 000 000 cycles | 94 |
| O25 | Terminating resistor | 120 ohm | 24 fig |
| O26 | Hose and cables | 8 m, 10 m, 1 m | 17, 85 |

Imperial equivalents printed next to a metric value are not repeated here.

Left out on purpose: table of contents, part numbers, bit and sleeve sizes (41, 42,
83 to 85), hand tools, wire and pin numbers, software versions, serial numbers,
standards, readings typed in the calibration screens (66 to 68), addresses and phones.
