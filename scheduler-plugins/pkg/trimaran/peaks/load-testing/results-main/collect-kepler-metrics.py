#!/usr/bin/env python3

import argparse
import time
import os
import requests
import json
import pandas as pd
import datetime

# Parse command line arguments
parser = argparse.ArgumentParser(description='Collect Kepler metrics from Prometheus for scheduler comparison')
parser.add_argument('scheduler', help='Scheduler name (default or peaks)')
parser.add_argument('output_dir', help='Output directory for collected metrics')
parser.add_argument('duration', type=int, help='Test duration in seconds')
parser.add_argument('interval', type=int, help='Metrics collection interval in seconds')
parser.add_argument('prometheus_url', help='Prometheus server URL')
args = parser.parse_args()

# Configuration
SCHEDULER = args.scheduler
OUTPUT_DIR = args.output_dir
DURATION = args.duration
INTERVAL = args.interval
PROMETHEUS_URL = args.prometheus_url

# Create output directory if it doesn't exist
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize files
POD_COUNT_FILE = os.path.join(OUTPUT_DIR, "pod_count.csv")
NODE_CPU_FILE = os.path.join(OUTPUT_DIR, "node_cpu.csv")
ENERGY_DRAM_FILE = os.path.join(OUTPUT_DIR, "energy_dram.csv")
ENERGY_OTHER_FILE = os.path.join(OUTPUT_DIR, "energy_other.csv")
ENERGY_PACKAGE_FILE = os.path.join(OUTPUT_DIR, "energy_package.csv")
ENERGY_PLATFORM_FILE = os.path.join(OUTPUT_DIR, "energy_platform.csv")
ENERGY_TOTAL_FILE = os.path.join(OUTPUT_DIR, "energy_total.csv")

# Add headers to CSV files
with open(POD_COUNT_FILE, 'w') as f:
    f.write("timestamp,pod_count\n")
with open(NODE_CPU_FILE, 'w') as f:
    f.write("timestamp,node_name,cpu_usage_percent\n")
with open(ENERGY_DRAM_FILE, 'w') as f:
    f.write("timestamp,node_name,dram_joules\n")
with open(ENERGY_OTHER_FILE, 'w') as f:
    f.write("timestamp,node_name,other_joules\n")
with open(ENERGY_PACKAGE_FILE, 'w') as f:
    f.write("timestamp,node_name,package_joules\n")
with open(ENERGY_PLATFORM_FILE, 'w') as f:
    f.write("timestamp,node_name,platform_joules\n")
with open(ENERGY_TOTAL_FILE, 'w') as f:
    f.write("timestamp,total_joules\n")

print(f"Starting Prometheus metrics collection for {SCHEDULER} scheduler")
print(f"Collecting for {DURATION} seconds at {INTERVAL} second intervals")
print(f"Output directory: {OUTPUT_DIR}")
print(f"Prometheus URL: {PROMETHEUS_URL}")

# Calculate number of iterations
iterations = DURATION // INTERVAL

# Function to query Prometheus
def query_prometheus(query):
    endpoint = f"{PROMETHEUS_URL}/api/v1/query"
    response = requests.get(endpoint, params={'query': query})
    if response.status_code == 200:
        return response.json()['data']['result']
    else:
        print(f"Error querying Prometheus: {response.status_code}")
        return []

# Function to collect pod count using kubectl
def collect_pod_count():
    import subprocess
    timestamp = int(time.time())
    
    try:
        result = subprocess.run(
            ["kubectl", "get", "pods", "-l", f"app=cpu-stress,scheduler={SCHEDULER}", "--no-headers"],
            capture_output=True, text=True, check=True
        )
        count = len(result.stdout.strip().split('\n')) if result.stdout.strip() else 0
        
        with open(POD_COUNT_FILE, 'a') as f:
            f.write(f"{timestamp},{count}\n")
            
        return count
    except subprocess.CalledProcessError as e:
        print(f"Error collecting pod count: {e}")
        return 0

# Function to collect node CPU usage from Prometheus
def collect_node_cpu():
    timestamp = int(time.time())
    
    # Query CPU usage rate per node (using rate of node_cpu_seconds_total over 1m)
    query = 'sum by (instance) (rate(node_cpu_seconds_total{mode!="idle"}[1m])) / on(instance) group_left sum by (instance) (count without(mode, cpu) (node_cpu_seconds_total)) * 100'
    
    results = query_prometheus(query)
    
    with open(NODE_CPU_FILE, 'a') as f:
        for result in results:
            node_name = result['metric']['instance'].split(':')[0]
            cpu_percent = result['value'][1]
            f.write(f"{timestamp},{node_name},{cpu_percent}\n")

# Function to collect Kepler energy metrics from Prometheus
def collect_energy_metrics():
    timestamp = int(time.time())
    total_energy = 0
    
    # Collect DRAM energy
    query = 'kepler_node_dram_joules_total'
    results = query_prometheus(query)
    
    with open(ENERGY_DRAM_FILE, 'a') as f:
        for result in results:
            node_name = result['metric']['instance'].split(':')[0]
            joules = result['value'][1]
            f.write(f"{timestamp},{node_name},{joules}\n")
            total_energy += float(joules)
    
    # Collect OTHER energy
    query = 'kepler_node_other_joules_total'
    results = query_prometheus(query)
    
    with open(ENERGY_OTHER_FILE, 'a') as f:
        for result in results:
            node_name = result['metric']['instance'].split(':')[0]
            joules = result['value'][1]
            f.write(f"{timestamp},{node_name},{joules}\n")
            total_energy += float(joules)
    
    # Collect PACKAGE energy
    query = 'kepler_node_package_joules_total'
    results = query_prometheus(query)
    
    with open(ENERGY_PACKAGE_FILE, 'a') as f:
        for result in results:
            node_name = result['metric']['instance'].split(':')[0]
            joules = result['value'][1]
            f.write(f"{timestamp},{node_name},{joules}\n")
            total_energy += float(joules)
    
    # Collect PLATFORM energy
    query = 'kepler_node_platform_joules_total'
    results = query_prometheus(query)
    
    with open(ENERGY_PLATFORM_FILE, 'a') as f:
        for result in results:
            node_name = result['metric']['instance'].split(':')[0]
            joules = result['value'][1]
            f.write(f"{timestamp},{node_name},{joules}\n")
            total_energy += float(joules)
    
    # Record total energy
    with open(ENERGY_TOTAL_FILE, 'a') as f:
        f.write(f"{timestamp},{total_energy}\n")

# Main collection loop
for i in range(1, iterations + 1):
    print(f"Collecting metrics ({i}/{iterations})...")
    
    collect_pod_count()
    collect_node_cpu()
    collect_energy_metrics()
    
    # Sleep for the interval (unless it's the last iteration)
    if i < iterations:
        time.sleep(INTERVAL)

print(f"Metrics collection completed for {SCHEDULER} scheduler")
print(f"Results saved to {OUTPUT_DIR}")
