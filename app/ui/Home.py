from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


st.set_page_config(
    page_title="AI Governance & LLM Evaluation Workbench",
    page_icon="AI",
    layout="wide",
)

context = get_app_context()
snapshot = context.run_manager.get_dashboard_snapshot()
totals = snapshot["totals"]

st.title(context.settings.app_name)
st.caption(
    "Production-style local governance workbench for prompt testing, evaluation, manual review, and audit-style reporting."
)

metric_columns = st.columns(5)
metric_columns[0].metric("Total Runs", totals["runs"])
metric_columns[1].metric("Total Results", totals["results"])
metric_columns[2].metric("Average Score", f"{totals['average_score']:.2f}")
metric_columns[3].metric("Pass Rate", f"{totals['pass_rate']:.0%}")
metric_columns[4].metric("High-Risk Flags", totals["high_risk_count"])

left, right = st.columns([1.5, 1.0])
with left:
    st.subheader("Why This Matters")
    st.markdown(
        """
        This workbench is designed for teams that need more than a chatbot demo.
        It supports prompt versioning, local model evaluation, batch test runs, explainable heuristics,
        manual review, and exportable governance summaries that can be used in internal AI quality workflows.
        """
    )

    st.subheader("What You Can Do")
    st.markdown(
        """
        - Create and version prompts for specific AI use cases
        - Upload or reuse evaluation datasets with references and format expectations
        - Run single tests or batch evaluations against a local Hugging Face model
        - Flag unsupported or high-risk outputs for manual review
        - Compare model and prompt performance
        - Generate audit-style markdown reports
        """
    )

with right:
    st.subheader("Default Model Choice")
    st.info(
        "Default model: google/flan-t5-base. It offers the best balance here between CPU feasibility and useful instruction-following behavior."
    )
    st.subheader("Quick Start")
    st.markdown(
        """
        1. Review or create prompts in **Prompt Library**
        2. Inspect sample data in **Datasets**
        3. Run experiments in **Experiment Runner**
        4. Review flagged outputs in **Review Queue**
        5. Export a governance summary in **Reports**
        """
    )

st.subheader("Recent Activity")
st.dataframe(snapshot["recent_runs"] or [], use_container_width=True)

with st.expander("Recent Audit Log"):
    st.dataframe(context.audit_service.list_logs(limit=20), use_container_width=True)
