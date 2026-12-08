# IDS-in-CubeSats

This is my capstone project. The idea is to build an intrusion detection system for CubeSats that is small enough to run on a Raspberry Pi, which stands in for the satellite's flight computer. The model watches housekeeping telemetry from the spacecraft and tries to tell when something is wrong, like a subsystem being abused or the command link being flooded.

Right now the repo has the data and a first baseline model. The TinyML/Pi part comes later.

## What's in here

```
Data/        telemetry CSVs and the windowed feature sets
attacks/     COSMOS scripts for the attack and normal runs (see attacks/README.md)
src/         baseline.py, the baseline training and evaluation script
results/     results.json and report.txt from the last baseline run
```

## The data

The telemetry comes from a simulated cFS flight software stack (NOS3-style packet names such as `generic_eps_hk_tlm` and `generic_imu_data_tlm`). There are four recorded runs:

| Run | What happens | Windows |
|---|---|---|
| normal | nominal operations | 248 |
| eps_abuse | the power system gets abused | 197 |
| adcs_abuse | attitude control gets abused | 184 |
| command_flood | the command link gets flooded | 178 |

`features_dataset.csv` is the main file. Each row is a 20 second window, and each column is a mean, std, min, max or count of one telemetry field from one of 38 packet types. That works out to 5,286 feature columns, although most of them never change. The `features_<run>.csv` files are the same data split by run, and the `0926_*` and `091A_*` files are raw IMU and EPS packets. `fused_nominal_run1.csv` is another nominal recording that the baseline doesn't use yet.

## Running the baseline

```
pip install -r requirements.txt
python src/baseline.py Data/features_dataset.csv results/
```

It takes under a minute on a laptop and writes `results.json` and `report.txt`.

If you're reviewing the code, start with the comment block at the top of `src/baseline.py`. It walks through what the script does step by step. The script is meant as a reference point that later models get compared against, and it'll change as more data comes in.

## How the baseline works

Cleaning drops the constant columns and turns cumulative counters (anything named COUNT or CNT) into how much they changed inside the window, because the raw value just keeps climbing over a run. It also removes timestamps, GPS time, orbit position, the opaque `APPDATA_n` event bytes, and any feature that never changes inside a run. That leaves 926 features.

That last filter matters a lot. My first version scored a perfect 100%, and when I looked at the decision tree it was just reading `cfe_tbl_hkpacket__LASTUPDATETIME_SUBSECONDS`, a table-load timestamp that happens to differ between runs. It was identifying which recording a window came from, not whether an attack was going on.

For the split, I didn't shuffle. Inside each run the first 70% of windows are training data and the last 30% are test data (562 train, 245 test). Neighbouring 20 second windows look almost identical, so a random split would leak.

The supervised models are a depth-4 decision tree, a 50-tree random forest and logistic regression. They're trained to label each window as one of the four classes.

I also tried two unsupervised detectors, an isolation forest and a simple max z-score, trained on normal windows only. That setup is closer to how an IDS would really be used, since you won't have examples of every attack ahead of time.

## Results so far

| Model | Macro F1 (4 classes) | Attack vs normal F1 | False alarms on normal |
|---|---|---|---|
| Decision tree, depth 4 | 0.988 | 0.994 | 1.3% |
| Random forest, 50 trees | 1.000 | 1.000 | 0% |
| Logistic regression | 0.971 | 0.985 | 2.7% |

The decision tree only uses 9 features, and a random forest limited to the top 10 features still gets 1.000. So model size isn't going to be the problem for the Pi. The tree is basically 15 if-statements.

I don't fully trust these numbers, though. Each class is one recording, so the model could still be picking up quirks of a particular run, like where the reaction wheels happened to be. Two other tests point the same way:

- When I train on normal plus two attacks and test on the third one, the model catches 77% of command flood windows and 56% of ADCS abuse, but it misses EPS abuse completely.
- The normal-only detectors mostly fail. The isolation forest catches almost nothing. The z-score detector catches 97% of attacks, but it also flags 67% of normal test windows, because the normal run is shorter than one orbit and the last 30% looks different from the first 70%. If I only use packet rates and counter changes, it catches 94% of command flood windows at a 5% false alarm rate, but it misses the other two attacks.

The full per-class breakdown and the tree's rules are in `results/report.txt`.

## Next steps

- Get more data. Several normal runs that cover at least a full orbit, and each attack recorded more than once, so whole runs can be held out for testing.
- Re-run the baseline on the new data and see how much the scores drop.
- Work on the normal-only detector, since it's the one that would catch attacks we haven't seen.
- Pick a model and export it for the Raspberry Pi (TFLite, or plain C for the tree).
