#!/usr/bin/env python3

import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import sys
from datetime import datetime

# Check if output directory is provided
if len(sys.argv) < 2:
    print("Usage: ./analyze-kepler-metrics.py <results_directory>")
    sys.exit(1)

results_dir = sys.argv[1]
default_dir = os.path.join(results_dir, "default")
peaks_dir = os.path.join(results_dir, "custom-scheduler")
output_dir = os.path.join(results_dir, "graphs")

# Create output directory
os.makedirs(output_dir, exist_ok=True)

print(f"Generating comparison graphs from Kepler metrics in {results_dir}")

# Function to load and process data
def load_data(scheduler):
    data_dir = os.path.join(results_dir, scheduler)
    
    # Load pod count data
    pod_count_file = os.path.join(data_dir, "pod_count.csv")
    pod_df = pd.read_csv(pod_count_file)
    
    # Convert timestamp to relative minutes for x-axis
    pod_df['minutes'] = (pod_df['timestamp'] - pod_df['timestamp'].iloc[0]) / 60
    
    # Load node CPU usage data
    node_cpu_file = os.path.join(data_dir, "node_cpu.csv")
    node_cpu_df = pd.read_csv(node_cpu_file)
    node_cpu_df['minutes'] = (node_cpu_df['timestamp'] - node_cpu_df['timestamp'].iloc[0]) / 60
    
    # Load energy data files
    energy_dram_file = os.path.join(data_dir, "energy_dram.csv")
    energy_other_file = os.path.join(data_dir, "energy_other.csv")
    energy_package_file = os.path.join(data_dir, "energy_package.csv")
    energy_platform_file = os.path.join(data_dir, "energy_platform.csv")
    energy_total_file = os.path.join(data_dir, "energy_total.csv")
    
    energy_dram_df = pd.read_csv(energy_dram_file)
    energy_other_df = pd.read_csv(energy_other_file)
    energy_package_df = pd.read_csv(energy_package_file)
    energy_platform_df = pd.read_csv(energy_platform_file)
    energy_total_df = pd.read_csv(energy_total_file)
    
    # Add minutes column to energy dataframes
    energy_dram_df['minutes'] = (energy_dram_df['timestamp'] - energy_dram_df['timestamp'].iloc[0]) / 60
    energy_other_df['minutes'] = (energy_other_df['timestamp'] - energy_other_df['timestamp'].iloc[0]) / 60
    energy_package_df['minutes'] = (energy_package_df['timestamp'] - energy_package_df['timestamp'].iloc[0]) / 60
    energy_platform_df['minutes'] = (energy_platform_df['timestamp'] - energy_platform_df['timestamp'].iloc[0]) / 60
    energy_total_df['minutes'] = (energy_total_df['timestamp'] - energy_total_df['timestamp'].iloc[0]) / 60
    
    # Calculate energy deltas (following PEAKS notebook methodology)
    # This converts cumulative joules to delta joules between measurements
    for df in [energy_dram_df, energy_other_df, energy_package_df, energy_platform_df]:
        for node in df['node_name'].unique():
            node_mask = df['node_name'] == node
            energy_col = df.columns[2]  # The energy column (dram_joules, other_joules, etc.)
            df.loc[node_mask, f"{energy_col}_delta"] = df.loc[node_mask, energy_col].diff()
    
    # Calculate total energy delta
    energy_total_df['total_joules_delta'] = energy_total_df['total_joules'].diff()
    
    return {
        'pod': pod_df,
        'cpu': node_cpu_df,
        'energy_dram': energy_dram_df,
        'energy_other': energy_other_df,
        'energy_package': energy_package_df,
        'energy_platform': energy_platform_df,
        'energy_total': energy_total_df
    }

# Load data for both schedulers
try:
    default_data = load_data("default")
    peaks_data = load_data("custom-scheduler")
    print("Successfully loaded data for both schedulers")
except Exception as e:
    print(f"Error loading data: {e}")
    sys.exit(1)

