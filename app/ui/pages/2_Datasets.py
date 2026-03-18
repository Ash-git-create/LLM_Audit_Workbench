from __future__ import annotations

import streamlit as st

from app.services.dataset_manager import DatasetValidationError
from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Datasets")
st.caption("Upload evaluation datasets or inspect the included laptop-friendly sample sets.")

left, right = st.columns([1.0, 1.2])

with left:
    with st.form("upload_dataset", clear_on_submit=True):
        st.subheader("Upload Dataset")
        name = st.text_input("Dataset name")
        description = st.text_area("Description", height=100)
        tags = st.text_input("Tags", placeholder="sample, support, grounded")
        actor = st.text_input("Actor", value="portfolio_admin")
        uploaded_file = st.file_uploader("CSV or JSON", type=["csv", "json"])
        submit_upload = st.form_submit_button("Import dataset")
        if submit_upload and uploaded_file is not None:
            try:
                context.dataset_manager.import_dataset_bytes(
                    name=name,
                    description=description,
                    source_filename=uploaded_file.name,
                    data=uploaded_file.getvalue(),
                    tags=tags,
                    actor=actor,
                )
                st.success("Dataset imported.")
                st.rerun()
            except DatasetValidationError as error:
                st.error(str(error))

    st.info(
        "Required dataset schema: `input_query` plus either `reference_answer` or `reference_context`. Optional fields: `expected_format`, `category`, and `metadata`."
    )

datasets = context.dataset_manager.list_datasets()
with right:
    st.subheader("Available Datasets")
    st.dataframe(datasets, use_container_width=True)
    if datasets:
        selected_name = st.selectbox("Inspect dataset", options=[row["name"] for row in datasets])
        selected_dataset = next(row for row in datasets if row["name"] == selected_name)
        detail = context.dataset_manager.get_dataset_detail(selected_dataset["id"])
        assert detail is not None
        st.markdown(detail["description"] or "_No description provided._")
        st.markdown(f"**Source file:** {detail['source_filename']}")
        st.markdown(f"**Record count:** {detail['record_count']}")
        st.dataframe(detail["records"][:25], use_container_width=True)
