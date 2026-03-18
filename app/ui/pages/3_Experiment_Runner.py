from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Experiment Runner")
st.caption("Run single tests or batch evaluations against the local model provider.")

templates = context.prompt_manager.list_templates()
datasets = context.dataset_manager.list_datasets()
models = context.run_manager.list_models()

if not templates:
    st.warning("Create at least one prompt template before running evaluations.")
    st.stop()


def _prompt_selection(key_prefix: str) -> tuple[int, int]:
    template_label_map = {f"{row['name']} (active v{row['active_version_number']})": row for row in templates}
    template_label = st.selectbox("Prompt template", options=list(template_label_map.keys()), key=f"{key_prefix}_template")
    template = template_label_map[template_label]
    detail = context.prompt_manager.get_template_detail(template["id"])
    assert detail is not None
    version_map = {f"v{row['version_number']}": row for row in detail["versions"]}
    version_label = st.selectbox("Prompt version", options=list(version_map.keys()), key=f"{key_prefix}_version")
    version = version_map[version_label]
    return template["id"], version["id"]


model_label_map = {f"{row['label']} [{row['model_id']}]": row for row in models}
default_model_label = next(label for label, row in model_label_map.items() if row["default"])

single_tab, batch_tab = st.tabs(["Single Inference", "Batch Evaluation"])

with single_tab:
    with st.form("single_run_form"):
        st.subheader("Single Inference")
        run_name = st.text_input("Run name", value="Single governance check")
        _, prompt_version_id = _prompt_selection("single")
        model_label = st.selectbox("Model", options=list(model_label_map.keys()), index=list(model_label_map.keys()).index(default_model_label))
        temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=float(context.settings.default_temperature), step=0.1)
        max_new_tokens = st.slider(
            "Max new tokens",
            min_value=32,
            max_value=256,
            value=int(context.settings.default_max_new_tokens),
            step=16,
        )
        input_query = st.text_area("Input query", height=100)
        reference_answer = st.text_area("Reference answer", height=100)
        reference_context = st.text_area("Reference context", height=140)
        expected_format = st.text_input("Expected format", value="short_answer")
        category = st.text_input("Category", value="manual")
        actor = st.text_input("Actor", value="ai_engineer")
        notes = st.text_area("Run notes", height=80)
        submit_single = st.form_submit_button("Run single evaluation")

    if submit_single:
        run = context.run_manager.execute_single_run(
            run_name=run_name,
            prompt_version_id=prompt_version_id,
            model_name=model_label_map[model_label]["model_id"],
            temperature=temperature,
            max_new_tokens=max_new_tokens,
            input_query=input_query,
            reference_answer=reference_answer,
            reference_context=reference_context,
            expected_format=expected_format,
            category=category,
            initiated_by=actor,
            notes=notes,
        )
        st.session_state["last_single_run"] = run

    if "last_single_run" in st.session_state:
        run = st.session_state["last_single_run"]
        result = run["results"][0]
        st.success(f"Single run completed with overall score {result['overall_score']:.2f}.")
        st.metric("Risk bucket", result["risk_bucket"])
        st.text_area("Model output", value=result["model_output"], height=220)
        st.dataframe([result], use_container_width=True)

with batch_tab:
    if not datasets:
        st.info("Upload or use a sample dataset before running batch evaluations.")
    else:
        with st.form("batch_run_form"):
            st.subheader("Batch Evaluation")
            run_name = st.text_input("Run name", value="Batch governance evaluation", key="batch_run_name")
            _, prompt_version_id = _prompt_selection("batch")
            dataset_label_map = {f"{row['name']} ({row['record_count']} rows)": row for row in datasets}
            dataset_label = st.selectbox("Dataset", options=list(dataset_label_map.keys()))
            model_label = st.selectbox(
                "Model",
                options=list(model_label_map.keys()),
                index=list(model_label_map.keys()).index(default_model_label),
                key="batch_model",
            )
            temperature = st.slider(
                "Temperature",
                min_value=0.0,
                max_value=1.0,
                value=float(context.settings.default_temperature),
                step=0.1,
                key="batch_temp",
            )
            max_new_tokens = st.slider(
                "Max new tokens",
                min_value=32,
                max_value=256,
                value=int(context.settings.default_max_new_tokens),
                step=16,
                key="batch_tokens",
            )
            actor = st.text_input("Actor", value="ai_engineer", key="batch_actor")
            notes = st.text_area("Run notes", height=80, key="batch_notes")
            submit_batch = st.form_submit_button("Run batch evaluation")

        if submit_batch:
            progress = st.progress(0.0)

            def _update_progress(current: int, total: int) -> None:
                progress.progress(current / total)

            run = context.run_manager.execute_batch_run(
                run_name=run_name,
                prompt_version_id=prompt_version_id,
                dataset_id=dataset_label_map[dataset_label]["id"],
                model_name=model_label_map[model_label]["model_id"],
                temperature=temperature,
                max_new_tokens=max_new_tokens,
                initiated_by=actor,
                notes=notes,
                progress_callback=_update_progress,
            )
            progress.progress(1.0)
            st.session_state["last_batch_run"] = run

        if "last_batch_run" in st.session_state:
            run = st.session_state["last_batch_run"]
            st.success(f"Batch run completed with pass rate {run['pass_rate']:.0%}.")
            st.dataframe(run["results"], use_container_width=True)