# Generate Graph 1: Pod count over time (Default vs PEAKS)
plt.figure(figsize=(10, 6))
plt.plot(default_data['pod']['minutes'], default_data['pod']['pod_count'], 'r-', label='Default Scheduler')
plt.plot(peaks_data['pod']['minutes'], peaks_data['pod']['pod_count'], 'b-', label='custom Scheduler')
plt.xlabel('Time (minutes)')
plt.ylabel('Number of Pods')
plt.title('Pod Count Over Time: Default vs custom Scheduler')
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'pod_count_comparison.png'), dpi=300)
print("Generated pod count comparison graph")

# Generate Graph 2: Node CPU Usage Distribution (Default Scheduler)
plt.figure(figsize=(10, 6))

# Group by node and get average CPU usage
default_nodes = default_data['cpu']['node_name'].unique()

for node in default_nodes:
    node_data = default_data['cpu'][default_data['cpu']['node_name'] == node]
    plt.plot(node_data['minutes'], node_data['cpu_usage_percent'], label=f'Node: {node}')

plt.xlabel('Time (minutes)')
plt.ylabel('CPU Usage (%)')
plt.title('Node CPU Usage Over Time (Default Scheduler)')
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'default_node_cpu_usage.png'), dpi=300)
print("Generated default scheduler node CPU usage graph")

# Generate Graph 3: Node CPU Usage Distribution (PEAKS Scheduler)
plt.figure(figsize=(10, 6))

# Group by node and get average CPU usage
peaks_nodes = peaks_data['cpu']['node_name'].unique()

for node in peaks_nodes:
    node_data = peaks_data['cpu'][peaks_data['cpu']['node_name'] == node]
    plt.plot(node_data['minutes'], node_data['cpu_usage_percent'], label=f'Node: {node}')

plt.xlabel('Time (minutes)')
plt.ylabel('CPU Usage (%)')
plt.title('Node CPU Usage Over Time Custom Scheduler)')
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'custom_scheduler_node_cpu_usage.png'), dpi=300)
print("Generated custom scheduler node CPU usage graph")

# Generate Graph 4: Total Energy Usage Comparison (using deltas for accurate comparison)
plt.figure(figsize=(10, 6))

# Filter out negative or zero deltas (which can happen at the beginning or with counter resets)
default_energy = default_data['energy_total'][default_data['energy_total']['total_joules_delta'] > 0]
peaks_energy = peaks_data['energy_total'][peaks_data['energy_total']['total_joules_delta'] > 0]

# Calculate cumulative energy consumption (sum of deltas)
default_energy['cumulative_joules'] = default_energy['total_joules_delta'].cumsum()
peaks_energy['cumulative_joules'] = peaks_energy['total_joules_delta'].cumsum()

plt.plot(default_energy['minutes'], default_energy['cumulative_joules'], 'r-', label='Default Scheduler')
plt.plot(peaks_energy['minutes'], peaks_energy['cumulative_joules'], 'b-', label='Custom Scheduler')
plt.xlabel('Time (minutes)')
plt.ylabel('Cumulative Energy (Joules)')
plt.title('Total Energy Usage: Default vs Custom Scheduler')
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'energy_usage_comparison.png'), dpi=300)
print("Generated energy usage comparison graph")

# Generate Graph 5: Energy Usage Rate Comparison
plt.figure(figsize=(10, 6))

# Calculate moving average of energy delta to smooth the data
window = 6  # 1-minute window with 10-second intervals
default_energy['energy_rate'] = default_energy['total_joules_delta'].rolling(window=window).mean()
peaks_energy['energy_rate'] = peaks_energy['total_joules_delta'].rolling(window=window).mean()

# Filter out NaN values from the rolling window
default_energy = default_energy.dropna()
peaks_energy = peaks_energy.dropna()

