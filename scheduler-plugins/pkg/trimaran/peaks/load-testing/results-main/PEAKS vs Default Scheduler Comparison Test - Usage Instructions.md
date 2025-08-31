# PEAKS vs Default Scheduler Comparison Test - Usage Instructions

This package contains scripts and manifests to run a 20-minute comparison test between the default Kubernetes scheduler and the PEAKS scheduler, focusing on pod distribution and energy efficiency using real Kepler metrics from Prometheus.

## Overview

These scripts implement the official PEAKS comparison methodology as documented in the PEAKS repository and power saving notebook. The comparison:

1. Runs identical workloads with both schedulers
2. Collects real Kepler energy metrics from Prometheus
3. Processes and analyzes the data following the official PEAKS methodology
4. Generates comparison graphs and calculates energy savings

## Prerequisites

1. A Kubernetes cluster with both the default scheduler and PEAKS scheduler configured
2. Kepler metrics exporter installed and configured on your cluster
3. Prometheus server collecting Kepler metrics
4. `kubectl` configured to access your cluster
5. Python 3 with pandas, matplotlib, numpy, and requests libraries installed

## Files Included

### Kubernetes Manifests
- `peaks-deployment.yaml` - Deployment manifest for the PEAKS scheduler test
- `default-deployment.yaml` - Deployment manifest for the default scheduler test
- `hpa-peaks.yaml` - HPA configuration for the PEAKS deployment
- `hpa-default.yaml` - HPA configuration for the default deployment

### Scripts
- `run-peaks-comparison.sh` - Main script to run the full 20-minute comparison test
- `collect-kepler-metrics.py` - Python script to collect Kepler metrics from Prometheus
- `analyze-kepler-metrics.py` - Python script to analyze data and generate comparison graphs
- `peaks_comparison_methods.md` - Summary of the official PEAKS comparison methodology

## Running the Test

1. Ensure your PEAKS scheduler is properly configured with your node power model
2. Make all scripts executable:
   ```
   chmod +x run-peaks-comparison.sh collect-kepler-metrics.py analyze-kepler-metrics.py
   ```

3. Run the test with your Prometheus server URL:
   ```
   ./run-peaks-comparison.sh http://your-prometheus-server:9090
   ```

4. Results will be saved in the `./results/[timestamp]` directory:
   - CSV data files in `./results/[timestamp]/default/` and `./results/[timestamp]/peaks/`
   - Comparison graphs in `./results/[timestamp]/graphs/`
   - Energy savings summary in `./results/[timestamp]/graphs/energy_savings_summary.txt`

## Understanding the Results

The test will generate six main graphs:

1. **Pod Count Comparison** - Shows how pods scale over time with both schedulers
2. **Default Node CPU Usage** - Shows CPU usage across nodes with the default scheduler
3. **PEAKS Node CPU Usage** - Shows CPU usage across nodes with the PEAKS scheduler
4. **Energy Usage Comparison** - Compares cumulative energy usage between schedulers
5. **Energy Rate Comparison** - Compares energy usage rate over time
6. **Energy Breakdown Comparison** - Shows detailed breakdown of energy usage by component

The energy savings summary will show the percentage of energy saved by using the PEAKS scheduler compared to the default scheduler, based on actual Kepler measurements.

## Customizing the Test

- To change the test duration, modify the `TEST_DURATION` variable in `run-peaks-comparison.sh`
- To adjust metrics collection frequency, modify the `METRICS_INTERVAL` variable
- To customize workload characteristics, modify the deployment YAML files

## Troubleshooting

- If Prometheus queries fail, check that your Prometheus URL is correct and accessible
- Ensure that Kepler is properly installed and reporting metrics to Prometheus
- If deployments fail to scale, verify that your HPA configuration is correct
- Check that Python dependencies are installed: `pip install pandas matplotlib numpy requests`

For any issues, check the error messages and verify your Kubernetes cluster and Prometheus configuration.
