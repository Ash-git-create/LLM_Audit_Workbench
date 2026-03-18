from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
st.title("Review Queue")
st.caption("Review flagged outputs, capture analyst notes, and override automatic decisions when necessary.")

filters = st.columns(3)
flagged_only = filters[0].checkbox("Flagged only", value=True)
reviewed_only = filters[1].checkbox("Reviewed only", value=False)
unreviewed_only = filters[2].checkbox("Unreviewed only", value=True)

queue = context.run_manager.list_results(
    flagged_only=flagged_only,
    reviewed_only=reviewed_only,
    unreviewed_only=unreviewed_only,
    limit=200,
)

st.dataframe(queue, use_container_width=True)

if queue:
    result_map = {
        f"#{row['id']} | {row['run_name']} | {row['risk_bucket']} | score {row['overall_score']:.2f}": row
        for row in queue
    }
    selected_label = st.selectbox("Select result", options=list(result_map.keys()))
    result = result_map[selected_label]

    left, right = st.columns([1.2, 1.0])
    with left:
        st.markdown(f"**Input query:** {result['input_query']}")
        st.markdown("**Model output**")
        st.text_area("Output", value=result["model_output"], height=240, key="review_output")
        st.markdown("**Reference context**")
        st.text_area("Context", value=result.get("reference_context", ""), height=180, key="review_context")

    with right:
        st.metric("Overall score", f"{result['overall_score']:.2f}")
        st.metric("Risk bucket", result["risk_bucket"])
        st.metric("Automatic pass", "Pass" if result["passed"] else "Fail")
        st.markdown(f"**Flags:** {', '.join(result['flags']) or 'None'}")
        st.markdown("**Unsupported claims**")
        st.dataframe(result["unsupported_claims"], use_container_width=True)

    with st.form("save_review_form"):
        reviewer_name = st.text_input("Reviewer", value="qa_reviewer")
        verdict = st.selectbox("Verdict", options=["correct", "partially_correct", "incorrect"])
        override_option = st.selectbox(
            "Override automatic decision",
            options=["no_override", "force_pass", "force_fail"],
        )
        notes = st.text_area("Reviewer notes", height=120)
        save_review = st.form_submit_button("Save review")
        if save_review:
            override_pass = None
            if override_option == "force_pass":
                override_pass = True
            if override_option == "force_fail":
                override_pass = False
            context.review_manager.save_review(
                run_result_id=result["id"],
                reviewer_name=reviewer_name,
                verdict=verdict,
                override_pass=override_pass,
                notes=notes,
            )
            st.success("Review saved.")
            st.rerun()
