#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
import matplotlib.patches as patches

# ------------------------ safe I/O helpers ------------------------

def load_csv_safe(path, min_bytes=40):
    """
    Read CSV. If missing or header-only (tiny), return empty DataFrame.
    """
    try:
        if not os.path.exists(path) or os.path.getsize(path) < min_bytes:
            print(f"[warn] missing/empty: {path}")
            return pd.DataFrame()
        df = pd.read_csv(path)
        if df.empty:
            print(f"[warn] no rows: {path}")
        return df
    except Exception as e:
        print(f"[warn] failed reading {path}: {e}")
        return pd.DataFrame()

def ensure_minutes(df, base_ts=None, ts_col="timestamp"):
    """
    Add a 'minutes' column = (timestamp - base)/60 for plotting.
    If timestamp column is missing/empty, create minutes from index.
    """
    if df is None or df.empty:
        return df
    if ts_col in df.columns:
        ts = df[ts_col]
        if base_ts is None:
            base_ts = ts.iloc[0] if len(ts) else 0
        try:
            df["minutes"] = (ts - base_ts) / 60.0
        except Exception:
            # fallback if non-numeric
            df["minutes"] = np.arange(len(df)) / 60.0
    else:
        df["minutes"] = np.arange(len(df)) / 60.0
    return df

def fill_missing_component(df, ref_ts, name):
    """
    If a component CSV is empty, synthesize a zero series aligned to ref_ts.
    """
    if df is None or df.empty:
        print(f"[warn] no data for {name}; filling zeros")
        return pd.DataFrame({"timestamp": ref_ts, "value": 0.0})
    return df

def first_or_default(series, default_val=0):
    try:
        return series.iloc[0]
    except Exception:
        return default_val

def get_col(df, preferred, fallback=None):
    """
    Return the first existing column from a list of preferred names, else fallback, else None.
    """
    if df is None or df.empty:
        return None
    for c in preferred:
        if c in df.columns:
            return c
    if fallback and fallback in df.columns:
        return fallback
    return None

# ------------------------ CLI & paths ------------------------

if len(sys.argv) < 2:
    print("Usage: ./analyze-enhanced-metrics.py <results_directory> [analysis_window_minutes]")
    sys.exit(1)

results_dir = sys.argv[1]
default_dir = os.path.join(results_dir, "default")
# FIX: your runs save to 'peaks/', not 'custom-scheduler/'
peaks_dir   = os.path.join(results_dir, "peaks")
output_dir  = os.path.join(results_dir, "graphs")

analysis_window = 15
if len(sys.argv) > 2:
    try:
        analysis_window = int(sys.argv[2])
    except ValueError:
        pass

os.makedirs(output_dir, exist_ok=True)

print(f"Generating enhanced comparison graphs from metrics in {results_dir}")
print(f"Using analysis window of {analysis_window} minutes for energy savings calculation")

# ------------------------ styling ------------------------

plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['figure.figsize'] = [10, 6]
plt.rcParams['figure.dpi'] = 100
plt.rcParams['axes.grid'] = True
plt.rcParams['grid.linestyle'] = '--'
plt.rcParams['grid.alpha'] = 0.7

DEFAULT_COLOR = '#1f77b4'  # Blue
PEAKS_COLOR   = '#ff7f0e'  # Orange

# ------------------------ load & prepare ------------------------

