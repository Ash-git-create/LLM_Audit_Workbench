from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Run History")
st.caption("Inspect completed runs, compare prompt versions, and review detailed results.")

all_runs = context.run_manager.list_runs()
templates = context.prompt_manager.list_templates()
datasets = context.dataset_manager.list_datasets()

filters = st.columns(4)
selected_model = filters[0].selectbox("Model", options=["All"] + sorted({run["model_name"] for run in all_runs}))
selected_status = filters[1].selectbox("Status", options=["All"] + sorted({run["status"] for run in all_runs}))
selected_template = filters[2].selectbox(
    "Prompt template",
    options=["All"] + [row["name"] for row in templates],
)
selected_dataset = filters[3].selectbox(
    "Dataset",
    options=["All"] + [row["name"] for row in datasets],
)

template_id = next((row["id"] for row in templates if row["name"] == selected_template), None)
dataset_id = next((row["id"] for row in datasets if row["name"] == selected_dataset), None)
runs = context.run_manager.list_runs(
    model_name=None if selected_model == "All" else selected_model,
    status=None if selected_status == "All" else selected_status,
    prompt_template_id=template_id if selected_template != "All" else None,
    dataset_id=dataset_id if selected_dataset != "All" else None,
)

st.dataframe(runs, use_container_width=True)

if runs:
    run_label_map = {
        f"#{row['id']} | {row['run_name']} | {row['prompt_template_name']} v{row['version_number']}": row
        for row in runs
    }
    selected_run_label = st.selectbox("Inspect run", options=list(run_label_map.keys()))
    selected_run = run_label_map[selected_run_label]
    detail = context.run_manager.get_run_detail(selected_run["id"])
    assert detail is not None

    metric_columns = st.columns(4)
    metric_columns[0].metric("Average Score", f"{detail['average_overall_score']:.2f}")
    metric_columns[1].metric("Pass Rate", f"{detail['pass_rate']:.0%}")
    metric_columns[2].metric("Average Latency", f"{detail['average_latency_ms']:.2f} ms")
    metric_columns[3].metric("High-Risk Avg", f"{detail['average_hallucination_risk']:.2f}")

    st.subheader("Run Results")
    st.dataframe(detail["results"], use_container_width=True)

    flagged = [row for row in detail["results"] if row["risk_bucket"] == "high" or row["flags"]]
    if flagged:
        st.subheader("Flagged Results")
        st.dataframe(flagged, use_container_width=True)
