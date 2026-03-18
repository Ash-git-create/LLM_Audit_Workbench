from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Prompt Library")
st.caption("Create, version, and inspect prompt templates used in evaluation runs.")

left, right = st.columns([1.0, 1.2])

with left:
    with st.form("create_prompt_template", clear_on_submit=True):
        st.subheader("Create Template")
        name = st.text_input("Template name")
        use_case = st.text_input("Use case", placeholder="Grounded factual QA")
        description = st.text_area("Description", height=100)
        tags = st.text_input("Tags", placeholder="governance, factual, grounded")
        input_variables = st.text_input(
            "Input variables",
            value="input_query, reference_context, expected_format",
        )
        template_body = st.text_area(
            "Template body",
            height=220,
            placeholder=(
                "You are an internal AI assistant.\n\n"
                "Question: {input_query}\n"
                "Reference context: {reference_context}\n"
                "Required format: {expected_format}\n\n"
                "Answer using only supported information."
            ),
        )
        change_notes = st.text_input("Change notes", value="Initial version")
        actor = st.text_input("Actor", value="portfolio_admin")
        submitted = st.form_submit_button("Create template")
        if submitted:
            context.prompt_manager.create_template(
                name=name,
                description=description,
                use_case=use_case,
                tags=tags,
                template_body=template_body,
                input_variables=input_variables,
                change_notes=change_notes,
                actor=actor,
            )
            st.success("Prompt template created.")
            st.rerun()

templates = context.prompt_manager.list_templates()

with right:
    st.subheader("Existing Templates")
    if not templates:
        st.info("No prompts yet. Create one on the left to start evaluating runs.")
    else:
        selected_label = st.selectbox(
            "Select a prompt",
            options=[f"{row['name']} (v{row['active_version_number']})" for row in templates],
        )
        selected_index = [f"{row['name']} (v{row['active_version_number']})" for row in templates].index(
            selected_label
        )
        selected_template = templates[selected_index]
        detail = context.prompt_manager.get_template_detail(selected_template["id"])
        assert detail is not None

        st.markdown(f"**Use case:** {detail['use_case'] or 'Not set'}")
        st.markdown(f"**Tags:** {', '.join(detail['tags']) or 'None'}")
        st.markdown(detail["description"] or "_No description provided._")
        st.dataframe(detail["versions"], use_container_width=True)

        with st.form("update_prompt_metadata"):
            st.subheader("Update Metadata")
            description = st.text_area("Description", value=detail["description"], height=100)
            use_case = st.text_input("Use case", value=detail["use_case"])
            tags = st.text_input("Tags", value=", ".join(detail["tags"]))
            actor = st.text_input("Actor", value="portfolio_admin", key="prompt_actor_metadata")
            update_metadata = st.form_submit_button("Save metadata")
            if update_metadata:
                context.prompt_manager.update_template_metadata(
                    template_id=detail["id"],
                    description=description,
                    use_case=use_case,
                    tags=tags,
                    actor=actor,
                )
                st.success("Prompt metadata updated.")
                st.rerun()

        latest_version = detail["versions"][0]
        with st.form("add_prompt_version"):
            st.subheader("Add New Version")
            template_body = st.text_area(
                "Template body",
                value=latest_version["template_body"],
                height=220,
            )
            input_variables = st.text_input(
                "Input variables",
                value=", ".join(latest_version["input_variables"]),
            )
            change_notes = st.text_input("Change notes", placeholder="What changed in this version?")
            actor = st.text_input("Actor", value="portfolio_admin", key="prompt_actor_version")
            add_version = st.form_submit_button("Create new version")
            if add_version:
                context.prompt_manager.add_version(
                    template_id=detail["id"],
                    template_body=template_body,
                    input_variables=input_variables,
                    change_notes=change_notes,
                    actor=actor,
                )
                st.success("New prompt version created.")
                st.rerun()
