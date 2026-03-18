# AI Governance & LLM Evaluation Workbench Design

## 1. Recommended Local Model

**Default generation model:** `google/flan-t5-base`

Why this model:

- It is small enough to be realistic on a normal CPU laptop compared with 1B+ chat models.
- It supports instruction-style prompt-response generation, which fits controlled evaluation workflows.
- It is more production-friendly for this portfolio than a toy tiny model, but still practical for local testing.
- It keeps latency and memory requirements manageable while preserving enough quality for prompt comparison and governance demos.

**Optional semantic evaluation model:** `sentence-transformers/all-MiniLM-L6-v2`

Why this embedding model:

- It is small, widely used, free, and runs on CPU.
- It gives a meaningful semantic similarity signal for answer comparison without needing paid APIs.
- The project falls back to lexical heuristics if the embedding model is unavailable.

## 2. Architecture Proposal

The system is a Python-only internal workbench centered on modular services and a Streamlit UI.

- `Streamlit UI`: prompt library, dataset manager, experiment runner, review queue, dashboard, and reports.
- `Service layer`: prompt versioning, dataset ingestion, run orchestration, human review, reporting, and audit logging.
- `Evaluation layer`: explainable local metrics for relevance, similarity, groundedness, hallucination risk, and format compliance.
- `Provider layer`: abstract model interface with a local Hugging Face implementation.
- `SQLite storage`: normalized schema for prompts, datasets, runs, results, reviews, and audit logs.

Design goals:

- Local-first and laptop-friendly
- No cloud dependency
- Clear audit trail
- Easy future migration to PostgreSQL
- Testable business logic separated from the UI

## 3. Repo Tree

```text
AI Governance & LLM Evaluation Workbench/
├── app/
│   ├── evaluation/
│   ├── models/
│   ├── providers/
│   ├── services/
│   ├── storage/
│   ├── ui/
│   │   └── pages/
│   ├── utils/
│   ├── config.py
│   ├── db.py
│   └── logging_config.py
├── data/
├── docs/
│   └── screenshots/
├── sample_data/
├── scripts/
├── tests/
├── .env.example
├── README.md
└── requirements.txt
```

## 4. SQLite Schema

### `prompt_templates`

- `id`
- `name`
- `description`
- `use_case`
- `tags_json`
- `created_at`
- `updated_at`

### `prompt_versions`

- `id`
- `template_id`
- `version_number`
- `template_body`
- `input_variables_json`
- `change_notes`
- `is_active`
- `created_at`

### `datasets`

- `id`
- `name`
- `description`
- `source_filename`
- `tags_json`
- `schema_notes`
- `record_count`
- `created_at`

### `dataset_records`

- `id`
- `dataset_id`
- `row_index`
- `input_query`
- `reference_answer`
- `reference_context`
- `expected_format`
- `category`
- `metadata_json`

### `evaluation_runs`

- `id`
- `run_name`
- `run_type`
- `prompt_template_id`
- `prompt_version_id`
- `dataset_id`
- `provider_name`
- `model_name`
- `embedding_model_name`
- `temperature`
- `max_new_tokens`
- `status`
- `initiated_by`
- `pass_rate`
- `average_overall_score`
- `average_latency_ms`
- `average_hallucination_risk`
- `total_prompt_tokens`
- `total_output_tokens`
- `estimated_cost_usd`
- `started_at`
- `completed_at`
- `notes`
- `metadata_json`

### `run_results`

- `id`
- `run_id`
- `dataset_record_id`
- `input_query`
- `rendered_prompt`
- `model_output`
- `reference_answer`
- `reference_context`
- `expected_format`
- `category`
- `latency_ms`
- `prompt_tokens`
- `output_tokens`
- `estimated_cost_usd`
- `answer_relevance`
- `semantic_similarity`
- `groundedness`
- `hallucination_risk`
- `format_compliance`
- `overall_score`
- `passed`
- `risk_bucket`
- `flags_json`
- `unsupported_claims_json`
- `metric_details_json`
- `created_at`

### `human_reviews`

- `id`
- `run_result_id`
- `reviewer_name`
- `verdict`
- `override_pass`
- `notes`
- `created_at`
- `updated_at`

### `audit_logs`

- `id`
- `entity_type`
- `entity_id`
- `action`
- `actor`
- `details_json`
- `created_at`

## 5. Evaluation Metric Design

Each metric is local, explainable, and auditable.

### Answer relevance

- Measures whether the response addresses the input query.
- Score is a blend of lexical overlap and semantic similarity between `input_query` and `model_output`.
- If embeddings are unavailable, the semantic part falls back to sequence similarity.

### Semantic similarity

- Used when `reference_answer` is available.
- Compares `model_output` with `reference_answer`.
- Score blends embedding cosine similarity and lexical overlap.
- This is a quality signal, not a guarantee of factual correctness.

### Groundedness / support check

- Used when `reference_context` is available.
- Splits the response into sentences.
- For each sentence, measures how much of the sentence's content vocabulary appears in the reference context.
- Applies penalties when numeric or claim-like tokens appear in the answer but not in the context.
- Produces both a groundedness score and a list of unsupported claim markers.

### Hallucination risk

- Derived from groundedness deficits, unsupported claim density, weak reference similarity, and format failures.
- Bucketed into `low`, `medium`, or `high`.
- This is explicitly heuristic and documented as a risk estimate, not a factual oracle.

### Format compliance

Supported checks:

- `short_answer`
- `bullet_list`
- `json`
- `markdown_table`
- `contains:<text>`
- `regex:<pattern>`

### Latency and token stats

- Wall-clock latency in milliseconds
- Prompt token count
- Output token count
- Estimated local cost stored as `0.0` for the default local model path

### Overall pass/fail logic

- Weighted average across available metrics
- Default pass threshold: `0.72`
- Hard flags if:
  - groundedness falls below `0.50` when context exists
  - format compliance fails for a required format
  - hallucination risk is `high`

## 6. Streamlit Pages

### Home

- project overview
- governance purpose
- quick metrics
- recent activity

### Prompt Library

- create templates
- create new prompt versions
- review version history
- inspect metadata and tags

### Datasets

- upload CSV/JSON
- validate schema
- preview rows
- load sample datasets

### Experiment Runner

- single inference
- batch evaluation
- generation settings
- run metadata capture

### Run History

- filter by dataset, model, prompt version, and status
- inspect detailed run results
- compare prompts and models

### Review Queue

- filter flagged or unreviewed results
- mark correct / partially correct / incorrect
- add reviewer notes
- override automatic pass/fail

### Dashboard

- total runs
- average scores
- pass/fail distribution
- flagged hallucination-risk cases
- latency trend
- model comparison
- prompt-version comparison
- recent reviewed failures

### Reports

- generate governance-style run summary
- include failed examples and reviewer notes
- export markdown report

## 7. Phased Plan

### Phase 1

- finalize architecture, schema, metrics, dataset contract, and page map

### Phase 2

- scaffold repo
- build storage layer
- implement prompt, dataset, and run tracking services
- add local Hugging Face provider abstraction

### Phase 3

- build evaluator
- add human review workflow
- implement Streamlit dashboard and reporting

### Phase 4

- add tests
- add sample data
- add README, Mermaid diagram, CI, and container support
- polish for portfolio presentation
