from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


PROJECT_ROOT = Path(__file__).resolve().parent
RESULTS_DIR = PROJECT_ROOT / "results"


@dataclass(frozen=True)
class Paths:
    metrics_summary: Path
    interpretation_md: Path

    @staticmethod
    def detect() -> "Paths":
        return Paths(
            metrics_summary=RESULTS_DIR / "metrics_summary.csv",
            interpretation_md=RESULTS_DIR / "ResultInterpret.md",
        )


def _scenario_csv_path(scenario_key: str) -> Path:
    return RESULTS_DIR / f"scenario_{scenario_key}_results.csv"


@st.cache_data(show_spinner=False)
def load_interpretation_markdown(path: str) -> str:
    p = Path(path)
    if not p.exists():
        return (
            f"**Missing file**: `{p}`\n\n"
            "Run your simulations first, or ensure the file exists."
        )
    return p.read_text(encoding="utf-8", errors="replace")


@st.cache_data(show_spinner=False)
def load_metrics_summary(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p)
    # Normalize scenario keys as strings (A–E)
    if "scenario_key" in df.columns:
        df["scenario_key"] = df["scenario_key"].astype(str)
    return df


@st.cache_data(show_spinner=False)
def load_scenario_timeseries(path: str) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    return df


def _pick_columns(df: pd.DataFrame, candidates: Iterable[str]) -> list[str]:
    return [c for c in candidates if c in df.columns]


def _format_ksh(x: float) -> str:
    try:
        return f"KSh {x:,.0f}"
    except Exception:
        return str(x)


def _rank_bucket(values: pd.Series, *, good_direction: str) -> pd.Series:
    """
    Bucket by relative rank (no hard-coded thresholds):
      - top third    => "Best"
      - middle third => "Middle"
      - bottom third => "NeedsAttention"
    """
    s = pd.to_numeric(values, errors="coerce")
    pct = s.rank(pct=True)
    if good_direction == "lower":
        pct = 1.0 - pct

    def to_bucket(p: float) -> str:
        if p >= 2 / 3:
            return "Best"
        if p <= 1 / 3:
            return "NeedsAttention"
        return "Middle"

    return pct.fillna(0.5).map(to_bucket)


KPI_COLOR_MAP = {"Best": "#2E7D32", "Middle": "#1565C0", "NeedsAttention": "#C62828"}

KPI_LABELS = {
    "annual_savings_ksh": "Annual savings (KSh/year)",
    "CER_tco2_per_month": "CO₂ avoided (tCO₂/month)",
    "GIR": "Grid/cost impact reduction (%)",
    "ECSR": "Charging service reliability (%)",
    "MCS_ksh": "Electricity cost (KSh/year)",
    "E_grid_import_kwh": "Smart grid import (kWh/year)",
    "baseline_grid_kwh": "Baseline grid energy (kWh/year)",
}

SIGNAL_LABELS = {
    "P_base_kw": "Base load (kW)",
    "P_ev_total_kw": "EV charging (kW)",
    "grid_import_kw": "Grid import (kW)",
    "grid_export_kw": "Grid export (kW)",
    "P_pv_kw": "PV generation (kW)",
    "P_pv_forecast": "PV forecast (kW)",
    "P_bat_charge_kw": "Battery charge (kW)",
    "P_bat_disch_kw": "Battery discharge (kW)",
    "bat_soc": "Battery SOC",
    "solar_used_kw": "Solar used (kW)",
    "solar_curtail_kw": "Solar curtailed (kW)",
    "n_ev_plugged": "EVs plugged in (count)",
    "grid_up": "Grid available (0/1)",
    "island_mode": "Island mode (0/1)",
}


def add_delta_metrics(metrics: pd.DataFrame) -> pd.DataFrame:
    df = metrics.copy()
    if "baseline_grid_kwh" in df.columns and "E_grid_import_kwh" in df.columns:
        base = pd.to_numeric(df["baseline_grid_kwh"], errors="coerce")
        smart = pd.to_numeric(df["E_grid_import_kwh"], errors="coerce")
        df["grid_kwh_reduction"] = base - smart
        df["grid_kwh_reduction_pct"] = (base - smart) / base * 100.0
    return df


