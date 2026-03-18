# AI Governance & LLM Evaluation Workbench

Production-style, laptop-friendly platform for prompt testing, local LLM evaluation, human review, and audit-ready reporting.

This project is not a chatbot demo. It is an internal AI quality and governance tool built to show how teams can measure prompt behavior, compare outputs, flag risky responses, and preserve evidence for review.

## Why This Project Matters

Many LLM demos answer one question well and stop there. Real teams need more:

- prompt version control
- dataset-based evaluation
- repeatable batch testing
- groundedness and hallucination checks
- human review and override workflow
- run history and audit logs
- exportable governance summaries

This repo shows that full lifecycle in a Python-first, local-first setup that works on a normal laptop.

## What It Does

- Create and version prompt templates
- Upload CSV/JSON evaluation datasets
- Run single checks and batch evaluations
- Score outputs with local, explainable heuristics
- Flag unsupported or high-risk responses
- Review outputs manually and override automatic decisions
- Compare prompts, models, latency, and pass rates
- Export markdown governance reports

## Stack

- UI: Streamlit
- Backend: modular Python services
- Storage: SQLite
- Local model provider: Hugging Face
- Default model: `google/flan-t5-base`
- Optional semantic evaluator: `sentence-transformers/all-MiniLM-L6-v2`
- Testing: `pytest`
- CI: GitHub Actions
- Config: `.env`

## Why `google/flan-t5-base`

`google/flan-t5-base` is the default because it is the best fit for the project goals:

- much lighter than larger chat models
- practical for CPU-only local use
- good enough for instruction-following evaluation workflows
- realistic for prompt comparison on a modest machine

The provider abstraction also leaves room for alternatives such as `google/flan-t5-small` and `TinyLlama/TinyLlama-1.1B-Chat-v1.0`.

## UI Preview

| Prompt Library | Experiment Runner |
|---|---|
| ![Prompt Library](docs/screenshots/prompt-library-placeholder.svg) | ![Experiment Runner](docs/screenshots/experiment-runner-placeholder.svg) |

| Dashboard | Review Queue |
|---|---|
| ![Dashboard](docs/screenshots/dashboard-placeholder.svg) | ![Review Queue](docs/screenshots/review-placeholder.svg) |

## Architecture

```mermaid
flowchart LR
    UI[Streamlit UI]
    Context[App Context]
    Prompt[Prompt Manager]
    Dataset[Dataset Manager]
    Run[Run Manager]
    Review[Review Manager]
    Report[Report Generator]
    Eval[Evaluation Engine]
    Provider[HF Local Provider]
    Repo[Repository Layer]
    DB[(SQLite)]

    UI --> Context
    Context --> Prompt
    Context --> Dataset
    Context --> Run
    Context --> Review
    Context --> Report
    Run --> Eval
    Run --> Provider
    Prompt --> Repo
    Dataset --> Repo
    Run --> Repo
    Review --> Repo
    Report --> Repo
    Repo --> DB
```

## How It Works

### 1. Prompt Management

Prompt templates are stored separately from prompt versions. This makes it possible to compare prompt changes over time without losing history.

### 2. Dataset Management

Evaluation data is uploaded as CSV or JSON and validated into a common schema:

- `input_query`
- `reference_answer` or `reference_context`
- `expected_format`
- optional category and metadata

### 3. Run Execution

The user chooses:

- prompt version
- dataset or manual query
- model
- temperature
- max tokens

The system renders the prompt, runs the model, stores outputs, and computes evaluation metrics.

### 4. Local Evaluation

The evaluator scores each result using explainable local logic:

- answer relevance
- semantic similarity
- groundedness
- hallucination risk
- format compliance
- latency
- token counts

### 5. Human Review

Flagged results can be reviewed manually. The reviewer can:

- mark correct / partially correct / incorrect
- add notes
- override automatic pass/fail

### 6. Reporting

Completed runs can be turned into governance-style markdown reports with:

- average metrics
- failed examples
- reviewer notes
- governance summary
- next-step recommendations

## Evaluation Methodology

The project intentionally uses transparent heuristics instead of paid APIs.

