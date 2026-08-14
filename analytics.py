import pandas as pd
import numpy as np
import plotly.express as px


# ============================================================
# 1. LOAD DATA
# ============================================================

def load_data(file_path="sample_data.csv"):
    """
    Load the driver analytics dataset from a CSV file.
    """

    return pd.read_csv(file_path)


# ============================================================
# 2. CLEAN DATA
# ============================================================

def clean_data(df):
    """
    Clean and validate the dataset received from the AI
    and driving-performance data.
    """

    df = df.copy()

    # --------------------------------------------------------
    # Convert numerical columns
    # --------------------------------------------------------

    df["lap"] = pd.to_numeric(df["lap"], errors="coerce")

    df["lap_time"] = pd.to_numeric(
        df["lap_time"],
        errors="coerce"
    )

    df["stress_score"] = pd.to_numeric(
        df["stress_score"],
        errors="coerce"
    )

    df["confidence"] = pd.to_numeric(
        df["confidence"],
        errors="coerce"
    )

    # --------------------------------------------------------
    # Clean text fields
    # --------------------------------------------------------

    df["transcript"] = (
        df["transcript"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["emotion"] = (
        df["emotion"]
        .fillna("")
        .astype(str)
        .str.lower()
        .str.strip()
    )

    # --------------------------------------------------------
    # Allowed emotions from AI teammate
    # --------------------------------------------------------

    allowed_emotions = [
        "angry",
        "fear",
        "sad",
        "neutral",
        "calm",
        "happy",
        "surprised",
        "disgust"
    ]

    # Remove rows containing an invalid emotion
    df = df[
        df["emotion"].isin(allowed_emotions)
    ]

    # --------------------------------------------------------
    # Remove rows with missing important information
    # --------------------------------------------------------

    df = df.dropna(
        subset=[
            "lap",
            "lap_time",
            "stress_score",
            "confidence"
        ]
    )

    # --------------------------------------------------------
    # Keep stress and confidence between 0 and 1
    # --------------------------------------------------------

    df["stress_score"] = df["stress_score"].clip(
        0.0,
        1.0
    )

    df["confidence"] = df["confidence"].clip(
        0.0,
        1.0
    )

    # --------------------------------------------------------
    # Sort by timestamp
    # --------------------------------------------------------

    df = df.sort_values(
        "timestamp"
    ).reset_index(drop=True)

    return df


# ============================================================
# 3. CALCULATE BASIC METRICS
# ============================================================

def calculate_metrics(df):
    """
    Calculate important driver-performance metrics.
    """

    # Average stress
    average_stress = df["stress_score"].mean()

    # Peak stress
    peak_stress = df["stress_score"].max()

    # Average lap time
    average_lap_time = df["lap_time"].mean()

    # Average stress for every lap
    stress_by_lap = (
        df.groupby("lap")["stress_score"]
        .mean()
    )

    # Find the lap with highest average stress
    most_stressful_lap = stress_by_lap.idxmax()

    return {
        "average_stress": round(
            average_stress,
            3
        ),

        "peak_stress": round(
            peak_stress,
            3
        ),

        "average_lap_time": round(
            average_lap_time,
            2
        ),

        "most_stressful_lap": int(
            most_stressful_lap
        )
    }


# ============================================================
# 4. CALCULATE STRESS BY LAP
# ============================================================

def calculate_stress_by_lap(df):
    """
    Calculate average stress for each lap.
    """

    result = (
        df.groupby("lap")
        .agg(
            average_stress=(
                "stress_score",
                "mean"
            ),
            average_lap_time=(
                "lap_time",
                "mean"
            )
        )
        .reset_index()
    )

    return result


# ============================================================
# 5. CALCULATE LAP-TIME BY LAP
# ============================================================

def calculate_lap_times(df):
    """
    Calculate average lap time for each lap.
    """

    result = (
        df.groupby("lap")["lap_time"]
        .mean()
        .reset_index()
    )

    return result


# ============================================================
# 6. CALCULATE CORRELATION
# ============================================================

def calculate_correlation(df):
    """
    Calculate Pearson correlation between
    stress score and lap time.

    Important:
    Correlation does NOT mean causation.
    """

    correlation = (
        df["stress_score"]
        .corr(df["lap_time"])
    )

    return round(
        correlation,
        3
    )


# ============================================================
# 7. STRESS LEVEL OVER TIME
# ============================================================

def create_stress_timeline(df):
    """
    Create a Plotly chart showing stress over time.
    """

    fig = px.line(
        df,
        x="timestamp",
        y="stress_score",
        markers=True,
        title="Stress Level Over Time"
    )

    fig.update_yaxes(
        range=[0, 1],
        title="Stress Score"
    )

    fig.update_xaxes(
        title="Time"
    )

    return fig


# ============================================================
# 8. STRESS VS LAP TIME
# ============================================================

def create_stress_lap_chart(df):
    """
    Create a scatter plot comparing
    stress score with lap time.
    """

    fig = px.scatter(
        df,
        x="stress_score",
        y="lap_time",
        color="emotion",
        hover_data=[
            "lap",
            "timestamp",
            "transcript"
        ],
        title="Stress vs Lap Time",
        trendline="ols"
    )

    fig.update_xaxes(
        title="Stress Score"
    )

    fig.update_yaxes(
        title="Lap Time (seconds)"
    )

    return fig


# ============================================================
# 9. AVERAGE STRESS BY LAP
# ============================================================

def create_stress_by_lap_chart(df):
    """
    Create a bar chart showing
    average stress for each lap.
    """

    lap_data = (
        df.groupby("lap")["stress_score"]
        .mean()
        .reset_index()
    )

    fig = px.bar(
        lap_data,
        x="lap",
        y="stress_score",
        title="Average Stress by Lap"
    )

    fig.update_yaxes(
        range=[0, 1],
        title="Average Stress"
    )

    fig.update_xaxes(
        title="Lap"
    )

    return fig


# ============================================================
# 10. GENERATE INSIGHTS
# ============================================================

def generate_insights(df):
    """
    Generate simple data-driven insights.
    """

    insights = []

    # --------------------------------------------------------
    # Basic values
    # --------------------------------------------------------

    peak_stress = df[
        "stress_score"
    ].max()

    stress_by_lap = (
        df.groupby("lap")["stress_score"]
        .mean()
    )

    most_stressful_lap = (
        stress_by_lap.idxmax()
    )

    correlation = (
        df["stress_score"]
        .corr(df["lap_time"])
    )

    # --------------------------------------------------------
    # Insight 1
    # --------------------------------------------------------

    insights.append(
        f"Peak stress reached "
        f"{peak_stress * 100:.0f}% "
        f"during the analyzed session."
    )

    # --------------------------------------------------------
    # Insight 2
    # --------------------------------------------------------

    insights.append(
        f"Lap {int(most_stressful_lap)} "
        f"recorded the highest average "
        f"stress level."
    )

    # --------------------------------------------------------
    # Insight 3
    # --------------------------------------------------------

    if correlation > 0.5:

        insights.append(
            "Higher stress scores were "
            "positively associated with "
            "slower lap times in this sample."
        )

    elif correlation < -0.5:

        insights.append(
            "Higher stress scores were "
            "negatively associated with "
            "lap times in this sample."
        )

    else:

        insights.append(
            "The relationship between "
            "stress and lap time was "
            "relatively weak in this sample."
        )

    # --------------------------------------------------------
    # Insight 4
    # --------------------------------------------------------

    high_stress_percentage = (
        (
            df["stress_score"] >= 0.70
        ).mean()
        * 100
    )

    insights.append(
        f"{high_stress_percentage:.0f}% "
        "of recorded observations had "
        "a high stress score "
        "(70% or above)."
    )

    return insights


# ============================================================
# 11. MAIN TEST
# ============================================================

if __name__ == "__main__":

    print()
    print("=" * 55)
    print("       SILENT CO-DRIVER DATA ANALYTICS")
    print("=" * 55)
    print()

    # --------------------------------------------------------
    # Load
    # --------------------------------------------------------

    df = load_data()

    print(
        f"Raw records loaded: {len(df)}"
    )

    # --------------------------------------------------------
    # Clean
    # --------------------------------------------------------

    df = clean_data(df)

    print(
        f"Clean records remaining: {len(df)}"
    )

    # --------------------------------------------------------
    # Metrics
    # --------------------------------------------------------

    metrics = calculate_metrics(df)

    print()
    print("KEY METRICS")
    print("-" * 30)

    print(
        f"Average Stress: "
        f"{metrics['average_stress'] * 100:.1f}%"
    )

    print(
        f"Peak Stress: "
        f"{metrics['peak_stress'] * 100:.1f}%"
    )

    print(
        f"Average Lap Time: "
        f"{metrics['average_lap_time']} seconds"
    )

    print(
        f"Most Stressful Lap: "
        f"Lap {metrics['most_stressful_lap']}"
    )

    # --------------------------------------------------------
    # Correlation
    # --------------------------------------------------------

    correlation = calculate_correlation(df)

    print(
        f"Stress/Lap-Time Correlation: "
        f"{correlation}"
    )

    # --------------------------------------------------------
    # Insights
    # --------------------------------------------------------

    print()
    print("INSIGHTS")
    print("-" * 30)

    insights = generate_insights(df)

    for insight in insights:
        print("•", insight)

    # --------------------------------------------------------
    # Emotion distribution
    # --------------------------------------------------------

    print()
    print("EMOTION DISTRIBUTION")
    print("-" * 30)

    emotion_counts = (
        df["emotion"]
        .value_counts()
    )

    print(emotion_counts)

    # --------------------------------------------------------
    # Finished
    # --------------------------------------------------------

    print()
    print("=" * 55)
    print("       ANALYTICS COMPLETED SUCCESSFULLY")
    print("=" * 55)