from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def forward_curve_figure(frame: pd.DataFrame, commodity_label: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["contract_date"],
            y=frame["price"],
            mode="lines+markers",
            marker={"size": 10, "color": frame["percentile_rank"], "colorscale": "RdYlGn_r", "showscale": True},
            line={"width": 3, "color": "#0B1F2A"},
            customdata=frame[["contract_code", "percentile_rank", "signal_strength"]],
            hovertemplate="%{customdata[0]}<br>%{x|%b %Y}<br>Price: %{y:.2f}<br>Percentile: %{customdata[1]:.1f}<br>Signal: %{customdata[2]}<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"{commodity_label} Forward Curve",
        xaxis_title="Contract Month",
        yaxis_title="Price",
        margin={"l": 10, "r": 10, "t": 50, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.7)",
    )
    return fig


def trend_figure(frame: pd.DataFrame, commodity_label: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frame["trend_date"], y=frame["close"], name="Close", line={"color": "#102A43", "width": 2}))
    fig.add_trace(go.Scatter(x=frame["trend_date"], y=frame["ema_fast"], name="EMA Fast", line={"color": "#D97706", "width": 1.5}))
    fig.add_trace(go.Scatter(x=frame["trend_date"], y=frame["ema_medium"], name="EMA Medium", line={"color": "#059669", "width": 1.5}))
    fig.add_trace(go.Scatter(x=frame["trend_date"], y=frame["ema_slow"], name="EMA Slow", line={"color": "#7C3AED", "width": 1.5}))
    fig.update_layout(
        title=f"{commodity_label} Trend Regime",
        xaxis_title="Date",
        yaxis_title="Price",
        margin={"l": 10, "r": 10, "t": 50, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.7)",
        legend={"orientation": "h"},
    )
    return fig


def relative_value_figure(frame: pd.DataFrame, commodity_label: str) -> go.Figure:
    fig = px.scatter(
        frame,
        x="rv_date",
        y="percentile_rank",
        color="percentile_signal",
        color_continuous_scale="RdYlGn",
        hover_data=["contract_close", "target"],
        title=f"{commodity_label} Relative-Value Percentile",
    )
    fig.add_hline(y=20, line_dash="dash", line_color="#065F46")
    fig.add_hline(y=80, line_dash="dash", line_color="#991B1B")
    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Percentile Rank",
        margin={"l": 10, "r": 10, "t": 50, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.7)",
    )
    return fig


def signal_timeline_figure(frame: pd.DataFrame, commodity_label: str) -> go.Figure:
    buys = frame.loc[frame["buy_signal"] > 0].copy()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["signal_date"],
            y=frame["close_price"],
            mode="lines",
            name="Close",
            line={"color": "#334E68", "width": 2},
        )
    )
    if not buys.empty:
        fig.add_trace(
            go.Scatter(
                x=buys["signal_date"],
                y=buys["close_price"],
                mode="markers",
                name="Buy Signal",
                marker={"size": 12, "symbol": "triangle-up", "color": "#15803D"},
                customdata=buys[["current_signal", "previous_signal"]],
                hovertemplate="%{x|%Y-%m-%d}<br>Close: %{y:.2f}<br>Current: %{customdata[0]}<br>Previous: %{customdata[1]}<extra></extra>",
            )
        )
    fig.update_layout(
        title=f"{commodity_label} Buy Signal Timeline",
        xaxis_title="Date",
        yaxis_title="Price",
        margin={"l": 10, "r": 10, "t": 50, "b": 10},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.7)",
        legend={"orientation": "h"},
    )
    return fig
