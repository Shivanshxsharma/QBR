"""
dashboard_agent.py — QBR Copilot Dashboard Agent

A terminal ADK node that bypasses the LLM entirely to perform a pure
data-to-HTML transformation. It generates a self-contained, premium
executive BI dashboard using Plotly.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from tools.data_tools import load_data, SCHEMA

logger = logging.getLogger(__name__)

# Ensure output directory exists
_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
_OUTPUT_DIR.mkdir(exist_ok=True)


def dashboard_agent(
    final_validated_report: Optional[dict[str, Any]] = None,
    significance_results: Optional[dict[str, Any]] = None,
) -> dict:
    """Generate a standalone HTML dashboard from the state data using Plotly."""
    try:
        # 1. Extract data safely
        markdown_report = final_validated_report.get("final_report_markdown", "") if final_validated_report else ""
        findings = significance_results.get("ranked_findings", []) if significance_results else []

        if not findings:
             findings = [{"metric": "Unknown", "dimension_value": "Unknown", "pct_change": 0, "delta": 0, "is_material": False}]

        # 2. Load historical data for trend chart
        csv_path = Path(__file__).resolve().parent.parent / "data" / "myntra_q4_2025_sales.csv"
        df = load_data(str(csv_path))
        
        date_col = SCHEMA.get("date_col") or "date"
        numeric_metrics = SCHEMA.get("numeric_metrics", [])
        if not numeric_metrics:
            numeric_metrics = ["revenue"] # fallback
            
        categorical_dims = SCHEMA.get("categorical_dims", [])
        if not categorical_dims:
            categorical_dims = ["region"] # fallback

        # If date is datetime, we can leave it or convert to string. 
        # Plotly handles datetimes natively.
        # We will use the date_col directly for the X-axis.

        # 3. Build Plotly Trend Chart
        # Use the first dimension for the grouping of lines
        top_dimension = categorical_dims[0]
        assert top_dimension in categorical_dims, f"Dimension {top_dimension} not in categorical_dims"
        assert df[top_dimension].nunique() <= 50, f"Dimension {top_dimension} has > 50 unique values"
        
        # Aggregate by date_col and dimension
        sum_metrics = {"revenue", "units_sold", "marketing_spend"}
        mean_metrics = {"avg_selling_price", "customer_rating", "delivery_days"}
        
        agg_dict = {}
        for metric in numeric_metrics:
            if metric in sum_metrics:
                agg_dict[metric] = "sum"
            elif metric in mean_metrics:
                agg_dict[metric] = "mean"
            else:
                agg_dict[metric] = "sum" # default to sum

        trend_df = df.groupby([date_col, top_dimension]).agg(agg_dict).reset_index()
        fig_trend = go.Figure()
        
        dim_values = trend_df[top_dimension].unique()
        colors = px.colors.qualitative.Plotly
        traces_per_metric = len(dim_values)
        
        for m_idx, metric in enumerate(numeric_metrics):
            for d_idx, dim_val in enumerate(dim_values):
                sub_df = trend_df[trend_df[top_dimension] == dim_val]
                # Sort by date for proper line rendering
                sub_df = sub_df.sort_values(date_col)
                fig_trend.add_trace(go.Scatter(
                    x=sub_df[date_col],
                    y=sub_df[metric],
                    mode='lines+markers',
                    name=str(dim_val),
                    legendgroup=str(dim_val),
                    marker_color=colors[d_idx % len(colors)],
                    visible=(m_idx == 0) # Only first metric is visible initially
                ))
                
        # Dropdown for metrics
        buttons = []
        for m_idx, metric in enumerate(numeric_metrics):
            visibility = [False] * (len(numeric_metrics) * traces_per_metric)
            for i in range(traces_per_metric):
                visibility[m_idx * traces_per_metric + i] = True
            
            buttons.append(dict(
                label=metric.replace('_', ' ').title(),
                method="update",
                args=[{"visible": visibility},
                      {"title": f"{metric.replace('_', ' ').title()} by {top_dimension.replace('_', ' ').title()} Over Time"}]
            ))
            
        fig_trend.update_layout(
            template="plotly_dark",
            updatemenus=[dict(
                active=0,
                buttons=buttons,
                x=0.01,
                xanchor="left",
                y=1.15,
                yanchor="top",
                bgcolor="#1a1d24",
                bordercolor="#2a2d35",
                font=dict(color="#e6e6e6")
            )],
            title=f"{numeric_metrics[0].replace('_', ' ').title()} by {top_dimension.replace('_', ' ').title()} Over Time",
            paper_bgcolor="#1a1d24",
            plot_bgcolor="#1a1d24",
            font=dict(family="Inter", color="#e6e6e6"),
            margin=dict(t=80, b=20, l=40, r=20),
            height=350,
            hovermode="x unified"
        )
        
        trend_html = fig_trend.to_html(full_html=False, include_plotlyjs='cdn')

        # 4. Build Plotly Bar Chart (Breakdown Chart)
        # Dropdown for dimensions
        fig_bar = go.Figure()
        metric_for_bar = numeric_metrics[0]
        
        for d_idx, dim in enumerate(categorical_dims):
            dim_df = df.groupby(dim)[metric_for_bar].mean().reset_index()
            # Sort by metric descending
            dim_df = dim_df.sort_values(metric_for_bar, ascending=False)
            fig_bar.add_trace(go.Bar(
                x=dim_df[dim],
                y=dim_df[metric_for_bar],
                name=str(dim),
                visible=(d_idx == 0),
                marker_color="#3b82f6"
            ))
            
        bar_buttons = []
        for d_idx, dim in enumerate(categorical_dims):
            visibility = [i == d_idx for i in range(len(categorical_dims))]
            bar_buttons.append(dict(
                label=dim.replace('_', ' ').title(),
                method="update",
                args=[{"visible": visibility},
                      {"title": f"Total {metric_for_bar.replace('_', ' ').title()} Breakdown by {dim.replace('_', ' ').title()}"}]
            ))
            
        fig_bar.update_layout(
            template="plotly_dark",
            updatemenus=[dict(
                active=0, 
                buttons=bar_buttons, 
                x=0.01, 
                xanchor="left", 
                y=1.15, 
                yanchor="top",
                bgcolor="#1a1d24",
                bordercolor="#2a2d35",
                font=dict(color="#e6e6e6")
            )],
            title=f"Total {metric_for_bar.replace('_', ' ').title()} Breakdown by {categorical_dims[0].replace('_', ' ').title()}" if categorical_dims else "Breakdown",
            paper_bgcolor="#1a1d24",
            plot_bgcolor="#1a1d24",
            font=dict(family="Inter", color="#e6e6e6"),
            margin=dict(t=80, b=20, l=40, r=20),
            height=300
        )
        bar_html = fig_bar.to_html(full_html=False, include_plotlyjs=False)

        # 5. Extract Insights and Overview
        recommendations = []
        for line in markdown_report.split("\n"):
            if "Recommended Action" in line:
                recommendations.append(line.replace("- **Recommended Action**:", "").strip())
        
        overview = ""
        if "**Executive Overview**" in markdown_report:
            parts = markdown_report.split("**Executive Overview**")
            if len(parts) > 1:
                overview = parts[1].split("##")[0].strip()

        # 6. KPI Cards dynamically generated from findings
        kpi_cards_html = ""
        for f in findings:
            metric = f.get('metric', 'Metric')
            dim_val = f.get('dimension_value', 'Unknown')
            pct = f.get('pct_change', 0.0)
            color = "positive" if pct >= 0 else "negative"
            sign = "+" if pct > 0 else ""
            kpi_cards_html += f"""
            <div class="kpi-card">
                <div class="kpi-label">{metric.replace('_', ' ').title()}</div>
                <div class="kpi-value {color}">{sign}{pct:.1f}%</div>
                <div class="kpi-subtext">{dim_val}</div>
            </div>
            """

        recs_html = "".join([f"<li>{r}</li>" for r in recommendations]) or "<li>No specific actions recommended.</li>"

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>QBR Executive Dashboard (Plotly)</title>
    <style>
        :root {{
            --bg-body: #0d1117;
            --bg-card: #1a1d24;
            --bg-sidebar: #111318;
            --text-main: #e6e6e6;
            --text-muted: #94a3b8;
            --accent: #3b82f6;
            --positive: #4ade80;
            --negative: #f87171;
            --neutral: #94a3b8;
            --border-color: #2a2d35;
        }}
        body {{
            margin: 0;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg-body);
            color: var(--text-main);
            display: flex;
            height: 100vh;
            overflow: hidden;
        }}
        .sidebar {{
            width: 320px;
            background-color: var(--bg-sidebar);
            color: #ffffff;
            padding: 2rem;
            display: flex;
            flex-direction: column;
            overflow-y: auto;
            border-right: 1px solid var(--border-color);
        }}
        .sidebar h1 {{ margin-top: 0; font-size: 1.5rem; color: #ffffff; }}
        .overview {{ font-size: 0.95rem; line-height: 1.6; color: var(--text-muted); margin-top: 1.5rem; }}
        
        .main-content {{
            flex: 1;
            padding: 2rem 3rem;
            overflow-y: auto;
        }}
        
        .header {{ margin-bottom: 2rem; }}
        .header h2 {{ margin: 0; font-size: 1.8rem; font-weight: 600; color: #ffffff; }}
        
        .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1.5rem; margin-bottom: 2rem; }}
        .kpi-card {{ background: var(--bg-card); padding: 1.5rem; border-radius: 12px; border: 1px solid var(--border-color); box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); }}
        .kpi-label {{ font-size: 0.85rem; color: var(--text-muted); text-transform: uppercase; font-weight: 600; margin-bottom: 0.5rem; }}
        .kpi-value {{ font-size: 2rem; font-weight: 700; margin: 0; color: #ffffff; }}
        .kpi-subtext {{ font-size: 0.85rem; margin-top: 0.5rem; }}
        .positive {{ color: var(--positive); }}
        .negative {{ color: var(--negative); }}
        .neutral {{ color: var(--neutral); }}
        
        .charts-column {{
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
        }}
        
        .chart-card {{ background: var(--bg-card); padding: 1rem; border-radius: 12px; border: 1px solid var(--border-color); box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); }}
        
        .insights-panel {{ background: rgba(255,255,255,0.05); padding: 1.5rem; border-radius: 12px; margin-top: 2rem; border: 1px solid var(--border-color); }}
        .insights-panel h3 {{ margin-top: 0; font-size: 1.1rem; margin-bottom: 1rem; color: #ffffff; }}
        .insights-panel ul {{ padding-left: 1.2rem; margin: 0; }}
        .insights-panel li {{ margin-bottom: 1rem; font-size: 0.95rem; line-height: 1.5; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="sidebar">
        <h1>QBR Copilot</h1>
        <div class="overview">
            <strong>Executive Overview</strong><br><br>
            {overview}
        </div>
        <div class="insights-panel">
            <h3>Key Insights & Actions</h3>
            <ul>
                {recs_html}
            </ul>
        </div>
    </div>
    <div class="main-content">
        <div class="header">
            <h2>Business Performance Dashboard</h2>
        </div>
        <div class="kpi-grid">
            {kpi_cards_html}
        </div>
        <div class="charts-column">
            <div class="chart-card">
                {trend_html}
            </div>
            <div class="chart-card">
                {bar_html}
            </div>
        </div>
    </div>
</body>
</html>"""
        
        timestamp = datetime.now().strftime("%Y%md_%H%M%S")
        filepath = _OUTPUT_DIR / f"dashboard_{timestamp}.html"
        filepath.write_text(html_content, encoding="utf-8")
        
        logger.info(f"Dashboard saved to {{filepath}}")

        return {
            "status": "success",
            "dashboard_path": str(filepath)
        }

    except Exception as exc:
        logger.error(f"Failed to generate Plotly dashboard: {{exc}}")
        return {
            "status": "error",
            "error": str(exc)
        }
