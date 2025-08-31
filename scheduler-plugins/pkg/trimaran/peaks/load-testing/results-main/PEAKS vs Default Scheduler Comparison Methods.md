# PEAKS vs Default Scheduler Comparison Methods

Based on the official PEAKS repository and power saving notebook, here's a summary of the recommended methods for comparing PEAKS vs default scheduler:

## 1. Data Collection Approach

The PEAKS comparison uses real Kepler metrics from Prometheus, specifically:
- `kepler_node_dram_joules_total` - DRAM energy consumption
- `kepler_node_other_joules_total` - Other components energy consumption
- `kepler_node_package_joules_total` - CPU package energy consumption
- `kepler_node_platform_joules_total` - Platform energy consumption
- `node_cpu_seconds_total` - CPU utilization metrics

## 2. Test Methodology

The recommended test methodology involves:
1. Running the same workload twice - once with default scheduler, once with PEAKS
2. Collecting metrics at regular intervals (typically 10 seconds)
3. Running each test for a sufficient duration (15-20 minutes) to observe scaling behavior
4. Using HPA (Horizontal Pod Autoscaler) to trigger automatic scaling based on CPU utilization

## 3. Data Processing Steps

The notebook demonstrates these key data processing steps:
1. Load raw metrics from Prometheus/CSV files
2. Convert timestamps to datetime format
3. Group metrics by node instance
4. Calculate aggregated energy usage across components
5. Filter data for specific time ranges of interest
6. Reset indices for proper plotting

## 4. Visualization Approach

The recommended visualizations include:
1. Pod count over time for both schedulers
2. Node CPU usage distribution for each scheduler
3. Total energy usage comparison between schedulers
4. Energy breakdown by component (DRAM, package, platform, other)

## 5. Energy Savings Calculation

Energy savings are calculated by:
1. Taking the average energy usage from the last portion of the test (e.g., last 5 minutes)
2. Comparing total energy consumption between default and PEAKS scheduler
3. Calculating percentage savings: ((default_energy - peaks_energy) / default_energy) * 100

## 6. Test Environment Requirements

For accurate comparison:
1. Kubernetes cluster with both schedulers available
2. Kepler metrics exporter properly configured
3. Prometheus server collecting the metrics
4. Identical workload definitions for both test runs
5. Sufficient cluster resources to allow for pod scaling
