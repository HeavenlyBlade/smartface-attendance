"""
services/chart_generator.py — Plotly Interactive Chart Generator

Purpose: Generate interactive charts using Plotly for the dashboard

Features:
- Interactive 7-day attendance trend chart (bar chart)
- Schedule distribution chart (pie chart)
- Dark theme matching SmartFace UI (#111111, #1a1a1a, #ffffff)
- Responsive and mobile-friendly
- Hover tooltips with detailed information
"""

import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta


def generate_attendance_trend_chart(chart_labels, chart_present, chart_late):
    """
    Generate interactive 7-day attendance trend chart.
    
    Args:
        chart_labels: List of date strings (MM-DD format)
        chart_present: List of present counts (integers)
        chart_late: List of late counts (integers)
    
    Returns:
        HTML string with embedded Plotly chart (includes CDN script)
    
    Example:
        chart_html = generate_attendance_trend_chart(
            ['12-15', '12-16', '12-17'],
            [45, 42, 48],
            [5, 8, 2]
        )
    """
    fig = go.Figure()
    
    # Add Present trace (green bars)
    fig.add_trace(go.Bar(
        name='Present',
        x=chart_labels,
        y=chart_present,
        marker_color='#22c55e',
        hovertemplate='<b>Present</b><br>%{y} students<extra></extra>'
    ))
    
    # Add Late trace (yellow bars)
    fig.add_trace(go.Bar(
        name='Late',
        x=chart_labels,
        y=chart_late,
        marker_color='#eab308',
        hovertemplate='<b>Late</b><br>%{y} students<extra></extra>'
    ))
    
    # Update layout with dark theme
    fig.update_layout(
        title={
            'text': '7-Day Attendance Trend',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 18, 'color': '#ffffff'}
        },
        xaxis_title='Date',
        yaxis_title='Number of Students',
        barmode='group',
        hovermode='x unified',
        template='plotly_dark',
        height=400,
        margin=dict(l=50, r=50, t=50, b=50),
        font=dict(family='Inter, sans-serif', size=12),
        paper_bgcolor='#111111',
        plot_bgcolor='#1a1a1a',
        font_color='#ffffff',
        xaxis=dict(
            gridcolor='#333333',
            showgrid=True,
            zeroline=False
        ),
        yaxis=dict(
            gridcolor='#333333',
            showgrid=True,
            zeroline=False
        ),
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        )
    )
    
    # Return HTML with CDN (no local plotly.js needed)
    return fig.to_html(
        include_plotlyjs='cdn',
        div_id='attendance-chart',
        config={
            'displayModeBar': False,
            'responsive': True
        }
    )


def generate_schedule_distribution_chart(schedule_data):
    """
    Generate pie chart of attendance distribution by schedule.
    
    Args:
        schedule_data: List of dicts with 'schedule_name' and 'count' keys
    
    Returns:
        HTML string with embedded Plotly chart
    
    Example:
        chart_html = generate_schedule_distribution_chart([
            {'schedule_name': 'BSIT-3A', 'count': 45},
            {'schedule_name': 'BSCS-2B', 'count': 38},
        ])
    """
    if not schedule_data:
        # Return empty placeholder if no data
        return '<div style="color: #666; text-align: center; padding: 20px;">No schedule data available</div>'
    
    # Extract data from list of dicts
    labels = [item['schedule_name'] for item in schedule_data]
    values = [item['count'] for item in schedule_data]
    
    fig = go.Figure(data=[go.Pie(labels=labels, values=values)])
    
    # Update layout with dark theme
    fig.update_layout(
        height=400,
        paper_bgcolor='#111111',
        plot_bgcolor='#1a1a1a',
        font_color='#ffffff',
        font=dict(family='Inter, sans-serif', size=12),
        title={
            'text': 'Attendance Distribution by Schedule',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 18, 'color': '#ffffff'}
        },
        margin=dict(l=50, r=50, t=50, b=50),
    )
    
    # Update traces for better hover info
    fig.update_traces(
        hovertemplate='<b>%{label}</b><br>%{value} students<br>%{percent}<extra></extra>',
        textposition='inside',
        textinfo='percent+label'
    )
    
    return fig.to_html(
        include_plotlyjs='cdn',
        div_id='schedule-chart',
        config={
            'displayModeBar': False,
            'responsive': True
        }
    )


def generate_weekly_summary_chart(daily_summary):
    """
    Generate line chart for weekly attendance summary.
    
    Args:
        daily_summary: List of dicts with 'date', 'present', 'late', 'absent' keys
    
    Returns:
        HTML string with embedded Plotly chart
    
    Example:
        chart_html = generate_weekly_summary_chart([
            {'date': '2024-12-15', 'present': 45, 'late': 5, 'absent': 10},
            {'date': '2024-12-16', 'present': 42, 'late': 8, 'absent': 10},
        ])
    """
    if not daily_summary:
        return '<div style="color: #666; text-align: center; padding: 20px;">No data available</div>'
    
    dates = [d['date'] for d in daily_summary]
    present = [d['present'] for d in daily_summary]
    late = [d['late'] for d in daily_summary]
    absent = [d['absent'] for d in daily_summary]
    
    fig = go.Figure()
    
    # Add traces
    fig.add_trace(go.Scatter(
        x=dates, y=present, name='Present',
        mode='lines+markers',
        line=dict(color='#22c55e', width=2),
        marker=dict(size=8)
    ))
    
    fig.add_trace(go.Scatter(
        x=dates, y=late, name='Late',
        mode='lines+markers',
        line=dict(color='#eab308', width=2),
        marker=dict(size=8)
    ))
    
    fig.add_trace(go.Scatter(
        x=dates, y=absent, name='Absent',
        mode='lines+markers',
        line=dict(color='#ef4444', width=2),
        marker=dict(size=8)
    ))
    
    # Update layout
    fig.update_layout(
        title={
            'text': 'Weekly Attendance Trend',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 18, 'color': '#ffffff'}
        },
        xaxis_title='Date',
        yaxis_title='Number of Students',
        template='plotly_dark',
        height=400,
        margin=dict(l=50, r=50, t=50, b=50),
        font=dict(family='Inter, sans-serif', size=12),
        paper_bgcolor='#111111',
        plot_bgcolor='#1a1a1a',
        font_color='#ffffff',
        hovermode='x unified',
        xaxis=dict(gridcolor='#333333', showgrid=True),
        yaxis=dict(gridcolor='#333333', showgrid=True),
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        )
    )
    
    return fig.to_html(
        include_plotlyjs='cdn',
        div_id='weekly-summary-chart',
        config={
            'displayModeBar': False,
            'responsive': True
        }
    )
