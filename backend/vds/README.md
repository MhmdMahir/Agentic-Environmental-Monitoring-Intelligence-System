# VDS training script

The training half of the Virtual Data Scientist (VDS). You give it a JSON config that says "predict X from Y". It trains a model, tests it on data the model has never seen, and registers it in MLflow for a human to approve or reject.

```
config.json ──▶ python -m vds.train ──▶ MLflow (http://localhost:5001)
                     │                    ├─ model            (registered, status=pending_review)
                     │                    ├─ evaluation.json  (verdict card data)
                     │                    ├─ backtest.csv     (chart data)
                     │                    └─ config.json      (what was asked)
                     ▼
              CSV file (Postgres later)
```

Right now it reads a CSV and runs from the command line. FastAPI endpoints, the React pages and Postgres come later; see [Not built yet](#not-built-yet).

## Files

| File | What it does |
|---|---|
| `config.py` | Pydantic schema for the config. Rejects bad configs before any training starts. |
| `train.py` | The pipeline: one function per stage, plus `run()` and the CLI. |
| `tasks.py` | Celery task that runs `train.run()` from the queue, plus MLflow run helpers for the API. |
| `fetch_occupancy.py` | Downloads the UCI Occupancy Detection dataset into `data/vds/occupancy.csv`. |
| `configs/` | One example config per task type, all for the Occupancy data. |
| `datamap.py`, `checks.py`, `hypothesis.py` | The hypothesis agent that writes these configs from a user's question. See [HYPOTHESIS_AGENT.md](HYPOTHESIS_AGENT.md). |
| `../requirements-vds.txt` | Dependencies, kept out of the main `requirements.txt`. |
| `../tests/test_vds_*.py` | Tests. They use a small synthetic dataset (`tests/vds_fixture.py`), so they need no network. |

## Quick start

Run everything from `backend/`.

1. Install dependencies:
   ```bash
   uv pip install --python .venv/bin/python -r requirements-vds.txt
   ```
2. Start MLflow (from the repo root):
   ```bash
   docker compose up -d mlflow
   ```
3. Get the test data. It's already committed at `data/vds/occupancy.csv`. To re-download it:
   ```bash
   .venv/bin/python -m vds.fetch_occupancy
   ```
4. Train a model:
   ```bash
   MLFLOW_TRACKING_URI=http://localhost:5001 .venv/bin/python -m vds.train --config vds/configs/occupancy_classification.json
   ```
   It prints the MLflow run id when done. With `time_budget_s: 60`, a run takes about a minute.
5. Open http://localhost:5001:
   - **Experiments → Default** lists each training run, with its `stage` tag, metrics and files.
   - **Models** lists the registered models. Each version has `status` and `verdict` tags.

Without `MLFLOW_TRACKING_URI`, MLflow writes to a local `mlflow.db` file in the current folder instead.

## Training from the chat

Approving a hypothesis in the VDS chat (`/dashboard/vds`) queues training automatically:

```
"Looks good" ─▶ API creates MLflow run (experiment "vds", stage=queued)
              ─▶ publishes vds.train(config_path, run_id) to Redis
              ─▶ Celery worker runs train.run() on that run id
page polls GET /vds/chats/{id}/runs ◀── status read from MLflow
```

Run it from anywhere in the repo (with `MLFLOW_TRACKING_URI=http://localhost:5001` in `backend/.env` for the API):

```bash
docker compose up -d redis mlflow vds-worker
```

The first start builds the worker image ([Dockerfile.worker](../Dockerfile.worker), about 3–5 minutes). After that:
- Code changes: `docker compose restart vds-worker`. The code is mounted, not copied.
- Requirement changes: `docker compose up -d --build vds-worker`.
- Logs: `docker logs -f vds-worker`.
- The repo is mounted at `/app`. Jobs carry the API's absolute paths plus its repo root, and the worker rewrites them to `/app` (`_here` in [tasks.py](tasks.py)).
- Inside Docker the worker reaches Redis and MLflow by their service names (`redis:6379`, `mlflow:5000`). docker-compose.yml sets both, overriding `backend/.env`.

Without Docker, from `backend/`: `.venv/bin/celery -A vds.tasks worker -Q training --concurrency=1 --loglevel=info`.

- One job at a time (`--concurrency=1`); more jobs wait in Redis, even across API restarts.
- If the whole worker dies mid-job, the job is delivered again (`acks_late`) and reuses the same run. A job still running after ~28 minutes is stopped and marked failed.
- Run outside Docker, the worker reads `MLFLOW_TRACKING_URI` from `backend/.env`, like the API, so both see the same runs.
- Redis down: approving returns 503 and the chat stays in review, so the user can approve again.
- Code: [tasks.py](tasks.py) (task + MLflow run helpers), `backend/src/vds/router.py` (queueing, `/runs`).

## The config

```jsonc
{
  "model_name": "occupancy-classifier",       // name in MLflow's model list
  "task": "classification",                   // "classification" | "regression" | "forecast"
  "source": {
    "path": "../data/vds/occupancy.csv",      // relative to where you run the command
    "time_column": "date",
    "time_range": null                        // optional {"start": "...", "end": "..."}
  },
  "target": "Occupancy",                      // what to predict
  "features": ["Temperature", "Humidity", "Light", "CO2", "HumidityRatio"],
  "horizon": null,                            // forecast only: how many rows ahead
  "split": {"test_ratio": 0.2},               // newest 20% of rows become the test set
  "training": {
    "time_budget_s": 60,                      // how long FLAML may search
    "metric": null,                           // default: macro_f1 (classification), rmse (others)
    "estimator_list": null                    // default: let FLAML pick, e.g. ["lgbm", "rf"]
  },
  "evaluation": {"thresholds": {}},           // e.g. {"rmse": {"max": 50}}
  "meta": {"prompt": "", "hypothesis": "", "requested_by": "", "org_id": ""}
}
```

Only `model_name`, `task`, `source`, `target` and `features` are required. Forecast also requires `horizon`.

Allowed metric names, for both `metric` and `thresholds`:
- classification: `macro_f1`, `accuracy`
- regression and forecast: `rmse`, `mae`

To try a new prediction, copy a file from `configs/` and change `target` and `features`. A wrong field fails immediately with a clear message, for example a missing `horizon`, a target listed as a feature, or an unknown metric.

## What happens inside

`run()` in `train.py` performs these stages in order. Before each stage it sets the run's `stage` tag, so a UI can show progress.

| Stage tag | Function | What it does |
|---|---|---|
| `extracting` | `extract` | Reads the CSV, keeps the named columns, applies `time_range` and sorts by time |
| `splitting` | `split` | The oldest rows become train and the newest `test_ratio` becomes test. There is no shuffling, because that would let the model see the future. |
| `preprocessing` / `training` | `train_tune` | Fits the cleanup steps (`build_preprocessor`) on **train only**, then FLAML searches for the best model within `time_budget_s`. Both are saved together as one sklearn `Pipeline`. |
| `evaluating` | `evaluate` | Scores the model on the test set and compares it with a simple baseline. Writes `evaluation.json` and `backtest.csv`. |
| `registering` | `register` | Logs the Pipeline to MLflow and registers it with `status=pending_review` and `verdict=pass\|fail` |
| `done` | | |

If any stage raises, the run is marked `FAILED` and the error message is saved in the `error` tag.

### Preventing leakage

- **Split before preprocessing.** Cleanup steps learn their values (medians, categories) from training rows only.
- **FLAML tunes with `split_type="time"`.** Its own validation split would shuffle rows otherwise.
- **Forecast leaves a gap of `horizon` rows** between train and test, so no training label falls inside the test period.

### Preprocessing (automatic)

- Blank numeric values are filled with the median from the training data.
- Text columns are filled with their most common value, then one-hot encoded.
- Non-forecast tasks drop the time column.
- Forecast tasks turn the time column into hour and day-of-week columns, and add lag features from the target: its value 1, 5 and 15 rows ago, plus a 15-row rolling mean and standard deviation.

### Hyperparameter search

Training is not a one-shot fit. Within `time_budget_s`, FLAML tries many model types (LightGBM, XGBoost, random forest, extra trees and others), each with different hyperparameters. A 60-second run on the Occupancy data does about 500 trials.

Each trial gets a validation score from the **training** rows only. FLAML chooses the method:
- **`cv`:** 5 time-ordered folds. Each fold trains on earlier rows and validates on later ones. FLAML uses this when the data is small enough for the budget: `rows × columns / 0.9 < 10,000,000 × budget_hours`, and fewer than 100k rows.
- **`holdout`:** the last part of the training rows. FLAML uses this for bigger data. A larger `time_budget_s` moves a run toward `cv`.

The best trial is refit on all training rows. The test set is used only afterwards, in `evaluate`, so the backtest numbers are not tuned on.

What the run logs about the search:

| Where | What |
|---|---|
| params `eval_method`, `best_estimator`, `best.<name>` | How trials were validated, the winning model type, and its hyperparameters |
| metric `best_val_loss` | The winner's validation loss. FLAML minimizes this, e.g. `1 - macro_f1` or rmse. |
| artifact `trials.jsonl` | One JSON line per trial: `learner`, `config`, `validation_loss`, `trial_time`. The last line is FLAML's summary, `{"curr_best_record_id": N}`. |

## The three task types

| Task | Example | Baseline the model must beat |
|---|---|---|
| `classification` | "Is the room occupied?" | Always predict the most common class |
| `regression` | "What's CO2, given the other sensors?" | Always predict the training mean |
| `forecast` | "What will the temperature be in 15 minutes?" | "Same as now": the current value |

Forecasting runs as regression on lag features. The label is the target value `horizon` rows in the future.

## The verdict

`evaluation.json` looks like this:

```json
{
  "metric": "rmse",
  "model":    {"rmse": 0.092, "mae": 0.061},
  "baseline": {"rmse": 0.096, "mae": 0.064},
  "checks": {"no_nan_predictions": true, "beats_baseline": true, "within_range": true, "thresholds": true},
  "verdict": "pass"
}
```

The verdict is `pass` only when every check is true:
- **no_nan_predictions:** there are no blank predictions.
- **beats_baseline:** the model is strictly better than the baseline on the main metric.
- **within_range:** every prediction lies within the training target's range, widened by 50% on each side. Classification skips this check.
- **thresholds:** every bound in `evaluation.thresholds` is met.

A model that fails is **still registered**, tagged `verdict=fail`. A human makes the final call.

`backtest.csv` has the columns `time, actual, predicted, baseline`, one row per test point, for plotting.

## Using a trained model

```python
import mlflow
import pandas as pd

mlflow.set_tracking_uri("http://localhost:5001")
pipe = mlflow.sklearn.load_model("models:/occupancy-classifier/1")

rows = pd.DataFrame({
    "date": pd.to_datetime(["2015-02-10 14:00:00"]),
    "Temperature": [22.1], "Humidity": [27.0], "Light": [450.0], "CO2": [800.0], "HumidityRatio": [0.0045],
})
pipe.predict(rows)  # array([1]) means occupied
```

Pass raw columns, exactly as they appear in the CSV (time column plus features). The Pipeline applies the same cleanup it learned in training.

**Forecast models** also need the target column. Pass a continuous block of at least 15 recent rows. The prediction on the **last** row is the value `horizon` rows after it. Ignore predictions on earlier rows, because they don't have enough history.

> **Security:** models are saved with cloudpickle (MLflow's default format, skops, can't save FLAML). Loading a cloudpickle file runs code from inside it, so only load models from your own MLflow server.

## Testing

```bash
.venv/bin/python -m pytest tests/test_vds_config.py tests/test_vds_train.py -q
```

The tests take about 1 minute. They train real models with a 5-second budget on synthetic data, using a throwaway SQLite MLflow store.

## Not built yet

- Reading from Postgres. Only `extract` will change; the config gets a table name instead of `path`.
- Endpoints for model listing and approve/reject (use the MLflow UI for now).
- Per-org filtering of runs and models.