### Answer relevance

Measures whether the response addresses the input query using lexical overlap plus semantic similarity.

### Semantic similarity

Used when a reference answer exists. Compares model output with expected answer.

### Groundedness

Used when reference context exists. The output is split into sentences and checked for vocabulary support against the reference context.

### Hallucination risk

Built from:

- low groundedness
- unsupported claim markers
- weak similarity
- format failure
- unusually long unsupported output

### Format compliance

Supports:

- `short_answer`
- `bullet_list`
- `json`
- `markdown_table`
- `contains:<text>`
- `regex:<pattern>`

### Pass / Fail

Pass/fail is not only the weighted score. Hard governance flags can force failure if:

- grounding is too low
- required format fails
- hallucination risk is high

That is an intentional design choice because some failure modes matter more than averages.

## Core Pages

- `Home`: overview, quick metrics, audit activity
- `Prompt Library`: create prompts, edit metadata, add versions
- `Datasets`: upload and inspect evaluation datasets
- `Experiment Runner`: single inference and batch evaluation
- `Run History`: inspect completed runs and stored evidence
- `Review Queue`: review flagged outputs and save overrides
- `Dashboard`: compare performance across prompts and models
- `Reports`: generate downloadable governance summaries

## Sample Data Included

The repo includes two sample datasets in [`sample_data`](sample_data):

- `factual_qa_context.csv`
- `support_helpdesk_prompts.csv`

It also seeds two sample prompts on first run:

- `Grounded Factual QA`
- `Support Policy Response`

## Quickstart

### 1. Create a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
copy .env.example .env
```

### 4. Initialize database and sample assets

```bash
python scripts/init_db.py
```

### 5. Launch the app

```bash
python run_workbench.py
```

### 6. Run tests

```bash
pytest -q
```

## Recommended Demo Flow

1. Show `Home` and explain the governance goal
2. Open `Prompt Library` and show prompt versioning
3. Open `Datasets` and show structured evaluation inputs
4. Run a batch evaluation from `Experiment Runner`
5. Open `Run History` and inspect stored results
6. Open `Review Queue` and save a manual review
7. Open `Dashboard` and compare metrics
8. Open `Reports` and export a run summary

## Project Structure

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
docs/
```

## Important Files

- `app/services/run_manager.py`: orchestration for single and batch runs
- `app/evaluation/evaluator.py`: core metric calculation
- `app/evaluation/heuristics.py`: groundedness and hallucination heuristics
- `app/providers/huggingface_local.py`: local Hugging Face inference
- `app/storage/repositories.py`: SQLite access layer
- `app/ui/app_context.py`: app wiring and bootstrapping
- `app/services/report_generator.py`: governance report export

## Testing

The current test suite covers:

- prompt versioning
- dataset ingestion and validation
- evaluator risk behavior
- model registry shape
- batch execution persistence
- review + reporting workflow

Run:

```bash
pytest -q
```

CI is configured in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Why This Is A Strong Portfolio Piece

This project shows more than model usage. It shows the surrounding engineering discipline:

- prompt lifecycle management
- measurable evaluation
- storage design
- service-oriented architecture
- governance-aware review workflow
- reporting and auditability

That combination is especially strong for roles in:

- applied AI engineering
- ML platform engineering
- data platform engineering
- AI quality and governance

## Limitations

- evaluation is heuristic, not authoritative
- local CPU inference can be slow for large runs
- SQLite is local-first, not multi-user production storage
- no auth or role model yet
- batch runs are synchronous
- local cost tracking is nominal
- device config currently favors CPU-first behavior

## Roadmap

- PostgreSQL support
- migration tooling
- async/background batch execution
- richer experiment comparison
- stronger citation and entailment checks
- reviewer assignment workflows
- better screenshot set from live app sessions

## Additional Documentation

- [docs/solution_design.md](docs/solution_design.md): architecture and metric design notes
- [explanation/README.md](explanation/README.md): long-form project breakdown and testing guide

## License / Usage

This repo is intended as a portfolio and learning project. Adapt it freely for personal experimentation, demos, and extension work.
