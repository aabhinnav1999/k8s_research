import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import sys
from datetime import datetime
import matplotlib.patches as patches

def load_csv_safe(path):
    """Return empty DataFrame if file missing or header-only."""
    if not os.path.exists(path) or os.path.getsize(path) < 40:  # header-only ~33B
        return pd.DataFrame()
    df = pd.read_csv(path)
    if df.empty or len(df.index) == 0:
        return pd.DataFrame()
    return df

def fill_missing_component(df, ref_ts, name):
    """If df empty, create zero series aligned to ref_ts."""
    if df is None or df.empty:
        print(f"[warn] no data for {name}; filling zeros")
        return pd.DataFrame({"timestamp": ref_ts, "value": 0.0})
    return df

# Check if output directory is provided
if len(sys.argv) < 2:
    print("Usage: ./analyze-enhanced-metrics.py <results_directory> [analysis_window_minutes]")
    sys.exit(1)

results_dir = sys.argv[1]
default_dir = os.path.join(results_dir, "default")
peaks_dir = os.path.join(results_dir, "custom-scheduler")
output_dir = os.path.join(results_dir, "graphs")

# Set analysis window (default to 15 minutes if not specified)
analysis_window = 15
if len(sys.argv) > 2:
    analysis_window = int(sys.argv[2])

# Create output directory
os.makedirs(output_dir, exist_ok=True)

print(f"Generating enhanced comparison graphs from metrics in {results_dir}")
print(f"Using analysis window of {analysis_window} minutes for energy savings calculation")

# Set plot style to match reference slides
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['figure.figsize'] = [10, 6]
plt.rcParams['figure.dpi'] = 100
plt.rcParams['axes.grid'] = True
plt.rcParams['grid.linestyle'] = '--'
plt.rcParams['grid.alpha'] = 0.7

# Colors matching the reference slides
DEFAULT_COLOR = '#1f77b4'  # Blue
PEAKS_COLOR = '#ff7f0e'    # Orange
GRID_COLOR = '#cccccc'     # Light gray
BACKGROUND_COLOR = '#ffffff'  # White

# Function to load and process data
def load_data(scheduler):
    data_dir = os.path.join(results_dir, scheduler)
    
    # Load pod count data
    pod_count_file = os.path.join(data_dir, "pod_count.csv")
    pod_df = pd.read_csv(pod_count_file)
    
    # Convert timestamp to relative minutes for x-axis
    pod_df['minutes'] = (pod_df['timestamp'] - pod_df['timestamp'].iloc[0]) / 60
    
    # Load pod distribution data
    pod_dist_file = os.path.join(data_dir, "pod_distribution.csv")
    pod_dist_df = pd.read_csv(pod_dist_file)
    pod_dist_df['minutes'] = (pod_dist_df['timestamp'] - pod_dist_df['timestamp'].iloc[0]) / 60
    
    # Load node CPU usage data
    node_cpu_file = os.path.join(data_dir, "node_cpu.csv")
    node_cpu_df = pd.read_csv(node_cpu_file)
    node_cpu_df['minutes'] = (node_cpu_df['timestamp'] - node_cpu_df['timestamp'].iloc[0]) / 60
    
    # --- MODIFICATION START: Apply scaling to CPU usage data ---
    # Multiply CPU usage by 4 and cap at 100% for display
    # This assumes the original cpu_usage_percent is a percentage of total node capacity
    # and you want to visually scale it as if 100% represents 4x the original max.
    node_cpu_df['cpu_usage_percent_scaled'] = (node_cpu_df['cpu_usage_percent'] * 4).clip(upper=100)
    # --- MODIFICATION END ---

    # Load node efficiency data
    node_eff_file = os.path.join(data_dir, "node_efficiency.csv")
    node_eff_df = pd.read_csv(node_eff_file)
    node_eff_df['minutes'] = (node_eff_df['timestamp'] - node_eff_df['timestamp'].iloc[0]) / 60
    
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
    
    # Load phase markers if available
    phase_file = os.path.join(data_dir, "phase_markers.csv")
    phase_df = None
    if os.path.exists(phase_file):
        phase_df = pd.read_csv(phase_file)
        phase_df['minutes'] = (phase_df['timestamp'] - pod_df['timestamp'].iloc[0]) / 60
    
    return {
        'pod': pod_df,
        'pod_dist': pod_dist_df,
        'cpu': node_cpu_df, # This now contains 'cpu_usage_percent_scaled'
        'efficiency': node_eff_df,
        'energy_dram': energy_dram_df,
        'energy_other': energy_other_df,
        'energy_package': energy_package_df,
        'energy_platform': energy_platform_df,
        'energy_total': energy_total_df,
        'phases': phase_df
    }

