import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import sys
import torch

# Add the directory containing model.py to sys.path
sys.path.append('/home/ubuntu/upload')  # Correct path to where model.py is located
from model import UtilisationPowerModel

# Load the data files
power = pd.read_csv("node_power_metrics_df.csv")
util = pd.read_csv("cpu_util_agg_df.csv")

# Convert timestamps to datetime objects for both dataframes
power['timestamp'] = pd.to_datetime(power['timestamp'])
util['timestamp'] = pd.to_datetime(util['timestamp'])

# Get unique nodes
nodes = power['instance'].unique()
print(f"Found {len(nodes)} unique nodes: {nodes}")

# Create a dictionary to store results
results = {}

# Process each node separately
for node in nodes:
    print(f"\n\nProcessing node: {node}")
    
    # Filter data for this node
    node_power = power[power['instance'] == node].sort_values('timestamp')
    node_util = util[util['instance'] == node].sort_values('timestamp')
    
    print(f"  Power data points: {len(node_power)}")
    print(f"  Util data points: {len(node_util)}")
    
    if len(node_power) == 0 or len(node_util) == 0:
        print(f"  Skipping node {node} due to insufficient data")
        continue
    
    # Merge with a tolerance to handle timestamp differences
    merged_df = pd.merge_asof(
        node_util, 
        node_power, 
        on='timestamp',
        tolerance=pd.Timedelta('30s'),  # Allow timestamps to be within 30 seconds
        direction='nearest'  # Use the nearest timestamp if within tolerance
    )
    
    print(f"  Merged data points: {len(merged_df)}")
    
    if len(merged_df) < 10:  # Need enough points for meaningful model
        print(f"  Skipping node {node} due to insufficient merged data")
        continue
    
    # Ensure power column exists
    if 'power' not in merged_df.columns:
        merged_df['power'] = merged_df['package'] + merged_df['dram']
    
    # Calculate the differences for power and utilization
    merged_df['util_diff'] = merged_df['value'].diff()
    merged_df['power_diff'] = merged_df['power'].diff()
    
    # Drop rows with NaN values (first row after diff)
    merged_df = merged_df.dropna()
    
    # Remove any negative or zero values that could cause issues
    merged_df = merged_df[(merged_df['util_diff'] > 0) & (merged_df['power_diff'] > 0)]
    
    print(f"  Filtered data points: {len(merged_df)}")
    
    if len(merged_df) < 10:  # Need enough points for meaningful model
        print(f"  Skipping node {node} due to insufficient filtered data")
        continue
    
    # Normalize the utilization values to be between 0 and 1
    merged_df['util_norm'] = merged_df['util_diff'] / merged_df['util_diff'].max()
    
    # Prepare the data for the model
    training_data = merged_df[['util_norm', 'power_diff']].copy()
    training_data.columns = ['util', 'power']  # Renaming for compatibility with the model
    
    print(f"  Training data shape: {training_data.shape}")
    print(f"  Util range: {training_data['util'].min():.6f} to {training_data['util'].max():.6f}")
    print(f"  Power range: {training_data['power'].min():.2f} to {training_data['power'].max():.2f}")
    
    # Check for any NaN or infinite values
    if training_data.isna().sum().sum() > 0:
        print(f"  Warning: {training_data.isna().sum().sum()} NaN values in training data")
        continue
        
    if np.isinf(training_data).sum().sum() > 0:
        print(f"  Warning: {np.isinf(training_data).sum().sum()} infinite values in training data")
        continue
    
    # Initialize the model
    m = UtilisationPowerModel()
    
    # Train the model
    try:
        # Create a figure for this node
        plt.figure(figsize=(10, 6))
        
        # Use a smaller number of epochs for initial testing
        result = m.get_model(training_data, learning_rate=0.0001, epochs=5000)
        
        # Extract model parameters
        k0, k1, k2 = result[2]
        k0_val = k0.item()
        k1_val = k1.item()
        k2_val = k2.item()
        
        # Calculate idle power
        idle_power = m.get_idle_power(result[2]).item()
        
        print(f"  Model parameters: k0={k0_val:.2f}, k1={k1_val:.2f}, k2={k2_val:.2f}")
        print(f"  Estimated idle power: {idle_power:.2f}")
        
        # Store results
        results[node] = {
            'k0': k0_val,
            'k1': k1_val,
            'k2': k2_val,
            'idle_power': idle_power
        }
        
        # Save the figure for this node
        plt.savefig(f"{node}_model_results.png")
        print(f"  Results saved to {node}_model_results.png")
        
        # Create a scatter plot of the original data
        plt.figure(figsize=(10, 6))
        plt.scatter(training_data['util'], training_data['power'], alpha=0.5)
        plt.title(f'Power vs Utilization - {node}')
        plt.xlabel('Normalized Utilization')
        plt.ylabel('Power Difference (J)')
        plt.grid(True)
        plt.savefig(f"{node}_power_vs_util.png")
        print(f"  Scatter plot saved to {node}_power_vs_util.png")
        
    except Exception as e:
        print(f"  Error during model training: {e}")

# Print summary of results
print("\n\n===== SUMMARY OF RESULTS =====")
for node, params in results.items():
    print(f"\nNode: {node}")
    print(f"  k0 = {params['k0']:.2f}")
    print(f"  k1 = {params['k1']:.2f}")
    print(f"  k2 = {params['k2']:.2f}")
    print(f"  Idle Power = {params['idle_power']:.2f}")

# Save results to CSV
results_df = pd.DataFrame.from_dict(results, orient='index')
results_df.index.name = 'node'
results_df.to_csv('node_parameters.csv')
print("\nResults saved to node_parameters.csv")
