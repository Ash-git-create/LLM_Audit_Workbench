from __future__ import annotations

import streamlit as st

from app.ui.app_context import get_app_context


context = get_app_context()
snapshot = context.run_manager.get_dashboard_snapshot()
totals = snapshot["totals"]


def render_bar_chart(data: list[dict], *, x_field: str, y_field: str, title: str) -> None:
    if not data:
        st.info(f"No data available for {title.lower()}.")
        return
    st.subheader(title)
    st.vega_lite_chart(
        {"values": data},
        {
            "mark": {"type": "bar", "cornerRadiusTopLeft": 6, "cornerRadiusTopRight": 6},
            "encoding": {
                "x": {"field": x_field, "type": "nominal", "sort": "-y"},
                "y": {"field": y_field, "type": "quantitative"},
                "tooltip": [{"field": key, "type": "nominal"} for key in data[0].keys()],
            },
            "height": 300,
        },
        use_container_width=True,
    )


def render_line_chart(data: list[dict], *, x_field: str, y_field: str, title: str) -> None:
    if not data:
        st.info(f"No data available for {title.lower()}.")
        return
    st.subheader(title)
    st.vega_lite_chart(
        {"values": data},
        {
            "mark": {"type": "line", "point": True},
            "encoding": {
                "x": {"field": x_field, "type": "ordinal"},
                "y": {"field": y_field, "type": "quantitative"},
                "tooltip": [{"field": key, "type": "nominal"} for key in data[0].keys()],
            },
            "height": 280,
        },
        use_container_width=True,
    )


st.title("Dashboard")
st.caption("Operational overview for evaluation quality, latency, risk, and governance triage.")

metric_columns = st.columns(5)
metric_columns[0].metric("Runs", totals["runs"])
metric_columns[1].metric("Results", totals["results"])
metric_columns[2].metric("Avg Score", f"{totals['average_score']:.2f}")
metric_columns[3].metric("Pass Rate", f"{totals['pass_rate']:.0%}")
metric_columns[4].metric("High-Risk Cases", totals["high_risk_count"])

left, right = st.columns(2)
with left:
    render_bar_chart(snapshot["model_comparison"], x_field="model_name", y_field="average_score", title="Model Comparison")
    render_line_chart(snapshot["latency_trend"], x_field="run_name", y_field="average_latency_ms", title="Latency Trend")
with right:
    render_bar_chart(snapshot["prompt_comparison"], x_field="prompt_version", y_field="average_score", title="Prompt Version Comparison")
    st.subheader("Pass / Fail Distribution")
    st.dataframe([snapshot["pass_fail_distribution"]], use_container_width=True)

st.subheader("Flagged High-Risk Cases")
st.dataframe(snapshot["flagged_cases"], use_container_width=True)

st.subheader("Recent Reviewed Failures")
st.dataframe(snapshot["recent_reviewed_failures"], use_container_width=True)