def scenario_lookup_table(metrics: pd.DataFrame) -> pd.DataFrame:
    cols = _pick_columns(metrics, ["scenario_key", "scenario_label"])
    if not cols:
        return pd.DataFrame()
    out = metrics[cols].copy()
    out["scenario_key"] = out["scenario_key"].astype(str)
    out["scenario_label"] = out["scenario_label"].astype(str)
    return out.sort_values("scenario_key")


def kpi_bar_chart(
    df: pd.DataFrame,
    value_col: str,
    *,
    title: str,
    good_direction: str,
):
    base_cols = _pick_columns(df, ["scenario_key", "scenario_label", value_col])
    if not set(["scenario_key", "scenario_label", value_col]).issubset(base_cols):
        return None

    base = df[base_cols].copy()
    base["scenario_key"] = base["scenario_key"].astype(str)
    base["scenario_label"] = base["scenario_label"].astype(str)
    base[value_col] = pd.to_numeric(base[value_col], errors="coerce")
    base = base.dropna(subset=[value_col])
    if base.empty:
        return None

    base = base.sort_values("scenario_key")
    base["rank_bucket"] = _rank_bucket(base[value_col], good_direction=good_direction)

    y_label = KPI_LABELS.get(value_col, value_col)
    value_format = ":,.3f" if value_col in {"CER_tco2_per_month"} else ":,.0f"

    fig = px.bar(
        base,
        x="scenario_key",
        y=value_col,
        color="rank_bucket",
        color_discrete_map=KPI_COLOR_MAP,
        hover_data={
            "scenario_label": True,
            value_col: value_format,
            "rank_bucket": True,
            "scenario_key": False,
        },
        labels={"scenario_key": "Scenario", value_col: y_label, "rank_bucket": "Relative rank"},
        title=title,
    )
    fig.update_layout(
        height=380,
        margin=dict(l=10, r=10, t=60, b=10),
        legend_title_text="Color key",
        xaxis_tickangle=0,
    )
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.08)")
    fig.update_traces(marker_line_width=0)
    return fig


def baseline_vs_smart_grid_chart(df: pd.DataFrame) -> Optional[go.Figure]:
    cols = _pick_columns(df, ["scenario_key", "scenario_label", "baseline_grid_kwh", "E_grid_import_kwh"])
    if not set(["scenario_key", "baseline_grid_kwh", "E_grid_import_kwh"]).issubset(cols):
        return None

    base = df[cols].copy()
    base = base.dropna(subset=["baseline_grid_kwh", "E_grid_import_kwh"])
    if base.empty:
        return None

    base["scenario_key"] = base["scenario_key"].astype(str)
    base["scenario_label"] = base["scenario_label"].astype(str)
    base["baseline_grid_kwh"] = pd.to_numeric(base["baseline_grid_kwh"], errors="coerce")
    base["E_grid_import_kwh"] = pd.to_numeric(base["E_grid_import_kwh"], errors="coerce")
    base = base.dropna(subset=["baseline_grid_kwh", "E_grid_import_kwh"]).sort_values("scenario_key")

    fig = go.Figure()
    fig.add_bar(
        x=base["scenario_key"],
        y=base["baseline_grid_kwh"],
        name="Baseline grid (kWh/year)",
        marker_color="#90A4AE",
        customdata=base["scenario_label"],
        hovertemplate="Scenario %{x}<br>%{customdata}<br>Baseline: %{y:,.0f} kWh<extra></extra>",
    )
    fig.add_bar(
        x=base["scenario_key"],
        y=base["E_grid_import_kwh"],
        name="Smart grid import (kWh/year)",
        marker_color="#1E88E5",
        customdata=base["scenario_label"],
        hovertemplate="Scenario %{x}<br>%{customdata}<br>Smart: %{y:,.0f} kWh<extra></extra>",
    )
    fig.update_layout(
        barmode="group",
        title="Grid energy use: baseline vs smart",
        xaxis_title="Scenario",
        yaxis_title="kWh/year",
        height=420,
        margin=dict(l=10, r=10, t=60, b=10),
        legend_title_text=None,
    )
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.08)")
    return fig


