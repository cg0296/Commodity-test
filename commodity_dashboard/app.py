from __future__ import annotations

import pandas as pd
import streamlit as st

from commodity_dashboard.charts import (
    forward_curve_figure,
    relative_value_figure,
    signal_timeline_figure,
    trend_figure,
)
from commodity_dashboard.data import CommodityRepository, connect_repository


def main() -> None:
    st.set_page_config(page_title="Commodity Quant Dashboard", page_icon=":chart_with_upwards_trend:", layout="wide")
    _inject_styles()

    repository = connect_repository()
    commodities = repository.list_commodities()

    st.title("Commodity Quant Dashboard")
    st.caption(
        "Forward curves, buy signals, trend regime, and relative-value context sourced from `SDW` when a database connection is configured."
    )

    with st.sidebar:
        st.subheader("Market Lens")
        data_mode = "Live SQL" if repository.client.is_live else "Demo"
        st.metric("Data Mode", data_mode)
        group_options = ["All"] + sorted(commodities["group_name"].fillna("Other").unique().tolist())
        selected_group = st.selectbox("Commodity group", group_options)
        universe = commodities if selected_group == "All" else commodities.loc[commodities["group_name"] == selected_group]
        symbol = st.selectbox(
            "Commodity",
            universe["symbol"].tolist(),
            format_func=lambda value: _symbol_label(commodities, value),
        )
        st.caption("Switching commodity refreshes every panel from the same analytics surface.")

    selected = commodities.loc[commodities["symbol"] == symbol].iloc[0]
    forward_curve = repository.forward_curve(symbol)
    signals = repository.signal_history(symbol)
    trend = repository.trend_history(symbol)
    relative_value = repository.relative_value_history(symbol)

    latest_curve = forward_curve.iloc[0] if not forward_curve.empty else None
    latest_signal = signals.iloc[-1] if not signals.empty else None
    latest_trend = trend.iloc[-1] if not trend.empty else None
    latest_rv = relative_value.iloc[-1] if not relative_value.empty else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Commodity", selected["label"])
    c2.metric("Curve Shape", _curve_shape(forward_curve))
    c3.metric("Trend Regime", latest_trend["overall_trend"] if latest_trend is not None else "N/A")
    c4.metric("Percentile Rank", f"{latest_rv['percentile_rank']:.1f}" if latest_rv is not None else "N/A")

    left, right = st.columns([1.45, 1])

    with left:
        st.plotly_chart(forward_curve_figure(forward_curve, selected["label"]), use_container_width=True)
        st.plotly_chart(trend_figure(trend, selected["label"]), use_container_width=True)

    with right:
        st.markdown("### Quant Readout")
        st.dataframe(_quant_snapshot(selected, latest_curve, latest_signal, latest_trend, latest_rv), use_container_width=True)
        st.plotly_chart(signal_timeline_figure(signals, selected["label"]), use_container_width=True)

    st.plotly_chart(relative_value_figure(relative_value, selected["label"]), use_container_width=True)

    exp1, exp2 = st.columns(2)
    with exp1:
        st.markdown("### Forward Curve Table")
        curve_table = forward_curve[["contract_code", "contract_date", "price", "percentile_rank", "signal_strength"]].copy()
        curve_table["contract_date"] = pd.to_datetime(curve_table["contract_date"]).dt.strftime("%Y-%m-%d")
        st.dataframe(curve_table, use_container_width=True, hide_index=True)
    with exp2:
        st.markdown("### Recent Buy Signals")
        signal_table = signals.tail(12).sort_values("signal_date", ascending=False).copy()
        signal_table["signal_date"] = pd.to_datetime(signal_table["signal_date"]).dt.strftime("%Y-%m-%d")
        st.dataframe(signal_table, use_container_width=True, hide_index=True)


def _symbol_label(commodities: pd.DataFrame, symbol: str) -> str:
    row = commodities.loc[commodities["symbol"] == symbol].iloc[0]
    return f"{row['label']} ({symbol})"


def _curve_shape(forward_curve: pd.DataFrame) -> str:
    if len(forward_curve) < 2:
        return "N/A"
    spread = float(forward_curve["price"].iloc[-1] - forward_curve["price"].iloc[0])
    if spread > 0:
        return "Contango"
    if spread < 0:
        return "Backwardation"
    return "Flat"


def _quant_snapshot(selected, latest_curve, latest_signal, latest_trend, latest_rv) -> pd.DataFrame:
    rows = [
        {"Metric": "Symbol", "Value": selected["symbol"]},
        {"Metric": "Description", "Value": selected["description"]},
        {"Metric": "Group", "Value": selected["group_name"]},
        {"Metric": "Latest Contract", "Value": latest_curve["contract_code"] if latest_curve is not None else "N/A"},
        {"Metric": "Front Price", "Value": f"{latest_curve['price']:.2f}" if latest_curve is not None else "N/A"},
        {"Metric": "Latest Buy Signal", "Value": int(latest_signal["buy_signal"]) if latest_signal is not None else "N/A"},
        {"Metric": "Current Signal", "Value": latest_signal["current_signal"] if latest_signal is not None else "N/A"},
        {"Metric": "Trend", "Value": latest_trend["overall_trend"] if latest_trend is not None else "N/A"},
        {"Metric": "Total Score", "Value": latest_trend["total_score"] if latest_trend is not None else "N/A"},
        {"Metric": "RV Target", "Value": latest_rv["target"] if latest_rv is not None else "N/A"},
    ]
    return pd.DataFrame(rows)


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(219, 234, 254, 0.9), transparent 28%),
                radial-gradient(circle at top right, rgba(254, 240, 138, 0.45), transparent 22%),
                linear-gradient(180deg, #f8fafc 0%, #eef2f7 100%);
            color: #102a43;
        }
        [data-testid="stMetric"] {
            background: rgba(255,255,255,0.72);
            border: 1px solid rgba(16,42,67,0.08);
            padding: 0.9rem 1rem;
            border-radius: 16px;
            box-shadow: 0 8px 30px rgba(15, 23, 42, 0.05);
        }
        [data-testid="stDataFrame"] {
            background: rgba(255,255,255,0.78);
            border-radius: 18px;
            padding: 0.25rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