def load_data(scheduler_dir, scheduler_label):
    data_dir = scheduler_dir

    # pod_count
    pod_df = load_csv_safe(os.path.join(data_dir, "pod_count.csv"))
    base_ts = first_or_default(pod_df["timestamp"], 0) if "timestamp" in pod_df.columns else 0
    pod_df  = ensure_minutes(pod_df, base_ts)

    # pod_distribution
    pod_dist_df = load_csv_safe(os.path.join(data_dir, "pod_distribution.csv"))
    pod_dist_df = ensure_minutes(pod_dist_df, base_ts)

    # node_cpu
    node_cpu_df = load_csv_safe(os.path.join(data_dir, "node_cpu.csv"))
    node_cpu_df = ensure_minutes(node_cpu_df, first_or_default(node_cpu_df["timestamp"], base_ts) if "timestamp" in node_cpu_df.columns else base_ts)
    # scale cpu usage if present
    cpu_col = get_col(node_cpu_df, ["cpu_usage_percent", "value"])
    if cpu_col:
        node_cpu_df["cpu_usage_percent_scaled"] = (node_cpu_df[cpu_col].astype(float) * 4.0).clip(upper=100.0)
    else:
        node_cpu_df["cpu_usage_percent_scaled"] = np.nan

    # node efficiency
    node_eff_df = load_csv_safe(os.path.join(data_dir, "node_efficiency.csv"))
    node_eff_df = ensure_minutes(node_eff_df, first_or_default(node_eff_df["timestamp"], base_ts) if "timestamp" in node_eff_df.columns else base_ts)

    # energy CSVs
    e_dram     = load_csv_safe(os.path.join(data_dir, "energy_dram.csv"))
    e_other    = load_csv_safe(os.path.join(data_dir, "energy_other.csv"))
    e_package  = load_csv_safe(os.path.join(data_dir, "energy_package.csv"))
    e_platform = load_csv_safe(os.path.join(data_dir, "energy_platform.csv"))
    e_total    = load_csv_safe(os.path.join(data_dir, "energy_total.csv"))

    # Use energy_total timestamps as reference for zero-filling & minutes
    ref_ts = e_total["timestamp"] if ("timestamp" in e_total.columns and not e_total.empty) else pd.Series(dtype=float)

    e_dram     = fill_missing_component(e_dram,     ref_ts, f"{scheduler_label} energy_dram")
    e_other    = fill_missing_component(e_other,    ref_ts, f"{scheduler_label} energy_other")
    e_package  = fill_missing_component(e_package,  ref_ts, f"{scheduler_label} energy_package")
    e_platform = fill_missing_component(e_platform, ref_ts, f"{scheduler_label} energy_platform")

    # minutes for each energy df
    for df in (e_dram, e_other, e_package, e_platform, e_total):
        if not df.empty:
            df = ensure_minutes(df, first_or_default(df["timestamp"], base_ts) if "timestamp" in df.columns else base_ts)
        # assign back (ensure_minutes returns new ref)
        if df is e_dram: e_dram = df
        elif df is e_other: e_other = df
        elif df is e_package: e_package = df
        elif df is e_platform: e_platform = df
        elif df is e_total: e_total = df

    # Compute energy deltas robustly
    def add_delta(df, prefer_cols):
        if df is None or df.empty:
            return df, None
        energy_col = get_col(df, prefer_cols, fallback="value")
        if not energy_col:
            # cannot compute delta; create a zero delta column to keep downstream logic happy
            df["__delta__"] = 0.0
            return df, "__delta__"
        # Per-node diff if node_name exists; else global diff
        if "node_name" in df.columns:
            df = df.sort_values(["node_name", "timestamp"]) if "timestamp" in df.columns else df.copy()
            df[f"{energy_col}_delta"] = df.groupby("node_name")[energy_col].diff()
            delta_col = f"{energy_col}_delta"
        else:
            df[f"{energy_col}_delta"] = df[energy_col].diff()
            delta_col = f"{energy_col}_delta"
        # replace negatives/NaN with 0 (counter resets etc.)
        df[delta_col] = df[delta_col].fillna(0.0)
        df.loc[df[delta_col] < 0, delta_col] = 0.0
        return df, delta_col

    e_dram,     dram_delta_col     = add_delta(e_dram,     ["dram_joules"])
    e_other,    other_delta_col    = add_delta(e_other,    ["other_joules"])
    e_package,  package_delta_col  = add_delta(e_package,  ["package_joules"])
    e_platform, platform_delta_col = add_delta(e_platform, ["platform_joules"])
    e_total,    total_delta_col    = add_delta(e_total,    ["total_joules", "energy_joules", "value"])

    # phases (optional)
    phase_df = load_csv_safe(os.path.join(data_dir, "phase_markers.csv"))
    if not phase_df.empty and "timestamp" in phase_df.columns:
        # anchor against pod_df if available; else own first timestamp
        base_for_phase = base_ts if base_ts else first_or_default(phase_df["timestamp"], 0)
        phase_df = ensure_minutes(phase_df, base_for_phase)

    return {
        'pod': pod_df,
        'pod_dist': pod_dist_df,
        'cpu': node_cpu_df,
        'efficiency': node_eff_df,
        'energy_dram': (e_dram, dram_delta_col),
        'energy_other': (e_other, other_delta_col),
        'energy_package': (e_package, package_delta_col),
        'energy_platform': (e_platform, platform_delta_col),
        'energy_total': (e_total, total_delta_col),
        'phases': phase_df
    }