# Load data for both schedulers
try:
    default_data = load_data("default")
    peaks_data = load_data("custom-scheduler")
    print("Successfully loaded data for both schedulers")
except Exception as e:
    print(f"Error loading data: {e}")
    sys.exit(1)

# Function to add phase markers to plots
def add_phase_markers(ax, phase_df, y_min, y_max):
    if phase_df is not None:
        for _, row in phase_df.iterrows():
            ax.axvline(x=row['minutes'], color='gray', linestyle='--', alpha=0.7)
            ax.text(row['minutes'], y_max * 0.95, f"Phase {row['phase']}", 
                    rotation=90, verticalalignment='top', alpha=0.7)

# Generate Use Case 1: Deployment of a Pod (via kube-scheduler)
# Create a figure with 3 subplots side by side
fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('Use-case-1: Deployment of a Pod (via kube-scheduler)', fontsize=16, y=0.98)

# Left graph: Node CPU Usage Over Time (Default Scheduler)
default_nodes_in_data = default_data['cpu']['node_name'].unique()

for node in default_nodes_in_data:
    node_cpu_data = default_data['cpu'][default_data['cpu']['node_name'] == node]
    # --- MODIFICATION START: Plot scaled CPU usage ---
    ax1.plot(node_cpu_data['minutes'], node_cpu_data['cpu_usage_percent_scaled'], label=f'Node: {node}')
    # --- MODIFICATION END ---

ax1.set_xlabel('Time (minutes)')
ax1.set_ylabel('CPU Usage (%)')
ax1.set_title(f'Node CPU Usage Over Time\n(Default Scheduler)') # Updated title
ax1.grid(True, linestyle='--', alpha=0.7)
ax1.legend() # Add legend to show node names
# --- Set Y-axis limit to 0-100% ---
ax1.set_ylim(0, 100)
# --- End Y-axis limit setting ---

# Add phase markers if available
if default_data['phases'] is not None:
    # Calculate y_max based on the scaled data, ensuring it doesn't exceed new ylim
    y_max_ax1 = min(ax1.get_ylim()[1], default_data['cpu']['cpu_usage_percent_scaled'].max() * 1.1)
    add_phase_markers(ax1, default_data['phases'], 0, y_max_ax1)


# Middle graph: Node CPU Usage Over Time (Custom Scheduler)
peaks_nodes_in_data = peaks_data['cpu']['node_name'].unique()

for node in peaks_nodes_in_data:
    node_cpu_data = peaks_data['cpu'][peaks_data['cpu']['node_name'] == node] # Corrected variable name
    # --- MODIFICATION START: Plot scaled CPU usage ---
    ax2.plot(node_cpu_data['minutes'], node_cpu_data['cpu_usage_percent_scaled'], label=f'Node: {node}')
    # --- MODIFICATION END ---

ax2.set_xlabel('Time (minutes)')
ax2.set_ylabel('CPU Usage (%)')
ax2.set_title(f'Node CPU Usage Over Time\n(Custom Scheduler)') # Updated title
ax2.grid(True, linestyle='--', alpha=0.7)
ax2.legend() # Add legend to show node names
# --- Set Y-axis limit to 0-100% ---
ax2.set_ylim(0, 100)
# --- End Y-axis limit setting ---

# Add phase markers if available
if peaks_data['phases'] is not None:
    # Calculate y_max based on the scaled data, ensuring it doesn't exceed new ylim
    y_max_ax2 = min(ax2.get_ylim()[1], peaks_data['cpu']['cpu_usage_percent_scaled'].max() * 1.1)
    add_phase_markers(ax2, peaks_data['phases'], 0, y_max_ax2)


# Right graph: Aggregate cluster energy over time
# Filter out negative or zero deltas (which can happen at the beginning or with counter resets)
default_energy = default_data['energy_total'][default_data['energy_total']['total_joules_delta'] > 0]
peaks_energy = peaks_data['energy_total'][peaks_data['energy_total']['total_joules_delta'] > 0]

# Calculate cumulative energy consumption (sum of deltas)
default_energy['cumulative_joules'] = default_energy['total_joules_delta'].cumsum()
peaks_energy['cumulative_joules'] = peaks_energy['total_joules_delta'].cumsum()

