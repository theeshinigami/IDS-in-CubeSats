# attacks

These are the COSMOS scripts we run against the simulated CubeSat (NOS3) to generate telemetry. Some of them attack the spacecraft and some of them are normal operations to compare against. Each script gets run from the COSMOS Script Runner while telemetry is being recorded, and the recordings are what end up in `Data/`.

Most of the scripts print timestamped markers like `RUN_START`, `ATTACK_START` and `ATTACK_END` to the console. Save that output with the recording, because it's how you know which part of a run to label as an attack.

The attack scripts are mapped to techniques in [SPARTA](https://sparta.aerospace.org/), Aerospace Corporation's attack matrix for spacecraft, so the IDS results can point back to a known technique.

## Attack runs

These match the `eps_abuse`, `adcs_abuse` and `command_flood` labels in `Data/features_dataset.csv`. Each one runs for `RUN_SECONDS`, which is 350 s in these files. We raised it for the recordings in `Data/`, which are about 60 to 80 minutes long, so set it to whatever length you need before a run. Each script sends the same rotation of harmless commands as `normal.rb` (no-ops and housekeeping requests, one a second), with the attack layered on top. That way the only difference from a normal run is the attack itself.

| Script | SPARTA | What it does |
|---|---|---|
| `eps_abuse.rb` | [EX-0012.09](https://sparta.aerospace.org/technique/EX-0012/09/) Modify On-Board Values: Electrical Power Subsystem | Turns on all 8 EPS power switches at the start, then turns them all on again every 60 commands in case anything switched them back off. Every load drawing power at once drains the battery and shows up in the EPS currents and voltages. |
| `adcs_abuse.rb` | [EX-0012.08](https://sparta.aerospace.org/technique/EX-0012/08) Modify On-Board Values: Attitude Determination & Control | Puts the attitude controller into `PASSIVE` mode, which turns off active pointing, and re-sends that every 60 commands. The spacecraft stops holding its attitude, so the wheel momentum and body rates drift. |
| `command_flood.rb` | [EX-0013.01](https://sparta.aerospace.org/technique/EX-0013/01/) Flooding: Valid Commands | Sends the harmless commands in bursts of 50 with almost no pause between them. Every command is valid. The attack is the volume, which loads up the command path and the scheduler. |

## Normal runs

| Script | What it does |
|---|---|
| `normal.rb` | The normal baseline, which matches the `normal` label in the dataset. It sends one harmless command a second for `RUN_SECONDS`, the same commands the attack runs use, with no attack. |
| `benign_housekeeping.rb` | A second normal baseline that polls housekeeping from the cFS apps (SC, DS, LC, SBN, CI, HK, HS, MD) about 10 times a second. It loops forever, so stop it by hand. It's busier than `normal.rb` and is useful for checking that heavy but legitimate traffic doesn't get flagged as a command flood. |

## Probes

These are exploratory scripts we used to check that an attack leaves a visible signature in telemetry before turning it into a full run. Each one records 30 s of baseline, runs the attack, then lets the spacecraft recover.

| Script | What it does |
|---|---|
| `attack_probe.rb` | Runs two short attacks back to back. First it commands reaction wheel 0 to a constant torque (2000) for 60 s and then zeroes it. Next it turns all 8 EPS switches on for 60 s and then off. |
| `attack_probe2.rb` | Makes the spacecraft tumble. It switches the controller to `PASSIVE`, applies a large torque to wheel 0 (5000, which the comment says is 0.5 N·m) for 90 s, then removes the torque and restores `INERTIAL` mode. |

## Setup and test scripts

These aren't attacks. I think they're standard NOS3/COSMOS scripts used to get the simulator into a known state or to check it's working.

| Script | What it does |
|---|---|
| `deployment_test.rb` | Simulates deployment. It enables the attitude sensors and actuators and the GPS, spins the spacecraft up one axis at a time using the reaction wheels, then puts it in sun safe mode. The detumble (BDOT) step is commented out. |
| `PassSetupEPSCheck_LowPowerScen.rb` | Checks the EPS and gets ready for a low power scenario. It verifies that the battery charges or drains as expected (depending on whether it's in sunlight) with switch 0 off and on, and checks that no device errors were raised. Then it turns on switch 7, enables some mission manager flags and puts the spacecraft in `SCIENCE` mode. |
| `Processor_Endian.rb` | Prints the processor endianness from the COSMOS cFS config. It's a two-line sanity check. |

## Notes

- `benign_housekeeping.rb` sends `CFS LC_SEND_Hk` with a lowercase k, while the other commands are all uppercase. If COSMOS rejects it, that's probably why.
- The torque values aren't in the same units across scripts. `deployment_test.rb` uses 2 to 6, and the probes use 2000 and 5000. Check the reaction wheel command definition before reusing them.
- I left out the `README.txt` that came with these. It was COSMOS's placeholder for keeping an empty folder in a release.