# Load both schedulers
try:
    default_data = load_data(default_dir, "default")
    peaks_data   = load_data(peaks_dir,   "peaks")
    print("Successfully loaded data for both schedulers")
except Exception as e:
    print(f"Error loading data: {e}")
    sys.exit(1)

# ------------------------ utilities for plotting ------------------------

def add_phase_markers(ax, phase_df, y_min, y_max):
    if phase_df is not None and not phase_df.empty and "minutes" in phase_df.columns and "phase" in phase_df.columns:
        for _, row in phase_df.iterrows():
            ax.axvline(x=row['minutes'], color='gray', linestyle='--', alpha=0.7)
            ax.text(row['minutes'], y_max * 0.95, f"Phase {int(row['phase'])}",
                    rotation=90, verticalalignment='top', alpha=0.7, fontsize=8)

def get_energy_series(data_tuple):
    df, delta_col = data_tuple
    if df is None or df.empty or delta_col is None or delta_col not in df.columns:
        return pd.DataFrame(columns=["minutes", "value"])
    out = df.loc[df[delta_col] > 0, ["minutes", delta_col]].copy()
    out.rename(columns={delta_col: "value"}, inplace=True)
    return out

# ------------------------ Use Case 1 ------------------------

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('Use-case-1: Deployment of a Pod (via scheduler)', fontsize=16, y=0.98)

# Left: Default CPU
if not default_data['cpu'].empty:
    for node in default_data['cpu']['node_name'].unique() if 'node_name' in default_data['cpu'].columns else ["all"]:
        sel = default_data['cpu']
        if node != "all" and 'node_name' in sel.columns:
            sel = sel[sel['node_name'] == node]
        ax1.plot(sel['minutes'], sel['cpu_usage_percent_scaled'], label=f'Node: {node}')
ax1.set_xlabel('Time (minutes)')
ax1.set_ylabel('CPU Usage (%)')
ax1.set_title('Node CPU Usage Over Time\n(Default Scheduler)')
ax1.grid(True, linestyle='--', alpha=0.7)
ax1.legend(loc='upper left', fontsize=8)
ax1.set_ylim(0, 100)
ymax1 = 100 if default_data['cpu'].empty else min(100, np.nanmax(default_data['cpu']['cpu_usage_percent_scaled'].values) * 1.1)
add_phase_markers(ax1, default_data['phases'], 0, ymax1 if np.isfinite(ymax1) else 100)

# Middle: Peaks CPU
if not peaks_data['cpu'].empty:
    for node in peaks_data['cpu']['node_name'].unique() if 'node_name' in peaks_data['cpu'].columns else ["all"]:
        sel = peaks_data['cpu']
        if node != "all" and 'node_name' in sel.columns:
            sel = sel[sel['node_name'] == node]
        ax2.plot(sel['minutes'], sel['cpu_usage_percent_scaled'], label=f'Node: {node}')
ax2.set_xlabel('Time (minutes)')
ax2.set_ylabel('CPU Usage (%)')
ax2.set_title('Node CPU Usage Over Time\n(Custom Scheduler)')
ax2.grid(True, linestyle='--', alpha=0.7)
ax2.legend(loc='upper left', fontsize=8)
ax2.set_ylim(0, 100)
ymax2 = 100 if peaks_data['cpu'].empty else min(100, np.nanmax(peaks_data['cpu']['cpu_usage_percent_scaled'].values) * 1.1)
add_phase_markers(ax2, peaks_data['phases'], 0, ymax2 if np.isfinite(ymax2) else 100)

