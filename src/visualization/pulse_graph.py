import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
from typing import List, Dict, Optional
import json
from datetime import datetime


class PulseGraphVisualizer:
    def __init__(self):
        self.color_map = {
            "hot": "#FF0000",       # 🔴 RED - accelerating
            "cooling": "#0000FF",   # 🔵 BLUE - decelerating
            "stable": "#CCCCCC",    # ⚪ GRAY - stable
            "inactive": "#888888",  # ⚫ DARK GRAY - inactive
        }
        self.newly_trending_color = "#FFD700"  # 🟡 GOLD - newly trending

    def create_pulse_graph(self, momentum_data: List[Dict], top_n: int = 50, before_snapshot: Optional[Dict] = None) -> go.Figure:
        """
        Create trend direction chart showing which entities are trending up or down.
        
        Shows change in arrival rate from 2 days ago to today:
        - Y-axis: Entities sorted by trend direction
        - X-axis: Change in λ (lambda_today - lambda_2days)
        - Color: Hot (red), Cooling (blue), Stable (gray)
        - Bars point right (🔥 trending up) or left (❄️ trending down)
        
        Args:
            momentum_data: Current momentum analysis data
            top_n: Number of top entities to display
            before_snapshot: Optional snapshot from before news injection
        """
        df = pd.DataFrame(momentum_data[:top_n])
        
        df["change"] = df["lambda_today"] - df["lambda_2days"]
        df = df.sort_values("change", ascending=True)
        
        newly_trending = set()
        if before_snapshot and "entities" in before_snapshot:
            for entity in df["entity"]:
                old_trend = before_snapshot["entities"].get(entity)
                entity_rows = df[df["entity"] == entity]
                current_trend = entity_rows["trend"].values[0] if len(entity_rows) > 0 else None
                if old_trend and old_trend != "hot" and current_trend == "hot":
                    newly_trending.add(entity)
        
        fig = go.Figure()
        
        for trend in ["stable", "cooling", "hot"]:
            trend_df = df[df["trend"] == trend]
            if len(trend_df) == 0:
                continue
            
            if trend == "hot" and newly_trending:
                regular_hot_df = trend_df[~trend_df["entity"].isin(list(newly_trending))]
                newly_hot_df = trend_df[trend_df["entity"].isin(list(newly_trending))]
                
                if len(regular_hot_df) > 0:
                    fig.add_trace(
                        go.Bar(
                            y=regular_hot_df["entity"],
                            x=regular_hot_df["change"],
                            orientation="h",
                            name="Hot",
                            marker=dict(
                                color=self.color_map[trend],
                                line=dict(width=0)
                            ),
                            hovertemplate=(
                                "<b>%{y}</b><br>"
                                + "Change: %{x:.4f} mentions/h<br>"
                                + "λ (2d ago): " + regular_hot_df["lambda_2days"].astype(str) + "/h<br>"
                                + "λ (today): " + regular_hot_df["lambda_today"].astype(str) + "/h<br>"
                                + "Velocity: " + regular_hot_df["velocity"].astype(str) + "<br>"
                                + "Acceleration: " + regular_hot_df["acceleration"].astype(str) + "<br>"
                                + "<extra></extra>"
                            )
                        )
                    )
                
                if len(newly_hot_df) > 0:
                    fig.add_trace(
                        go.Bar(
                            y=newly_hot_df["entity"],
                            x=newly_hot_df["change"],
                            orientation="h",
                            name="🆕 Newly Hot",
                            marker=dict(
                                color=self.color_map[trend],
                                line=dict(width=3, color=self.newly_trending_color),
                                pattern=dict(shape="x", size=4, solidity=0.3)
                            ),
                            hovertemplate=(
                                "<b>%{y} 🆕</b><br>"
                                + "Change: %{x:.4f} mentions/h<br>"
                                + "λ (2d ago): " + newly_hot_df["lambda_2days"].astype(str) + "/h<br>"
                                + "λ (today): " + newly_hot_df["lambda_today"].astype(str) + "/h<br>"
                                + "Velocity: " + newly_hot_df["velocity"].astype(str) + "<br>"
                                + "Acceleration: " + newly_hot_df["acceleration"].astype(str) + "<br>"
                                + "<b>🆕 NEWLY TRENDING</b><br>"
                                + "<extra></extra>"
                            )
                        )
                    )
            else:
                fig.add_trace(
                    go.Bar(
                        y=trend_df["entity"],
                        x=trend_df["change"],
                        orientation="h",
                        name=trend.capitalize(),
                        marker=dict(
                            color=self.color_map[trend],
                            line=dict(width=0)
                        ),
                        hovertemplate=(
                            "<b>%{y}</b><br>"
                            + "Change: %{x:.4f} mentions/h<br>"
                            + "λ (2d ago): " + trend_df["lambda_2days"].astype(str) + "/h<br>"
                            + "λ (today): " + trend_df["lambda_today"].astype(str) + "/h<br>"
                            + "Velocity: " + trend_df["velocity"].astype(str) + "<br>"
                            + "Acceleration: " + trend_df["acceleration"].astype(str) + "<br>"
                            + "<extra></extra>"
                        )
                    )
                )
        
        fig.add_vline(x=0, line_dash="solid", line_color="white", line_width=2, opacity=0.5)
        
        fig.add_annotation(
            x=df["change"].max() * 0.7, y=len(df) - 5,
            text="🔥 TRENDING UP",
            showarrow=False, font=dict(size=14, color="red"), opacity=0.6
        )
        fig.add_annotation(
            x=df["change"].min() * 0.7, y=5,
            text="❄️ TRENDING DOWN",
            showarrow=False, font=dict(size=14, color="blue"), opacity=0.6
        )
        
        title = "📊 Entity Trend Direction - Change in Arrival Rate (2 days ago → today)"
        if newly_trending:
            title += f" | 🆕 {len(newly_trending)} Newly Trending"
        
        fig.update_layout(
            title=title,
            xaxis_title="Change in λ (mentions/hour)",
            yaxis_title="Entity",
            template="plotly_dark",
            height=max(600, len(df) * 20),
            showlegend=True,
            hovermode="closest",
            xaxis=dict(
                showgrid=True,
                gridcolor="rgba(255,255,255,0.1)",
                zeroline=True,
                zerolinewidth=2,
                zerolinecolor="white"
            ),
            barmode="stack"
        )
        
        return fig
    
    def _add_momentum_scatter_trace(self, fig: go.Figure, trend_df: pd.DataFrame,
                                     trace_name: str, color: str, is_newly_trending: bool):
        """
        Add scatter plot trace showing velocity vs acceleration.
        Bubble size represents current arrival rate (λ_today).
        """
        fig.add_trace(
            go.Scatter(
                x=trend_df["velocity"],
                y=trend_df["acceleration"],
                mode="markers+text",
                name=trace_name,
                marker=dict(
                    size=trend_df["lambda_today"] * 150 + 15,
                    color=color,
                    line=dict(
                        width=4 if is_newly_trending else 2,
                        color=self.newly_trending_color if is_newly_trending else "white"
                    ),
                    symbol="star" if is_newly_trending else "circle",
                    opacity=0.9 if is_newly_trending else 0.7
                ),
                text=trend_df["entity"],
                textposition="top center",
                textfont=dict(
                    size=11 if is_newly_trending else 9,
                    color=self.newly_trending_color if is_newly_trending else "white",
                    family="Arial Black" if is_newly_trending else "Arial"
                ),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    + "Velocity: %{x:.4f} mentions/h²<br>"
                    + "Acceleration: %{y:.4f} mentions/h³<br>"
                    + "λ (current): " + trend_df["lambda_today"].astype(str) + "/h<br>"
                    + "λ (yesterday): " + trend_df["lambda_yesterday"].astype(str) + "/h<br>"
                    + "λ (2 days ago): " + trend_df["lambda_2days"].astype(str) + "/h<br>"
                    + ("<b>🆕 NEWLY TRENDING</b><br>" if is_newly_trending else "")
                    + "<extra></extra>"
                ),
            )
        )
    
    def _add_momentum_scatter_trace_to_subplot(self, fig: go.Figure, trend_df: pd.DataFrame,
                                                trace_name: str, color: str, 
                                                is_newly_trending: bool, row: int, col: int):
        """
        Add scatter plot trace showing velocity vs acceleration to subplot.
        Bubble size represents current arrival rate (λ_today).
        """
        fig.add_trace(
            go.Scatter(
                x=trend_df["velocity"],
                y=trend_df["acceleration"],
                mode="markers+text",
                name=trace_name,
                marker=dict(
                    size=trend_df["lambda_today"] * 100 + 10,
                    color=color,
                    line=dict(
                        width=3 if is_newly_trending else 2,
                        color=self.newly_trending_color if is_newly_trending else "white"
                    ),
                    symbol="star" if is_newly_trending else "circle",
                    opacity=0.9 if is_newly_trending else 0.7
                ),
                text=trend_df["entity"],
                textposition="top center",
                textfont=dict(
                    size=9 if is_newly_trending else 7,
                    color=self.newly_trending_color if is_newly_trending else "white",
                    family="Arial Black" if is_newly_trending else "Arial"
                ),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    + "Velocity: %{x:.4f} mentions/h²<br>"
                    + "Acceleration: %{y:.4f} mentions/h³<br>"
                    + "λ (current): " + trend_df["lambda_today"].astype(str) + "/h<br>"
                    + ("<b>🆕 NEWLY TRENDING</b><br>" if is_newly_trending else "")
                    + "<extra></extra>"
                ),
                showlegend=False,
                legendgroup=trace_name,
            ),
            row=row, col=col
        )
    
    def _add_entity_pulse_traces(self, fig: go.Figure, trend_df: pd.DataFrame, 
                                   time_numeric: List[int], trace_name: str, 
                                   color: str, is_newly_trending: bool):
        """
        Helper to add pulse traces for entities showing arrival rate evolution.
        Each entity gets a line connecting its lambda values across time periods.
        """
        first_idx = None
        for idx, row in trend_df.iterrows():
            if first_idx is None:
                first_idx = idx
            
            entity_name = str(row["entity"])
            lambda_values = [float(row["lambda_2days"]), float(row["lambda_yesterday"]), float(row["lambda_today"])]
            velocity = float(row["velocity"])
            acceleration = float(row["acceleration"])
            momentum = float(row["momentum_score"])
            
            fig.add_trace(
                go.Scatter(
                    x=time_numeric,
                    y=lambda_values,
                    mode="lines+markers",
                    name=entity_name,
                    line=dict(
                        color=color,
                        width=3 if is_newly_trending else 2,
                        dash='solid'
                    ),
                    marker=dict(
                        size=[8, 10, 15] if is_newly_trending else [6, 8, 12],
                        color=color,
                        line=dict(
                            width=4 if is_newly_trending else 2,
                            color=self.newly_trending_color if is_newly_trending else "white"
                        ),
                        symbol="star" if is_newly_trending else "circle",
                        opacity=0.9 if is_newly_trending else 0.7
                    ),
                    text=[entity_name, entity_name, entity_name],
                    textposition="top center",
                    textfont=dict(
                        size=11 if is_newly_trending else 9,
                        color=self.newly_trending_color if is_newly_trending else "white",
                        family="Arial Black" if is_newly_trending else "Arial"
                    ),
                    hovertemplate=(
                        f"<b>{entity_name}</b><br>"
                        + "Time: %{x}h ago<br>"
                        + "λ: %{y:.4f}/h<br>"
                        + f"Velocity: {velocity:.4f}<br>"
                        + f"Acceleration: {acceleration:.4f}<br>"
                        + f"Momentum: {momentum:.4f}<br>"
                        + ("<b>STATUS: NEWLY TRENDING</b><br>" if is_newly_trending else "")
                        + "<extra></extra>"
                    ),
                    legendgroup=trace_name,
                    showlegend=(idx == first_idx),
                )
            )
    
    def _add_entity_pulse_traces_to_subplot(self, fig: go.Figure, trend_df: pd.DataFrame, 
                                   time_numeric: List[int], trace_name: str, 
                                   color: str, is_newly_trending: bool, row: int, col: int):
        """
        Helper to add pulse traces for entities in subplots (for dashboard).
        Each entity gets a line connecting its lambda values across time periods.
        """
        first_idx = None
        for idx, row_data in trend_df.iterrows():
            if first_idx is None:
                first_idx = idx
            
            entity_name = str(row_data["entity"])
            lambda_values = [float(row_data["lambda_2days"]), float(row_data["lambda_yesterday"]), float(row_data["lambda_today"])]
            velocity = float(row_data["velocity"])
            acceleration = float(row_data["acceleration"])
            momentum = float(row_data["momentum_score"])
            
            fig.add_trace(
                go.Scatter(
                    x=time_numeric,
                    y=lambda_values,
                    mode="lines+markers",
                    name=entity_name,
                    line=dict(
                        color=color,
                        width=2 if is_newly_trending else 1.5,
                        dash='solid'
                    ),
                    marker=dict(
                        size=[6, 8, 12] if is_newly_trending else [5, 6, 10],
                        color=color,
                        line=dict(
                            width=3 if is_newly_trending else 2,
                            color=self.newly_trending_color if is_newly_trending else "white"
                        ),
                        symbol="star" if is_newly_trending else "circle",
                        opacity=0.9 if is_newly_trending else 0.7
                    ),
                    text=[entity_name, "", entity_name],
                    textposition="top center",
                    textfont=dict(
                        size=9 if is_newly_trending else 7,
                        color=self.newly_trending_color if is_newly_trending else "white",
                        family="Arial Black" if is_newly_trending else "Arial"
                    ),
                    hovertemplate=(
                        f"<b>{entity_name}</b><br>"
                        + "Time: %{x}h ago<br>"
                        + "λ: %{y:.4f}/h<br>"
                        + f"Velocity: {velocity:.4f}<br>"
                        + f"Acceleration: {acceleration:.4f}<br>"
                        + ("<b>NEWLY TRENDING</b><br>" if is_newly_trending else "")
                        + "<extra></extra>"
                    ),
                    legendgroup=trace_name,
                    showlegend=(idx == first_idx),
                ),
                row=row, col=col
            )

    def create_trending_comparison_chart(self, momentum_data: List[Dict], top_n: int = 30) -> go.Figure:
        """Bar chart comparing arrival rates"""
        df = pd.DataFrame(momentum_data[:top_n])

        fig = go.Figure()

        for trend in ["hot", "cooling", "stable"]:
            trend_df = df[df["trend"] == trend]
            if len(trend_df) > 0:
                fig.add_trace(
                    go.Bar(
                        name=trend.capitalize(),
                        x=trend_df["entity"],
                        y=trend_df["lambda_today"],
                        marker=dict(color=self.color_map[trend]),
                        hovertemplate="<b>%{x}</b><br>"
                        + "λ (today): %{y:.4f}/h<br>"
                        + "Velocity: " + trend_df["velocity"].astype(str) + "<br>"
                        + "Accel: " + trend_df["acceleration"].astype(str) + "<br>"
                        + "<extra></extra>",
                    )
                )

        fig.update_layout(
            title=f"Trending Entities by Arrival Rate (λ)",
            xaxis_title="Entity",
            yaxis_title="Arrival Rate λ (mentions/hour)",
            template="plotly_dark",
            height=700,
            barmode="group",
            xaxis=dict(tickangle=-45),
            showlegend=True,
        )

        return fig

    def create_simple_dashboard(self, momentum_data: List[Dict]) -> go.Figure:
        """Dashboard with arrival rate bars and trend distribution"""
        df = pd.DataFrame(momentum_data[:30])

        fig = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=(
                "🔥 HOT vs ❄️ COOLING Entities (Arrival Rate λ)",
                "Trend Distribution",
            ),
            specs=[[{"type": "bar"}, {"type": "pie"}]],
            column_widths=[0.7, 0.3],
        )

        for trend in ["hot", "cooling", "stable"]:
            trend_df = df[df["trend"] == trend]
            if len(trend_df) > 0:
                fig.add_trace(
                    go.Bar(
                        name=trend.capitalize(),
                        x=trend_df["entity"],
                        y=trend_df["lambda_today"],
                        marker=dict(color=self.color_map[trend]),
                        hovertemplate="<b>%{x}</b><br>"
                        + "λ: %{y:.4f}/h<br>"
                        + "<extra></extra>",
                    ),
                    row=1,
                    col=1,
                )

        trend_counts = df["trend"].value_counts()
        fig.add_trace(
            go.Pie(
                labels=trend_counts.index,
                values=trend_counts.values,
                marker=dict(colors=[self.color_map[t] for t in trend_counts.index]),
                hovertemplate="<b>%{label}</b><br>Count: %{value}<br>Percentage: %{percent}<br><extra></extra>",
            ),
            row=1,
            col=2,
        )

        fig.update_layout(
            height=600,
            template="plotly_dark",
            title_text=f"Entity Momentum Dashboard - Arrival Rate Analysis",
            showlegend=True,
        )

        fig.update_xaxes(tickangle=-45, row=1, col=1)
        fig.update_yaxes(title_text="Arrival Rate λ (mentions/h)", row=1, col=1)

        return fig
    
    def create_velocity_acceleration_plot(self, momentum_data: List[Dict], top_n: int = 50) -> go.Figure:
        """Scatter plot showing velocity vs acceleration"""
        df = pd.DataFrame(momentum_data[:top_n])
        
        fig = go.Figure()
        
        for trend in ["hot", "cooling", "stable"]:
            trend_df = df[df["trend"] == trend]
            if len(trend_df) == 0:
                continue
            
            fig.add_trace(
                go.Scatter(
                    x=trend_df["velocity"],
                    y=trend_df["acceleration"],
                    mode="markers+text",
                    name=trend.capitalize(),
                    marker=dict(
                        size=trend_df["lambda_today"] * 100 + 10,
                        color=self.color_map[trend],
                        line=dict(width=1, color="white"),
                        opacity=0.7
                    ),
                    text=trend_df["entity"],
                    textposition="top center",
                    textfont=dict(size=8, color="white"),
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        + "Velocity: %{x:.4f}<br>"
                        + "Acceleration: %{y:.4f}<br>"
                        + "λ: " + trend_df["lambda_today"].astype(str) + "/h<br>"
                        + "<extra></extra>"
                    ),
                )
            )
        
        # Add quadrant lines
        fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)
        fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)
        
        fig.update_layout(
            title="Velocity vs Acceleration (Phase Space)",
            xaxis_title="Velocity (Δλ)",
            yaxis_title="Acceleration (Δv)",
            template="plotly_dark",
            height=700,
            showlegend=True,
            hovermode="closest",
        )
        
        return fig

    def create_complete_dashboard(self, momentum_data: List[Dict], before_snapshot: Optional[Dict] = None, top_n: int = 50) -> go.Figure:
        """
        Create comprehensive dashboard with all visualizations in one HTML file.
        
        Layout:
        Row 1: Trend Direction Chart (full width) - horizontal bars showing up/down
        Row 2: Current Arrival Rate (70%) + Trend Distribution (30%)
        """
        df = pd.DataFrame(momentum_data[:top_n])
        df["change"] = df["lambda_today"] - df["lambda_2days"]
        df_sorted = df.sort_values("change", ascending=True)
        
        newly_trending = set()
        if before_snapshot and "entities" in before_snapshot:
            for entity in df["entity"]:
                old_trend = before_snapshot["entities"].get(entity)
                entity_rows = df[df["entity"] == entity]
                current_trend = entity_rows["trend"].iloc[0] if len(entity_rows) > 0 else None
                if old_trend and old_trend != "hot" and current_trend == "hot":
                    newly_trending.add(entity)
        
        title_suffix = ""
        if newly_trending:
            title_suffix = f"<span style='color:#FFD700'>🆕 {len(newly_trending)} Newly Trending</span>"
        else:
            title_suffix = "<span style='color:#FFFFFF'>Up/Down Movement</span>"
        
        fig = make_subplots(
            rows=2,
            cols=2,
            subplot_titles=(
                f"<b>📊 Trend Direction</b> | {title_suffix}",
                "",
                "<b>📈 Top 15 Entities Over Time</b>",
                "<b>📊 Trend Distribution</b>",
            ),
            specs=[
                [{"type": "bar", "colspan": 2}, None],
                [{"type": "scatter"}, {"type": "pie"}],
            ],
            row_heights=[0.40, 0.60],
            column_widths=[0.62, 0.38],
            vertical_spacing=0.30,
            horizontal_spacing=0.15
        )
        
        for trend in ["stable", "cooling", "hot"]:
            trend_df = df_sorted[df_sorted["trend"] == trend]
            if len(trend_df) == 0:
                continue
            
            if trend == "hot" and newly_trending:
                regular_hot_df = trend_df[~trend_df["entity"].isin(list(newly_trending))]
                newly_hot_df = trend_df[trend_df["entity"].isin(list(newly_trending))]
                
                if len(regular_hot_df) > 0:
                    fig.add_trace(
                        go.Bar(
                            y=regular_hot_df["entity"],
                            x=regular_hot_df["change"],
                            orientation="h",
                            name="Hot",
                            marker=dict(color=self.color_map[trend], line=dict(width=0)),
                            hovertemplate=(
                                "<b>%{y}</b><br>"
                                + "Change: %{x:.4f} mentions/h<br>"
                                + "λ (2d ago): " + regular_hot_df["lambda_2days"].astype(str) + "/h<br>"
                                + "λ (today): " + regular_hot_df["lambda_today"].astype(str) + "/h<br>"
                                + "<extra></extra>"
                            ),
                            showlegend=True,
                            legendgroup=trend,
                        ),
                        row=1, col=1
                    )
                
                if len(newly_hot_df) > 0:
                    fig.add_trace(
                        go.Bar(
                            y=newly_hot_df["entity"],
                            x=newly_hot_df["change"],
                            orientation="h",
                            name="🆕 Newly Hot",
                            marker=dict(
                                color=self.color_map[trend],
                                line=dict(width=3, color=self.newly_trending_color),
                                pattern=dict(shape="x", size=4, solidity=0.3)
                            ),
                            hovertemplate=(
                                "<b>%{y} 🆕</b><br>"
                                + "Change: %{x:.4f} mentions/h<br>"
                                + "λ (2d ago): " + newly_hot_df["lambda_2days"].astype(str) + "/h<br>"
                                + "λ (today): " + newly_hot_df["lambda_today"].astype(str) + "/h<br>"
                                + "<b>NEWLY TRENDING</b><br>"
                                + "<extra></extra>"
                            ),
                            showlegend=True,
                            legendgroup="newly_hot",
                        ),
                        row=1, col=1
                    )
            else:
                fig.add_trace(
                    go.Bar(
                        y=trend_df["entity"],
                        x=trend_df["change"],
                        orientation="h",
                        name=trend.capitalize(),
                        marker=dict(color=self.color_map[trend], line=dict(width=0)),
                        hovertemplate=(
                            "<b>%{y}</b><br>"
                            + "Change: %{x:.4f} mentions/h<br>"
                            + "λ (2d ago): " + trend_df["lambda_2days"].astype(str) + "/h<br>"
                            + "λ (today): " + trend_df["lambda_today"].astype(str) + "/h<br>"
                            + "<extra></extra>"
                        ),
                        showlegend=True,
                        legendgroup=trend,
                    ),
                    row=1, col=1
                )
        
        top_entities = df_sorted.tail(15)
        
        lambda_2d = []
        lambda_yd = []
        lambda_td = []
        entity_names = []
        
        for idx, row in top_entities.iterrows():
            entity_names.append(row["entity"])
            lambda_2d.append(row["lambda_2days"])
            lambda_yd.append(row["lambda_yesterday"])
            lambda_td.append(row["lambda_today"])
        
        fig.add_trace(
            go.Bar(
                name="2 days ago",
                x=entity_names,
                y=lambda_2d,
                marker=dict(color="#6C757D", line=dict(width=1, color="#495057")),
                hovertemplate="<b>%{x}</b><br>2d ago: %{y:.4f}/h<br><extra></extra>",
                textposition="outside",
                textfont=dict(size=14, color="#FFFFFF")
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Bar(
                name="Yesterday",
                x=entity_names,
                y=lambda_yd,
                marker=dict(color="#FFA500", line=dict(width=1, color="#FF8C00")),
                hovertemplate="<b>%{x}</b><br>Yesterday: %{y:.4f}/h<br><extra></extra>",
                textposition="outside",
                textfont=dict(size=14, color="#FFFFFF")
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Bar(
                name="Today",
                x=entity_names,
                y=lambda_td,
                marker=dict(color="#00D9FF", line=dict(width=1, color="#00B8D4")),
                hovertemplate="<b>%{x}</b><br>Today: %{y:.4f}/h<br><extra></extra>",
                textposition="outside",
                textfont=dict(size=14, color="#FFFFFF")
            ),
            row=2, col=1
        )
        
        trend_counts = df["trend"].value_counts()
        fig.add_trace(
            go.Pie(
                labels=trend_counts.index,
                values=trend_counts.values,
                marker=dict(colors=[self.color_map[t] for t in trend_counts.index], line=dict(color="#FFFFFF", width=2)),
                hovertemplate="<b>%{label}</b><br>Count: %{value}<br>%{percent}<br><extra></extra>",
                textfont=dict(size=16, color="#FFFFFF"),
                textposition="inside",
                insidetextorientation="radial",
                showlegend=False,
            ),
            row=2, col=2
        )
        
        fig.add_shape(
            type="line",
            x0=0, x1=0,
            y0=0, y1=len(df_sorted),
            line=dict(color="white", width=2),
            opacity=0.5,
            xref="x", yref="y"
        )
        
        fig.update_xaxes(
            title_text="<b>Change in λ (mentions/hour)</b>",
            title_font=dict(size=14, color="#FFFFFF"),
            title_standoff=10,
            domain=[0, 1.0],
            showgrid=True,
            gridcolor="rgba(255,255,255,0.08)",
            gridwidth=1,
            zeroline=True,
            zerolinewidth=2,
            zerolinecolor="rgba(255,255,255,0.7)",
            tickfont=dict(size=11, color="#CCCCCC"),
            row=1, col=1
        )
        fig.update_yaxes(
            title_text="<b>Entity</b>",
            title_font=dict(size=14, color="#FFFFFF"),
            title_standoff=10,
            domain=[0.55, 1.0],
            showgrid=True,
            gridcolor="rgba(255,255,255,0.05)",
            tickfont=dict(size=10, color="#CCCCCC"),
            row=1, col=1
        )
        
        fig.update_xaxes(
            title_text="<b>Entity</b>",
            title_font=dict(size=14, color="#FFFFFF"),
            title_standoff=25,
            domain=[0, 0.62],
            tickangle=-45,
            showgrid=True,
            gridcolor="rgba(255,255,255,0.05)",
            tickfont=dict(size=10, color="#CCCCCC"),
            row=2, col=1
        )
        fig.update_yaxes(
            title_text="<b>Arrival Rate λ (mentions/h)</b>",
            title_font=dict(size=14, color="#FFFFFF"),
            title_standoff=10,
            domain=[0, 0.45],
            showgrid=True,
            gridcolor="rgba(255,255,255,0.08)",
            gridwidth=1,
            tickfont=dict(size=11, color="#CCCCCC"),
            row=2, col=1
        )
        
        fig.update_layout(
            title={
                'text': (
                    "<b style='font-size:28px; color:#00D9FF'>📈 ENTITY MOMENTUM DASHBOARD</b><br>"
                    f"<span style='font-size:16px; color:#AAAAAA'>Real-time Analysis • {len(momentum_data)} Entities Tracked</span>"
                ),
                'x': 0.5,
                'xanchor': 'center',
                'yanchor': 'top',
                'font': dict(size=20, color="#FFFFFF", family="Arial, sans-serif")
            },
            template="plotly_dark",
            height=max(1800, len(df_sorted) * 25 + 300),
            showlegend=True,
            hovermode="closest",
            barmode="stack",
            margin=dict(l=100, r=100, t=200, b=180),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=-0.11,
                xanchor="center",
                x=0.5,
                font=dict(size=13, color="#FFFFFF", family="Arial, sans-serif"),
                bgcolor="rgba(40,40,50,0.9)",
                bordercolor="rgba(0,217,255,0.5)",
                borderwidth=2
            ),
            paper_bgcolor="#0a0a0f",
            plot_bgcolor="#161620",
            font=dict(family="Arial, sans-serif", color="#E0E0E0", size=12)
        )
        
        # Update only subplot title annotations (first 4), keep custom description annotations intact
        for i in range(min(4, len(fig['layout']['annotations']))):
            fig['layout']['annotations'][i]['font'] = dict(size=17, color="#00D9FF", family="Arial, sans-serif")
            fig['layout']['annotations'][i]['y'] = fig['layout']['annotations'][i]['y'] + 0.01
        
        return fig

    def save_html(self, fig: go.Figure, filename: str):
        fig.write_html(filename)
        print(f"✓ Saved visualization to {filename}")

    def save_json(self, fig: go.Figure, filename: str):
        fig.write_json(filename)
        print(f"✓ Saved JSON to {filename}")


if __name__ == "__main__":
    visualizer = PulseGraphVisualizer()
    print("Pulse Graph Visualizer initialized with arrival rate methodology")
