# Enhanced PEAKS vs Default Scheduler Comparison Suite

This package contains a comprehensive set of scripts and manifests for comparing the PEAKS scheduler with the default Kubernetes scheduler, focusing on energy efficiency and pod distribution. The suite implements phased load testing and produces visualizations matching the reference slides.

## Overview

The enhanced benchmarking suite implements two key use cases:

1. **Use Case 1: Deployment of a Pod (via kube-scheduler)**
   - Compare pod placement on energy-efficient vs. less efficient nodes
   - Measure energy consumption differences between schedulers

2. **Use Case 2: Scaling of Pods (via HPA)**
   - Compare pod distribution patterns during scaling events
   - Demonstrate PEAKS packing vs. default spreading behavior

## Prerequisites

1. A Kubernetes cluster with both the default scheduler and PEAKS scheduler configured
2. Kepler metrics exporter installed and configured on your cluster
3. Prometheus server collecting Kepler metrics
4. `kubectl` configured to access your cluster
5. Python 3 with pandas, matplotlib, numpy, and requests libraries installed

## Files Included

### Main Scripts
- `run-enhanced-peaks-comparison.sh` - Main orchestration script for phased load testing
- `collect-enhanced-metrics.py` - Python script to collect Kepler metrics from Prometheus
- `analyze-enhanced-metrics.py` - Python script to analyze data and generate comparison graphs

### Kubernetes Manifests
- `peaks-deployment.yaml` - Deployment manifest for the PEAKS scheduler test
- `default-deployment.yaml` - Deployment manifest for the default scheduler test
- `hpa-peaks.yaml` - HPA configuration for the PEAKS deployment
- `hpa-default.yaml` - HPA configuration for the default deployment
- `cpu-stress-default-phase2.yaml` - Phase 2 load generator for default scheduler
- `cpu-stress-default-phase3.yaml` - Phase 3 load generator for default scheduler
- `cpu-stress-default-phase4.yaml` - Phase 4 load generator for default scheduler
- `cpu-stress-peaks-phase2.yaml` - Phase 2 load generator for PEAKS scheduler
- `cpu-stress-peaks-phase3.yaml` - Phase 3 load generator for PEAKS scheduler
- `cpu-stress-peaks-phase4.yaml` - Phase 4 load generator for PEAKS scheduler

### Documentation
- `design_document.md` - Detailed design documentation for the benchmarking suite
- `README.md` - This file with usage instructions

## Running the Test

1. Ensure your PEAKS scheduler is properly configured with your node power model
2. Make all scripts executable:
   ```
   chmod +x run-enhanced-peaks-comparison.sh collect-enhanced-metrics.py analyze-enhanced-metrics.py
   ```

3. Run the test with your Prometheus server URL:
   ```
   ./run-enhanced-peaks-comparison.sh http://your-prometheus-server:9090
   ```

4. Results will be saved in the `./results/[timestamp]` directory:
   - CSV data files in `./results/[timestamp]/default/` and `./results/[timestamp]/peaks/`
   - Comparison graphs in `./results/[timestamp]/graphs/`
   - Energy savings summary in `./results/[timestamp]/graphs/energy_savings_summary.txt`

## Phased Load Testing

The enhanced suite implements a phased approach to load testing:

1. **Phase 1: Initial Deployment (0-10 minutes)**
   - Deploy base pods with minimal load
   - Establish baseline energy consumption

2. **Phase 2: First Scaling Event (10-20 minutes)**
   - Increase CPU load to trigger first HPA scaling
   - Observe pod distribution differences

3. **Phase 3: Second Scaling Event (20-30 minutes)**
   - Further increase CPU load to trigger second HPA scaling
   - Observe continued pod distribution patterns

4. **Phase 4: Maximum Load (30-40 minutes)**
   - Maintain maximum load to observe steady-state behavior
   - Calculate final energy savings

## Understanding the Results

The test will generate several key visualizations:

1. **Use Case 1: Deployment Comparison**
   - Left: Pod running on less energy-efficient node (default scheduling)
   - Middle: Pod running on more energy-efficient node (PEAKS scheduling)
   - Right: Aggregate cluster energy over time

2. **Use Case 2: Scaling Comparison**
   - Left: Default scheduler spreading pods across nodes
   - Middle: PEAKS scheduler packing pods on efficient nodes
   - Right: Aggregate energy comparison with highlighted savings

3. **Energy Breakdown Comparison**
   - Detailed breakdown of energy usage by component for both schedulers

The energy savings summary will show the percentage of energy saved by using the PEAKS scheduler compared to the default scheduler, based on actual Kepler measurements.

## Customizing the Test

- To change the test duration, modify the `TEST_DURATION` variable in `run-enhanced-peaks-comparison.sh`
- To adjust phase duration, modify the `PHASE_DURATION` variable
- To change metrics collection frequency, modify the `METRICS_INTERVAL` variable
- To adjust the analysis window for energy savings calculation, provide it as a second parameter to `analyze-enhanced-metrics.py`

## Troubleshooting

- If Prometheus queries fail, check that your Prometheus URL is correct and accessible
- Ensure that Kepler is properly installed and reporting metrics to Prometheus
- If deployments fail to scale, verify that your HPA configuration is correct
- Check that Python dependencies are installed: `pip install pandas matplotlib numpy requests`

For any issues, check the error messages and verify your Kubernetes cluster and Prometheus configuration.