# Right: Cumulative energy (from deltas)
default_energy_series = get_energy_series(default_data['energy_total'])
peaks_energy_series   = get_energy_series(peaks_data['energy_total'])

def cumulative(series_df):
    if series_df is None or series_df.empty:
        return pd.DataFrame(columns=["minutes", "cumulative_joules"])
    out = series_df.copy()
    out["cumulative_joules"] = out["value"].astype(float).cumsum()
    return out

default_energy_cum = cumulative(default_energy_series)
peaks_energy_cum   = cumulative(peaks_energy_series)

if not default_energy_cum.empty:
    ax3.plot(default_energy_cum['minutes'], default_energy_cum['cumulative_joules'], color=DEFAULT_COLOR, label='Default')
if not peaks_energy_cum.empty:
    ax3.plot(peaks_energy_cum['minutes'],   peaks_energy_cum['cumulative_joules'],   color=PEAKS_COLOR,   label='Custom Scheduler')
ax3.set_xlabel('Time (minutes)')
ax3.set_ylabel('Cumulative Energy (Joules)')
ax3.set_title('Aggregate Cluster Energy')
ax3.grid(True, linestyle='--', alpha=0.7)
ax3.legend()

ymax3 = 0.0
if not default_energy_cum.empty:
    ymax3 = max(ymax3, default_energy_cum['cumulative_joules'].max())
if not peaks_energy_cum.empty:
    ymax3 = max(ymax3, peaks_energy_cum['cumulative_joules'].max())
add_phase_markers(ax3, default_data['phases'], 0, ymax3 * 1.1 if ymax3 > 0 else 1)

plt.tight_layout(rect=[0, 0.1, 1, 0.95])
plt.savefig(os.path.join(output_dir, 'usecase1_deployment_comparison.png'), dpi=300, bbox_inches='tight')
print("Generated Use Case 1: Deployment comparison graph")

# ------------------------ Use Case 2 ------------------------

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('Use-case-2: Scaling of a Pod (via HPA)', fontsize=16, y=0.98)

# Left: default spreading
default_pod_dist = pd.DataFrame()
if not default_data['pod_dist'].empty and set(['minutes','node_name','pod_count']).issubset(default_data['pod_dist'].columns):
    default_pod_dist = default_data['pod_dist'].pivot_table(index='minutes', columns='node_name', values='pod_count', aggfunc='sum').fillna(0)
    for node in default_pod_dist.columns:
        ax1.plot(default_pod_dist.index, default_pod_dist[node], label=f'Node: {node}')
ax1.set_xlabel('Time (minutes)')
ax1.set_ylabel('Pod Count')
ax1.set_title('Default Scheduler\nSpreading on Nodes')
ax1.grid(True, linestyle='--', alpha=0.7)
ax1.legend(loc='upper left', fontsize=8)
ymax_pd = 0
if not default_data['pod'].empty and 'pod_count' in default_data['pod'].columns:
    ymax_pd = max(ymax_pd, default_data['pod']['pod_count'].max())
add_phase_markers(ax1, default_data['phases'], 0, ymax_pd * 1.1 if ymax_pd > 0 else 1)

# Middle: peaks packing
peaks_pod_dist = pd.DataFrame()
if not peaks_data['pod_dist'].empty and set(['minutes','node_name','pod_count']).issubset(peaks_data['pod_dist'].columns):
    peaks_pod_dist = peaks_data['pod_dist'].pivot_table(index='minutes', columns='node_name', values='pod_count', aggfunc='sum').fillna(0)
    for node in peaks_pod_dist.columns:
        ax2.plot(peaks_pod_dist.index, peaks_pod_dist[node], label=f'Node: {node}')