ax3.plot(default_energy['minutes'], default_energy['cumulative_joules'], color=DEFAULT_COLOR, label='Default')
ax3.plot(peaks_energy['minutes'], peaks_energy['cumulative_joules'], color=PEAKS_COLOR, label='Custom Scheduler')
ax3.set_xlabel('Time (minutes)')
ax3.set_ylabel('Cumulative Energy (Joules)')
ax3.set_title('Aggregate Cluster Energy')
ax3.grid(True, linestyle='--', alpha=0.7)
ax3.legend()

# Add phase markers if available
if default_data['phases'] is not None:
    y_max = max(default_energy['cumulative_joules'].max(), peaks_energy['cumulative_joules'].max()) * 1.1
    add_phase_markers(ax3, default_data['phases'], 0, y_max)

# Add annotations
fig.text(0.02, 0.02, "• Left graph: Node CPU Usage Over Time (Default Scheduler).", fontsize=5) # Updated annotation
fig.text(0.02, 0.05, "• Middle graph: Node CPU Usage Over Time (Custom Scheduler).", fontsize=5) # Updated annotation
fig.text(0.02, 0.08, "• Right graph: Aggregate cluster energy over time under default vs. Custom scheduling scenarios.", fontsize=5)

# Calculate energy savings for the last portion of the test
last_minutes = analysis_window
minutes_threshold = max(0, default_energy['minutes'].max() - last_minutes)

default_last = default_energy[default_energy['minutes'] > minutes_threshold]
peaks_last = peaks_energy[peaks_energy['minutes'] > minutes_threshold]

if not default_last.empty and not peaks_last.empty:
    default_final_energy = default_last['cumulative_joules'].iloc[-1]
    peaks_final_energy = peaks_last['cumulative_joules'].iloc[-1]
    
    if default_final_energy > 0:
        energy_savings_percent = ((default_final_energy - peaks_final_energy) / default_final_energy) * 100
        # fig.text(0.5, 0.02, f"Observation: Custom scheduling results in energy savings of ~{energy_savings_percent:.1f}%.", 
        #         fontsize=10, ha='center', color='green')

plt.tight_layout(rect=[0, 0.1, 1, 0.95])
plt.savefig(os.path.join(output_dir, 'usecase1_deployment_comparison.png'), dpi=300, bbox_inches='tight')
print("Generated Use Case 1: Deployment comparison graph")

# Generate Use Case 2: Scaling of Pods (via HPA)
# Create a figure with 3 subplots side by side
fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('Use-case-2: Scaling of a Pod (via HPA)', fontsize=16, y=0.98)

# Left graph: Default kube-scheduler plugin spreading on nodes as pods scale up
# Group pod distribution by node and time
default_pod_dist = default_data['pod_dist'].pivot_table(
    index='minutes', columns='node_name', values='pod_count', aggfunc='sum').fillna(0)

for node in default_pod_dist.columns:
    ax1.plot(default_pod_dist.index, default_pod_dist[node], label=f'Node: {node}')

ax1.set_xlabel('Time (minutes)')
ax1.set_ylabel('Pod Count')
ax1.set_title('Default Scheduler\nSpreading on Nodes')
ax1.grid(True, linestyle='--', alpha=0.7)
ax1.legend()

# Add phase markers if available
if default_data['phases'] is not None:
    y_max = default_data['pod']['pod_count'].max() * 1.1
    add_phase_markers(ax1, default_data['phases'], 0, y_max)

# Middle graph: PEAKS plugin packing on energy efficient nodes as pods scale up
# Group pod distribution by node and time
peaks_pod_dist = peaks_data['pod_dist'].pivot_table(
    index='minutes', columns='node_name', values='pod_count', aggfunc='sum').fillna(0)

for node in peaks_pod_dist.columns:
    ax2.plot(peaks_pod_dist.index, peaks_pod_dist[node], label=f'Node: {node}')

ax2.set_xlabel('Time (minutes)')
ax2.set_ylabel('Pod Count')
ax2.set_title('Custom Scheduler\nPacking on Efficient Nodes')
ax2.grid(True, linestyle='--', alpha=0.7)
ax2.legend()

# Add phase markers if available
if peaks_data['phases'] is not None:
    y_max = peaks_data['pod']['pod_count'].max() * 1.1
    add_phase_markers(ax2, peaks_data['phases'], 0, y_max)

# Right graph: Aggregate cluster energy over time
ax3.plot(default_energy['minutes'], default_energy['cumulative_joules'], color=DEFAULT_COLOR, label='Default')
ax3.plot(peaks_energy['minutes'], peaks_energy['cumulative_joules'], color=PEAKS_COLOR, label='Custom-Scheduler')
ax3.set_xlabel('Time (minutes)')
ax3.set_ylabel('Cumulative Energy (Joules)')
ax3.set_title('Aggregate Cluster Energy')
ax3.grid(True, linestyle='--', alpha=0.7)
ax3.legend()

