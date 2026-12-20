"""Small, explicit charts for data profiles and SQL results."""
import pandas as pd
import plotly.graph_objects as go
from pandas.api.types import is_numeric_dtype

COLORS = ["#c8f18b", "#92c965", "#e4bf73", "#8db5a1"]


def style_chart(figure, title=None):
    figure.update_layout(
        title=title, template="plotly_dark", colorway=COLORS,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=24, r=20, t=42 if title else 20, b=24),
        font=dict(family="Consolas, Segoe UI, monospace", color="#c0cfb7"),
        height=330, hovermode="closest",
    )
    figure.update_xaxes(showgrid=False, automargin=True)
    figure.update_yaxes(gridcolor="#344a38", automargin=True)
    return figure


def profile_chart(data, column):
    series = data[column].dropna()
    if is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        fig = go.Figure(go.Histogram(x=series, nbinsx=35, marker_color=COLORS[0]))
        fig.update_layout(xaxis_title=column, yaxis_title="Rows")
    else:
        counts = series.astype(str).value_counts().head(12).sort_values()
        fig = go.Figure(go.Bar(x=counts.values, y=counts.index, orientation="h", marker_color=COLORS[1]))
        fig.update_layout(xaxis_title="Rows", yaxis_title=column)
    return style_chart(fig)


def result_chart(frame, x, y, kind):
    if not is_numeric_dtype(frame[y]):
        raise ValueError("Choose a numeric Y column.")
    if kind == "Line":
        trace = go.Scatter(x=frame[x], y=frame[y], mode="lines+markers", line=dict(color=COLORS[0]))
    elif kind == "Scatter":
        trace = go.Scatter(x=frame[x], y=frame[y], mode="markers", marker=dict(color=COLORS[1], size=9))
    else:
        trace = go.Bar(x=frame[x], y=frame[y], marker_color=COLORS[0])
    return style_chart(go.Figure(trace)).update_layout(xaxis_title=x, yaxis_title=y)