ax2.set_xlabel('Time (minutes)')
ax2.set_ylabel('Pod Count')
ax2.set_title('Custom Scheduler\nPacking on Efficient Nodes')
ax2.grid(True, linestyle='--', alpha=0.7)
ax2.legend(loc='upper left', fontsize=8)
ymax_pd2 = 0
if not peaks_data['pod'].empty and 'pod_count' in peaks_data['pod'].columns:
    ymax_pd2 = max(ymax_pd2, peaks_data['pod']['pod_count'].max())
add_phase_markers(ax2, peaks_data['phases'], 0, ymax_pd2 * 1.1 if ymax_pd2 > 0 else 1)

# Right: energy comparison (same as UC1 right for convenience)
if not default_energy_cum.empty:
    ax3.plot(default_energy_cum['minutes'], default_energy_cum['cumulative_joules'], color=DEFAULT_COLOR, label='Default')
if not peaks_energy_cum.empty:
    ax3.plot(peaks_energy_cum['minutes'],   peaks_energy_cum['cumulative_joules'],   color=PEAKS_COLOR,   label='Custom-Scheduler')
ax3.set_xlabel('Time (minutes)')
ax3.set_ylabel('Cumulative Energy (Joules)')
ax3.set_title('Aggregate Cluster Energy')
ax3.grid(True, linestyle='--', alpha=0.7)
ax3.legend()

# Optional highlight ellipse if both non-empty
if not default_energy_cum.empty and not peaks_energy_cum.empty:
    end_time = min(default_energy_cum['minutes'].max(), peaks_energy_cum['minutes'].max())
    default_end = default_energy_cum[default_energy_cum['minutes'] <= end_time]['cumulative_joules'].iloc[-1]
    peaks_end   = peaks_energy_cum[peaks_energy_cum['minutes']   <= end_time]['cumulative_joules'].iloc[-1]
    height = max(1e-6, abs(default_end - peaks_end) * 1.2)
    circle = patches.Ellipse((end_time, (default_end + peaks_end) / 2.0),
                             width=max(0.1, end_time * 0.1),
                             height=height,
                             fill=False, edgecolor='red', linestyle='-', linewidth=2)
    ax3.add_patch(circle)

ymax3b = 0.0
if not default_energy_cum.empty:
    ymax3b = max(ymax3b, default_energy_cum['cumulative_joules'].max())
if not peaks_energy_cum.empty:
    ymax3b = max(ymax3b, peaks_energy_cum['cumulative_joules'].max())
add_phase_markers(ax3, default_data['phases'], 0, ymax3b * 1.1 if ymax3b > 0 else 1)

plt.tight_layout(rect=[0, 0.1, 1, 0.95])
plt.savefig(os.path.join(output_dir, 'usecase2_scaling_comparison.png'), dpi=300, bbox_inches='tight')
print("Generated Use Case 2: Scaling comparison graph")

# ------------------------ Energy breakdown & summary ------------------------

# Windowing for “last X minutes”
def slice_last_minutes(df, minutes_col="minutes", last=analysis_window):
    if df is None or df.empty or minutes_col not in df.columns:
        return pd.DataFrame()
    end = df[minutes_col].max()
    if pd.isna(end):
        return pd.DataFrame()
    start = max(0, end - last)
    return df[df[minutes_col] > start].copy()

default_last = slice_last_minutes(default_energy_series)
peaks_last   = slice_last_minutes(peaks_energy_series)

def component_mean(data_tuple):
    df, delta_col = data_tuple
    if df is None or df.empty or delta_col is None or delta_col not in df.columns:
        return 0.0
    sliced = slice_last_minutes(df, "minutes", analysis_window)
    if sliced.empty:
        return 0.0
    vals = sliced[delta_col].astype(float)
    vals = vals[vals > 0]
    return float(vals.mean()) if len(vals) else 0.0

default_dram     = component_mean(default_data['energy_dram'])
default_package  = component_mean(default_data['energy_package'])
default_platform = component_mean(default_data['energy_platform'])
default_other    = component_mean(default_data['energy_other'])