plt.plot(default_energy['minutes'], default_energy['energy_rate'], 'r-', label='Default Scheduler')
plt.plot(peaks_energy['minutes'], peaks_energy['energy_rate'], 'b-', label='Custom Scheduler')
plt.xlabel('Time (minutes)')
plt.ylabel('Energy Usage Rate (Joules/interval)')
plt.title('Energy Usage Rate: Default vs Custom Scheduler')
plt.grid(True, linestyle='--', alpha=0.7)
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(output_dir, 'energy_rate_comparison.png'), dpi=300)
print("Generated energy rate comparison graph")

# Generate Graph 6: Energy Breakdown by Component
# Calculate average energy component deltas for the last 5 minutes
last_minutes = 15
minutes_threshold = max(0, default_energy['minutes'].max() - last_minutes)

# Function to get component averages for the last 5 minutes
def get_component_averages(data, component, threshold):
    df = data[component]
    df = df[df['minutes'] > threshold]
    energy_col = df.columns[2]  # The energy column (dram_joules, other_joules, etc.)
    delta_col = f"{energy_col}_delta"
    return df[df[delta_col] > 0][delta_col].mean()

# Get averages for each component
default_dram = get_component_averages(default_data, 'energy_dram', minutes_threshold)
default_package = get_component_averages(default_data, 'energy_package', minutes_threshold)
default_platform = get_component_averages(default_data, 'energy_platform', minutes_threshold)
default_other = get_component_averages(default_data, 'energy_other', minutes_threshold)

peaks_dram = get_component_averages(peaks_data, 'energy_dram', minutes_threshold)
peaks_package = get_component_averages(peaks_data, 'energy_package', minutes_threshold)
peaks_platform = get_component_averages(peaks_data, 'energy_platform', minutes_threshold)
peaks_other = get_component_averages(peaks_data, 'energy_other', minutes_threshold)

# Create stacked bar chart
labels = ['Default Scheduler', 'Custom Scheduler']
dram_values = [default_dram, peaks_dram]
package_values = [default_package, peaks_package]
platform_values = [default_platform, peaks_platform]
other_values = [default_other, peaks_other]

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

# Calculate energy savings
# Use the last 5 minutes of data for a stable comparison
default_last = default_energy[default_energy['minutes'] > minutes_threshold]
peaks_last = peaks_energy[peaks_energy['minutes'] > minutes_threshold]

default_avg_rate = default_last['energy_rate'].mean()
peaks_avg_rate = peaks_last['energy_rate'].mean()

if default_avg_rate > 0:
    energy_savings_percent = ((default_avg_rate - peaks_avg_rate) / default_avg_rate) * 100
    
    # Generate summary text file
    with open(os.path.join(output_dir, 'energy_savings_summary.txt'), 'w') as f:
        f.write(f"Energy Usage Summary (Based on Kepler Metrics)\n")
        f.write(f"=========================================\n\n")
        f.write(f"Test completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Test duration: 20 minutes\n\n")
        f.write(f"Average energy usage rate (last {last_minutes} minutes):\n")
        f.write(f"  Default Scheduler: {default_avg_rate:.2f} Joules/interval\n")
        f.write(f"  custom Scheduler:   {peaks_avg_rate:.2f} Joules/interval\n\n")
        f.write(f"Energy savings with PEAKS: {energy_savings_percent:.2f}%\n\n")
        f.write(f"Energy breakdown by component (Joules/interval):\n")
        f.write(f"  Default Scheduler:\n")
        f.write(f"    DRAM:     {default_dram:.2f}\n")
        f.write(f"    Package:  {default_package:.2f}\n")
        f.write(f"    Platform: {default_platform:.2f}\n")
        f.write(f"    Other:    {default_other:.2f}\n\n")
        f.write(f"  custom Scheduler:\n")
        f.write(f"    DRAM:     {peaks_dram:.2f}\n")
        f.write(f"    Package:  {peaks_package:.2f}\n")
        f.write(f"    Platform: {peaks_platform:.2f}\n")
        f.write(f"    Other:    {peaks_other:.2f}\n")
        
    print(f"Energy savings with custom scheduler: {energy_savings_percent:.2f}%")
    print(f"Generated energy savings summary")

print(f"All graphs have been saved to {output_dir}")
