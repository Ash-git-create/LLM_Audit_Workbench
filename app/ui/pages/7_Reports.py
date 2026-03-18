from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Reports")
st.caption("Generate and download governance-style markdown summaries for completed runs.")

runs = context.run_manager.list_runs()
if not runs:
    st.info("Run at least one evaluation before generating reports.")
    st.stop()

run_label_map = {
    f"#{row['id']} | {row['run_name']} | {row['prompt_template_name']} v{row['version_number']}": row
    for row in runs
}
selected_label = st.selectbox("Select run", options=list(run_label_map.keys()))
selected_run = run_label_map[selected_label]
actor = st.text_input("Actor", value="portfolio_admin")

if st.button("Generate report"):
    filename, report = context.report_generator.generate_run_report(
        run_id=selected_run["id"],
        actor=actor,
    )
    st.session_state["latest_report"] = {"filename": filename, "content": report}

if "latest_report" in st.session_state:
    latest_report = st.session_state["latest_report"]
    st.download_button(
        label="Download markdown report",
        data=latest_report["content"],
        file_name=latest_report["filename"],
        mime="text/markdown",
    )
    st.markdown(latest_report["content"])