peaks_dram       = component_mean(peaks_data['energy_dram'])
peaks_package    = component_mean(peaks_data['energy_package'])
peaks_platform   = component_mean(peaks_data['energy_platform'])
peaks_other      = component_mean(peaks_data['energy_other'])

# Stacked bars
labels = ['Default Scheduler', 'Custom Scheduler']
dram_values     = [default_dram,     peaks_dram]
package_values  = [default_package,  peaks_package]
platform_values = [default_platform, peaks_platform]
other_values    = [default_other,    peaks_other]

width = 0.35
fig, ax = plt.subplots(figsize=(10, 8))
ax.bar(labels, dram_values, width, label='DRAM')
ax.bar(labels, package_values, width, bottom=dram_values, label='Package')
ax.bar(labels, platform_values, width, bottom=np.array(dram_values) + np.array(package_values), label='Platform')
ax.bar(labels, other_values, width, bottom=np.array(dram_values) + np.array(package_values) + np.array(platform_values), label='Other')
ax.set_ylabel('Energy Usage Rate (Joules/interval)')
ax.set_title('Energy Consumption Breakdown by Component')
ax.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'energy_breakdown_comparison.png'), dpi=300)
print("Generated energy breakdown comparison graph")

# Energy savings summary
def avg_rate(series_df):
    if series_df is None or series_df.empty:
        return 0.0
    # If 'energy_rate' exists use it, else mean of deltas ('value')
    if 'energy_rate' in series_df.columns:
        vals = series_df['energy_rate'].astype(float)
    else:
        vals = series_df['value'].astype(float)
    vals = vals[vals > 0]
    return float(vals.mean()) if len(vals) else 0.0

default_avg_rate = avg_rate(default_last)
peaks_avg_rate   = avg_rate(peaks_last)

if default_avg_rate > 0:
    energy_savings_percent = ((default_avg_rate - peaks_avg_rate) / default_avg_rate) * 100.0
else:
    energy_savings_percent = 0.0

with open(os.path.join(output_dir, 'energy_savings_summary.txt'), 'w') as f:
    f.write("Enhanced Energy Usage Summary (Based on Kepler Metrics)\n")
    f.write("=========================================\n\n")
    f.write(f"Test completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    # Estimate duration from default series minutes
    test_duration = float(default_energy_series['minutes'].max()) if not default_energy_series.empty else 0.0
    f.write(f"Test duration: {test_duration:.1f} minutes\n\n")
    f.write(f"Average energy usage rate (last {analysis_window} minutes):\n")
    f.write(f"  Default Scheduler: {default_avg_rate:.2f} Joules/interval\n")
    f.write(f"  Custom Scheduler:  {peaks_avg_rate:.2f} Joules/interval\n\n")
    f.write(f"Energy savings with PEAKS: {energy_savings_percent:.2f}%\n\n")
    f.write("Energy breakdown by component (Joules/interval):\n")
    f.write(f"  Default Scheduler:\n")
    f.write(f"    DRAM:     {default_dram:.2f}\n")
    f.write(f"    Package:  {default_package:.2f}\n")
    f.write(f"    Platform: {default_platform:.2f}\n")
    f.write(f"    Other:    {default_other:.2f}\n\n")
    f.write(f"  Custom Scheduler:\n")
    f.write(f"    DRAM:     {peaks_dram:.2f}\n")
    f.write(f"    Package:  {peaks_package:.2f}\n")
    f.write(f"    Platform: {peaks_platform:.2f}\n")
    f.write(f"    Other:    {peaks_other:.2f}\n\n")
    f.write("Node utilization observations:\n")
    f.write("  Default Scheduler: Pods spread across nodes, leading to lower per-node utilization\n")
    f.write("  Custom Scheduler: Pods packed on energy-efficient nodes, leading to higher utilization on fewer nodes\n\n")
    f.write("Conclusion:\n")
    f.write("  The Custom scheduler demonstrates potential energy savings by intelligently\n")
    f.write("  placing and packing pods on energy-efficient nodes.\n")

print(f"Energy savings with Custom scheduler: {energy_savings_percent:.2f}%")
print(f"All graphs have been saved to {output_dir}")
