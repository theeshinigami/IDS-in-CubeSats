# src

This folder holds the model code. Right now that's just `baseline.py`.

## baseline.py

`baseline.py` is the first intrusion detection model for the project. It's a reference point. Anything we build later, including the version that runs on the Raspberry Pi, should beat these numbers or at least be honest about why it doesn't. It was written for the data we have now (one recording per class), so it'll grow as more runs come in.

### Running it

From the repo root:

```
pip install -r requirements.txt
python src/baseline.py Data/features_dataset.csv results/
```

It finishes in under a minute and writes two files to `results/`:

- `results.json` has every number the script computes.
- `report.txt` has per-class precision/recall, confusion matrices and the decision tree's rules in plain text.

### What happens when you run it

1. It loads `Data/features_dataset.csv`. Each row is a 20 second window of telemetry, summarised as mean, std, min, max and count for each field. Every row is labelled `normal`, `eps_abuse`, `adcs_abuse` or `command_flood`.

2. It cleans the features. This step matters more than the models do. The script:
   - drops columns that never change (about 4,200 of the 5,286),
   - replaces cumulative counters like `CMD_COUNT` with how much they went up inside the window, since the raw value just keeps climbing over a run,
   - removes timestamps, GPS time, orbit position and anything that stays fixed for a whole run.

   That last cut is there because those fields only tell the model which recording a window came from. Before I removed them, a decision tree hit 100% accuracy by reading a table-load timestamp, which says nothing about attacks.

3. It splits the data by time. Inside each run, the first 70% of windows are for training and the last 30% are for testing. It doesn't shuffle, because back-to-back windows are nearly identical and shuffling would let the model see the answers.

4. It runs three experiments.
   - Supervised: A depth-4 decision tree, a 50-tree random forest and logistic regression learn to label each window as one of the four classes. A random forest is also retrained on only its top 5, 10 and 20 features to see how small the model can get.
   - Unseen attack: For each attack type, a model learns attack-vs-normal from the other two attacks and is tested on the one it never saw. This shows whether it learned "something is wrong" or just memorised specific attacks.
   - Normal only: An isolation forest and a simple z-score detector learn from normal windows only and flag anything that looks different. A real IDS would have to work this way, since you can't train on attacks nobody has seen yet.

5. It saves everything to the output folder.

### Settings you might change

These are at the top of the file:

| Setting | Default | What it does |
|---|---|---|
| `TRAIN_FRAC` | `0.7` | Share of each run used for training |
| `STRICT` | `True` | Turns the run-fingerprint filter on or off. Set it to `False` to see the leak for yourself. |
| `SEED` | `0` | Random seed, so results repeat exactly |

### Known limits

With one recording per class, high scores here don't prove much. The model could still be keying on something specific to a run. The unseen attack and normal-only results are the more honest numbers, and they're weaker. See the main README for the actual results. Once there are several runs per class, the split should hold out whole runs instead of the end of each one.