def timeseries_line_chart(df: pd.DataFrame, cols: list[str]) -> Optional[go.Figure]:
    if df.empty or "timestamp" not in df.columns:
        return None
    cols = [c for c in cols if c in df.columns]
    if not cols:
        return None

    ts = df[["timestamp", *cols]].dropna(subset=["timestamp"]).copy().sort_values("timestamp")
    for c in cols:
        ts[c] = pd.to_numeric(ts[c], errors="coerce")

    fig = go.Figure()
    for c in cols:
        display_name = SIGNAL_LABELS.get(c, c)
        fig.add_trace(
            go.Scattergl(
                x=ts["timestamp"],
                y=ts[c],
                mode="lines",
                name=display_name,
                hovertemplate="%{x}<br>" + display_name + ": %{y:,.3f}<extra></extra>",
            )
        )
    fig.update_layout(
        title="Operational signals over time",
        xaxis_title=None,
        yaxis_title="kW / SOC / count",
        height=520,
        margin=dict(l=10, r=10, t=60, b=10),
        legend_title_text=None,
    )
    fig.update_xaxes(rangeslider_visible=True, showgrid=False)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.08)")
    return fig


def main() -> None:
    st.set_page_config(page_title="Smart EV Charging – Results Dashboard", layout="wide")

    paths = Paths.detect()

    st.title("Smart EV Charging – Results Dashboard")
    st.caption("A simple, readable dashboard for the outputs in `results/` (no pie charts).")

    metrics = load_metrics_summary(str(paths.metrics_summary))
    md = load_interpretation_markdown(str(paths.interpretation_md))

    if metrics.empty:
        st.error(
            "No metrics found. Expected `results/metrics_summary.csv`.\n\n"
            "Run `python run_all_scenarios.py` to generate results."
        )
        st.stop()

    metrics = add_delta_metrics(metrics)

    # Sidebar controls
    st.sidebar.header("Controls")
    scenario_keys = metrics["scenario_key"].tolist() if "scenario_key" in metrics.columns else []
    scenario_key = st.sidebar.selectbox("Scenario (time series)", scenario_keys, index=0)

    resample_rule = st.sidebar.selectbox(
        "Time resolution (time series)",
        ["15 min (raw)", "1 hour (mean)", "1 day (mean)"],
        index=1,
    )
    resample_map = {"15 min (raw)": None, "1 hour (mean)": "1H", "1 day (mean)": "1D"}

    st.sidebar.divider()
    st.sidebar.write("Signals to plot")
    st.sidebar.caption("Tip: mix of units (kW, SOC, counts). Keep 2–4 signals for readability.")
    default_signals = [
        "P_base_kw",
        "P_ev_total_kw",
        "grid_import_kw",
        "P_pv_kw",
        "P_bat_charge_kw",
        "P_bat_disch_kw",
        "bat_soc",
        "n_ev_plugged",
        "grid_up",
        "island_mode",
    ]
    selected_signals = st.sidebar.multiselect(
        "Select signals",
        options=default_signals,
        default=["P_base_kw", "P_ev_total_kw", "grid_import_kw"],
        format_func=lambda c: SIGNAL_LABELS.get(c, c),
    )

    # Main layout
    tab_decide, tab_explain, tab_compare, tab_timeseries = st.tabs(
        ["Decision summary", "Explain (two audiences)", "Compare scenarios", "Scenario time series"]
    )

    with tab_decide:
        st.subheader("Decision summary (what to do with these results)")

        lookup = scenario_lookup_table(metrics)
        if not lookup.empty:
            with st.expander("Scenario list (A–E)"):
                st.dataframe(lookup, use_container_width=True, hide_index=True)

        # Identify “leaders” on headline outcomes
        def _best_row(col: str, higher_is_better: bool = True) -> Optional[pd.Series]:
            if col not in metrics.columns:
                return None
            s = pd.to_numeric(metrics[col], errors="coerce")
            if s.dropna().empty:
                return None
            idx = s.idxmax() if higher_is_better else s.idxmin()
            return metrics.loc[idx]

        best_savings = _best_row("annual_savings_ksh", higher_is_better=True)
        best_co2 = _best_row("CER_tco2_per_month", higher_is_better=True)
        best_reliability = _best_row("ECSR", higher_is_better=True)
        best_grid_reduction = _best_row("grid_kwh_reduction_pct", higher_is_better=True)

        colA, colB, colC, colD = st.columns(4)
        if best_savings is not None:
            colA.metric(
                "Top annual savings",
                _format_ksh(float(best_savings["annual_savings_ksh"])),
                help=f"{best_savings['scenario_key']}: {best_savings.get('scenario_label','')}",
            )
        if best_co2 is not None:
            colB.metric(
                "Top CO₂ avoided / month",
                f"{float(best_co2['CER_tco2_per_month']):.3f} tCO₂",
                help=f"{best_co2['scenario_key']}: {best_co2.get('scenario_label','')}",
            )
        if best_reliability is not None:
            colC.metric(
                "Best charging reliability",
                f"{float(best_reliability['ECSR']):.1f}%",
                help=f"{best_reliability['scenario_key']}: {best_reliability.get('scenario_label','')}",
            )
        if best_grid_reduction is not None:
            colD.metric(
                "Largest grid energy reduction",
                f"{float(best_grid_reduction['grid_kwh_reduction_pct']):.1f}%",
                help=f"{best_grid_reduction['scenario_key']}: {best_grid_reduction.get('scenario_label','')}",
            )

        st.markdown(
            """
**How to use this dashboard (stakeholder lens):**
- **School administrators**: prioritize **annual savings** and **reliability** (avoid disruptions).
- **Funders / policymakers**: prioritize **CO₂ avoided** and **scalability** (bigger sites typically yield bigger system impact).
- **Operations teams**: validate **grid import reduction** and time‑series behavior (does charging shift to better periods?).
"""
        )

        if "grid_kwh_reduction" in metrics.columns:
            st.subheader("Grid energy avoided (baseline → smart)")
            tmp = metrics[["scenario_key", "scenario_label", "grid_kwh_reduction", "grid_kwh_reduction_pct"]].copy()
            tmp["grid_kwh_reduction"] = pd.to_numeric(tmp["grid_kwh_reduction"], errors="coerce")
            tmp["grid_kwh_reduction_pct"] = pd.to_numeric(tmp["grid_kwh_reduction_pct"], errors="coerce")
            tmp = tmp.dropna(subset=["grid_kwh_reduction"]).sort_values("scenario_key")

            fig = px.bar(
                tmp,
                x="scenario_key",
                y="grid_kwh_reduction",
                color="grid_kwh_reduction_pct",
                color_continuous_scale=["#C62828", "#1565C0", "#2E7D32"],
                hover_data={
                    "scenario_label": True,
                    "grid_kwh_reduction": ":,.0f",
                    "grid_kwh_reduction_pct": ":.2f",
                    "scenario_key": False,
                },
                labels={
                    "scenario_key": "Scenario",
                    "grid_kwh_reduction": "Grid energy avoided (kWh/year)",
                    "grid_kwh_reduction_pct": "Avoided (%)",
                },
                title="Grid energy avoided (kWh/year) and % reduction",
            )
            fig.update_layout(height=420, margin=dict(l=10, r=10, t=60, b=10))
            fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.08)")
            st.plotly_chart(fig, use_container_width=True)

    with tab_explain:
        col1, col2 = st.columns(2, gap="large")

        # Simple split of markdown by headings
        non_tech_start = md.find("## 1.")
        tech_start = md.find("## 2.")
        non_tech = md[non_tech_start:tech_start].strip() if (non_tech_start != -1 and tech_start != -1) else md
        tech = md[tech_start:].strip() if tech_start != -1 else md

        with col1:
            st.subheader("For non-technical readers")
            st.markdown(non_tech)

        with col2:
            st.subheader("For readers with some context")
            st.markdown(tech)

    with tab_compare:
        st.subheader("Scenario comparison (from `metrics_summary.csv`)")

        kpi_cols = _pick_columns(
            metrics,
            [
                "annual_savings_ksh",
                "CER_tco2_per_month",
                "GIR",
                "ECSR",
                "MCS_ksh",
                "E_grid_import_kwh",
                "baseline_grid_kwh",
            ],
        )

        left, right = st.columns([1, 1], gap="large")

        with left:
            if "annual_savings_ksh" in kpi_cols:
                fig = kpi_bar_chart(
                    metrics,
                    "annual_savings_ksh",
                    title="Annual savings (KSh) – higher is better",
                    good_direction="higher",
                )
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.info("Annual savings chart unavailable (missing data).")
            if "CER_tco2_per_month" in kpi_cols:
                fig = kpi_bar_chart(
                    metrics,
                    "CER_tco2_per_month",
                    title="CO₂ reduction (tCO₂ / month) – higher is better",
                    good_direction="higher",
                )
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)

        with right:
            if "GIR" in kpi_cols:
                fig = kpi_bar_chart(
                    metrics,
                    "GIR",
                    title="GIR (%) – higher indicates stronger grid/cost impact reduction",
                    good_direction="higher",
                )
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)
            if "ECSR" in kpi_cols:
                fig = kpi_bar_chart(
                    metrics,
                    "ECSR",
                    title="ECSR (%) – higher indicates better service reliability",
                    good_direction="higher",
                )
                if fig is not None:
                    st.plotly_chart(fig, use_container_width=True)

        grid_fig = baseline_vs_smart_grid_chart(metrics)
        if grid_fig is not None:
            st.plotly_chart(grid_fig, use_container_width=True)

        st.subheader("Metrics table")
        st.dataframe(metrics, use_container_width=True, hide_index=True)

    with tab_timeseries:
        st.subheader(f"Time series: Scenario {scenario_key}")

        scenario_path = _scenario_csv_path(scenario_key)
        df = load_scenario_timeseries(str(scenario_path))

        if df.empty:
            st.error(f"Missing or empty file: `{scenario_path}`")
            st.stop()

        if "timestamp" in df.columns:
            # Convert from UTC to local for display (Kenya is UTC+3); keep timezone-aware.
            try:
                df["timestamp"] = df["timestamp"].dt.tz_convert("Africa/Nairobi")
            except Exception:
                # If timestamp isn't tz-aware, leave it as-is.
                pass

        rule = resample_map[resample_rule]
        plot_df = df
        if rule and "timestamp" in df.columns:
            numeric_cols = df.select_dtypes(include="number").columns.tolist()
            plot_df = (
                df.set_index("timestamp")[numeric_cols]
                .resample(rule)
                .mean(numeric_only=True)
                .reset_index()
            )

        available = _pick_columns(plot_df, selected_signals)
        if not available:
            st.warning("None of the selected signals exist in this scenario file.")
        else:
            fig = timeseries_line_chart(plot_df, available)
            if fig is not None:
                st.plotly_chart(fig, use_container_width=True)

        with st.expander("Preview raw data (first 200 rows)"):
            st.dataframe(df.head(200), use_container_width=True)

        # Small, simple “at a glance” cards
        st.subheader("Quick stats (this scenario)")
        c1, c2, c3 = st.columns(3)
        row = metrics[metrics["scenario_key"] == str(scenario_key)]
        if not row.empty:
            r = row.iloc[0].to_dict()
            c1.metric("Annual savings", _format_ksh(float(r.get("annual_savings_ksh", float("nan")))))
            c2.metric("CO₂ reduction / month", f"{float(r.get('CER_tco2_per_month', float('nan'))):.3f} tCO₂")
            c3.metric("GIR", f"{float(r.get('GIR', float('nan'))):.1f}%")


if __name__ == "__main__":
    main()

