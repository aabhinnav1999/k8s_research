# Enhanced PEAKS vs Default Scheduler Comparison Suite

## Design Document

This document outlines the design for an enhanced benchmarking and visualization suite that compares the PEAKS scheduler with the default Kubernetes scheduler, focusing on energy efficiency and pod distribution.

## 1. Overview

The enhanced suite will implement two key use cases as shown in the reference slides:

1. **Use Case 1: Deployment of a Pod (via kube-scheduler)**
   - Compare pod placement on energy-efficient vs. less efficient nodes
   - Measure energy consumption differences between schedulers
   - Run for extended duration (30-40 minutes) to observe steady-state behavior

2. **Use Case 2: Scaling of Pods (via HPA)**
   - Compare pod distribution patterns between schedulers during scaling events
   - Measure energy impact as pods scale up in response to load
   - Demonstrate PEAKS packing vs. default spreading behavior

## 2. Components

### 2.1 Script Components

1. **Main Orchestration Script** (`run-enhanced-peaks-comparison.sh`)
   - Controls the entire test workflow
   - Implements phased load testing
   - Manages test duration and metrics collection intervals
   - Handles cleanup and resource management

2. **Metrics Collection Script** (`collect-enhanced-metrics.py`)
   - Collects Kepler energy metrics from Prometheus
   - Gathers pod distribution and node utilization data
   - Supports extended test durations
   - Records phase markers for visualization

3. **Analysis and Visualization Script** (`analyze-enhanced-metrics.py`)
   - Processes collected metrics
   - Generates visualizations matching the reference slides
   - Calculates energy savings statistics
   - Produces detailed comparison reports

### 2.2 Kubernetes Manifests

1. **Deployment Manifests**
   - `peaks-deployment.yaml` - Enhanced with resource limits and annotations
   - `default-deployment.yaml` - Matching configuration for fair comparison

2. **HPA Configurations**
   - `hpa-peaks.yaml` - Configured for multi-phase scaling
   - `hpa-default.yaml` - Matching configuration for fair comparison

3. **Load Generation**
   - `cpu-stress-job.yaml` - Configurable CPU stress generator
   - `load-phases.yaml` - Phase-specific load parameters

## 3. Test Methodology

### 3.1 Phased Load Testing

The enhanced suite will implement a phased approach to load testing:

1. **Phase 1: Initial Deployment (0-10 minutes)**
   - Deploy base pods with minimal load
   - Establish baseline energy consumption
   - Record initial pod placement decisions

2. **Phase 2: First Scaling Event (10-20 minutes)**
   - Increase CPU load to trigger first HPA scaling
   - Observe pod distribution differences
   - Measure energy impact of first scale-out

3. **Phase 3: Second Scaling Event (20-30 minutes)**
   - Further increase CPU load to trigger second HPA scaling
   - Observe continued pod distribution patterns
   - Measure energy impact of additional scale-out

4. **Phase 4: Maximum Load (30-40 minutes)**
   - Maintain maximum load to observe steady-state behavior
   - Calculate final energy savings
   - Analyze long-term efficiency differences

### 3.2 Metrics Collection

The enhanced metrics collection will include:

1. **Energy Metrics**
   - `kepler_node_dram_joules_total`
   - `kepler_node_other_joules_total`
   - `kepler_node_package_joules_total`
   - `kepler_node_platform_joules_total`

2. **Utilization Metrics**
   - `node_cpu_seconds_total`
   - Pod count per node
   - CPU utilization per node

3. **Phase Markers**
   - Timestamps for phase transitions
   - Load level indicators
   - Scaling event markers

## 4. Visualization Outputs

The enhanced visualization will produce graphs matching the reference slides:

### 4.1 Use Case 1: Deployment Graphs

1. **Pod Placement Graph**
   - Left: Pod running on less energy-efficient node (default scheduling)
   - Middle: Pod running on more energy-efficient node (PEAKS scheduling)
   - Right: Aggregate cluster energy over time

2. **Energy Savings Summary**
   - Percentage savings calculation
   - Node utilization statistics
   - Duration-based analysis

### 4.2 Use Case 2: Scaling Graphs

1. **Pod Distribution Graph**
   - Left: Default scheduler spreading pods across nodes
   - Middle: PEAKS scheduler packing pods on efficient nodes
   - Right: Aggregate energy comparison with highlighted savings

2. **Scaling Behavior Analysis**
   - Energy savings at different scale levels
   - Efficiency impact of node selection
   - Correlation between utilization and energy consumption

## 5. Implementation Plan

1. Create base script structure and directory organization
2. Implement phased load testing in the main orchestration script
3. Enhance metrics collection to support phases and extended duration
4. Develop visualization code to match reference slide outputs
5. Create Kubernetes manifests with appropriate configurations
6. Add documentation and usage instructions
7. Test and validate the complete workflow

## 6. Dependencies

- Kubernetes cluster with both schedulers available
- Kepler metrics exporter properly configured
- Prometheus server collecting metrics
- Python with pandas, matplotlib, numpy, and requests libraries