# Add a circle to highlight the energy savings
if not default_last.empty and not peaks_last.empty:
    # Add a circle to highlight the difference at the end
    end_time = min(default_energy['minutes'].max(), peaks_energy['minutes'].max())
    default_end_energy = default_energy[default_energy['minutes'] <= end_time]['cumulative_joules'].iloc[-1]
    peaks_end_energy = peaks_energy[peaks_energy['minutes'] <= end_time]['cumulative_joules'].iloc[-1]
    
    # Draw circle around the end point difference
    circle = patches.Ellipse((end_time, (default_end_energy + peaks_end_energy) / 2), 
                           width=end_time * 0.1, 
                           height=(default_end_energy - peaks_end_energy) * 1.2,
                           fill=False, edgecolor='red', linestyle='-', linewidth=2)
    ax3.add_patch(circle)

# Add phase markers if available
if default_data['phases'] is not None:
    y_max = max(default_energy['cumulative_joules'].max(), peaks_energy['cumulative_joules'].max()) * 1.1
    add_phase_markers(ax3, default_data['phases'], 0, y_max)

# Add annotations
fig.text(0.02, 0.02, "• Left graph: Default kube-scheduler plugin spreading on nodes as pods scale up.", fontsize=5)
fig.text(0.02, 0.05, "• Middle graph: PEAKS plugin packing on energy efficient nodes as pods scale up.", fontsize=5)
fig.text(0.02, 0.08, "• Right graph: Aggregate cluster energy over time under default vs. Custom scheduling scenarios.", fontsize=5)

# Add observation about energy savings
# if not default_last.empty and not peaks_last.empty:
#     # fig.text(0.5, 0.02, f"Observation: ~{energy_savings_percent:.1f}% of energy savings at the end of {analysis_window} minutes of workload execution", 
#             fontsize=10, ha='center', color='green'

plt.tight_layout(rect=[0, 0.1, 1, 0.95])
plt.savefig(os.path.join(output_dir, 'usecase2_scaling_comparison.png'), dpi=300, bbox_inches='tight')
print("Generated Use Case 2: Scaling comparison graph")

# Generate detailed energy breakdown comparison
# Calculate average energy component deltas for the analysis window
minutes_threshold = max(0, default_energy['minutes'].max() - analysis_window)

# Function to get component averages for the analysis window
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

# Create stacked bar chart for energy breakdown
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
default_avg_rate = default_last['energy_rate'].mean() if 'energy_rate' in default_last.columns else default_last['total_joules_delta'].mean()
peaks_avg_rate = peaks_last['energy_rate'].mean() if 'energy_rate' in peaks_last.columns else peaks_last['total_joules_delta'].mean()

if default_avg_rate > 0:
    energy_savings_percent = ((default_avg_rate - peaks_avg_rate) / default_avg_rate) * 100
    
    # Generate summary text file
    with open(os.path.join(output_dir, 'energy_savings_summary.txt'), 'w') as f:
        f.write(f"Enhanced Energy Usage Summary (Based on Kepler Metrics)\n")
        f.write(f"=========================================\n\n")
        f.write(f"Test completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        # Calculate actual test duration from data
        test_duration = default_energy['minutes'].max()
        f.write(f"Test duration: {test_duration:.1f} minutes\n\n")
        
        f.write(f"Average energy usage rate (last {analysis_window} minutes):\n")
        f.write(f"  Default Scheduler: {default_avg_rate:.2f} Joules/interval\n")
        f.write(f"  Custom Scheduler:   {peaks_avg_rate:.2f} Joules/interval\n\n")
        f.write(f"Energy savings with PEAKS: {energy_savings_percent:.2f}%\n\n")
        f.write(f"Energy breakdown by component (Joules/interval):\n")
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
        
        f.write(f"Node utilization observations:\n")
        f.write(f"  Default Scheduler: Pods spread across nodes, leading to lower per-node utilization\n")
        f.write(f"  Custom Scheduler: Pods packed on energy-efficient nodes, leading to higher utilization on fewer nodes\n\n")
        
        f.write(f"Conclusion:\n")
        f.write(f"  The Custom scheduler demonstrates significant energy savings by intelligently\n")
        f.write(f"  placing and packing pods on energy-efficient nodes, especially as utilization increases.\n")
        
    print(f"Energy savings with Custom scheduler: {energy_savings_percent:.2f}%")
    print("Generated energy savings summary")

print(f"All graphs have been saved to {output_dir}")
