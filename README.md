# AI Governance & LLM Evaluation Workbench

A local Python project for testing prompts, running LLM evaluations, reviewing flagged outputs, and saving reports.

## What it does

This project lets you:

- create and version prompt templates
- upload evaluation datasets in CSV or JSON
- run single tests or batch evaluations
- generate outputs using a local Hugging Face model
- score results with local evaluation heuristics
- flag risky or unsupported responses
- manually review flagged results
- store run history in SQLite
- export markdown reports

## How it works

The app is built with Streamlit and uses a modular Python backend.

Main flow:

1. A prompt template and version are selected
2. A manual query or dataset is provided
3. The selected local model generates an output
4. The evaluator scores the output
5. Results are stored in SQLite
6. Flagged responses can be reviewed manually
7. Reports can be generated from completed runs

## Main components

- **Prompt management**: stores prompt templates and versions
- **Dataset management**: uploads and validates evaluation data
- **Run manager**: handles single and batch executions
- **Model provider**: runs local Hugging Face inference
- **Evaluation engine**: computes relevance, similarity, groundedness, risk, and format checks
- **Review workflow**: allows manual review and override
- **Report generator**: creates markdown summaries from runs

## Stack

- Streamlit
- Python
- SQLite
- Hugging Face
- pytest
- GitHub Actions

## Project structure

```text
app/
  evaluation/
  models/
  providers/
  services/
  storage/
  ui/
  utils/
sample_data/
scripts/
tests/
```

## Important files

- `app/services/run_manager.py`
- `app/evaluation/evaluator.py`
- `app/evaluation/heuristics.py`
- `app/providers/huggingface_local.py`
- `app/storage/repositories.py`
- `app/ui/app_context.py`
- `app/services/report_generator.py`

## How to use

### 1. Create a virtual environment

```bash
python -m venv .venv
```

### 2. Activate it

On Windows:

```bash
.venv\Scripts\activate
```

On macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create environment file

```bash
copy .env.example .env
```

On macOS/Linux use:

```bash
cp .env.example .env
```

### 5. Initialize the database

```bash
python scripts/init_db.py
```

### 6. Run the app

```bash
python run_workbench.py
```

### 7. Run tests

```bash
pytest -q
```
