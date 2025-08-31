#!/bin/bash

# PEAKS vs Default Scheduler Comparison Test
# This script automates the comparison between PEAKS and default Kubernetes scheduler
# using Kepler metrics from Prometheus, following the official PEAKS methodology

set -e

# Configuration
TEST_DURATION=2400  # 20 minutes in seconds
METRICS_INTERVAL=30  # Collect metrics every 10 seconds
OUTPUT_DIR="./results"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
TEST_ID="20250707_004527"
PROMETHEUS_URL=${1:-"http://localhost:32119"}

# Create output directory
mkdir -p "${OUTPUT_DIR}/${TEST_ID}"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/default"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/custom-scheduler"

echo "====================================================================="
echo "PEAKS vs Default Scheduler Comparison Test"
echo "====================================================================="
echo "Test ID: ${TEST_ID}"
echo "Test duration: ${TEST_DURATION} seconds (20 minutes)"
echo "Metrics interval: ${METRICS_INTERVAL} seconds"
echo "Prometheus URL: ${PROMETHEUS_URL}"
echo "Results will be saved to: ${OUTPUT_DIR}/${TEST_ID}"
echo "====================================================================="

# Export Prometheus URL for the metrics collection script
export PROMETHEUS_URL

# Function to run test for a specific scheduler
run_test() {
    local scheduler=$1
    local output_dir="${OUTPUT_DIR}/${TEST_ID}/${scheduler}"
    
    echo "====================================================================="
    echo "Starting test for ${scheduler} scheduler"
    echo "====================================================================="
    
    # Apply deployment and HPA
    echo "Applying ${scheduler} deployment..."
    kubectl apply -f "${scheduler}-deployment.yaml"
    
    echo "Applying HPA for ${scheduler}..."
    kubectl apply -f "hpa-${scheduler}.yaml"
    
    # Wait for deployment to be ready
    echo "Waiting for deployment to be ready..."
    kubectl rollout status deployment/${scheduler}-deployment --timeout=60s
    
    # Start metrics collection in background
    echo "Starting Prometheus metrics collection..."
    python3 collect-kepler-metrics.py "${scheduler}" "${output_dir}" "${TEST_DURATION}" "${METRICS_INTERVAL}" "${PROMETHEUS_URL}" &
    local metrics_pid=$!
    
    # Wait for test duration
    echo "Test running for ${TEST_DURATION} seconds..."
    sleep "${TEST_DURATION}"
    
    # Wait for metrics collection to complete
    wait "${metrics_pid}" || {
        echo "Warning: Metrics collection process exited with non-zero status"
    }
    
    # Clean up resources
    echo "Cleaning up ${scheduler} resources..."
    kubectl delete hpa "${scheduler}-hpa" --ignore-not-found
    kubectl delete deployment "${scheduler}-deployment" --ignore-not-found
    
    echo "Test for ${scheduler} scheduler completed"
    echo "====================================================================="
}

# Run test for default scheduler
echo "Starting test sequence with DEFAULT scheduler..."
run_test "default"

# Wait between tests to ensure cluster stabilizes
echo "Waiting 60 seconds between tests to stabilize cluster..."
sleep 60

# Run test for PEAKS scheduler
echo "Starting test sequence with PEAKS scheduler..."
run_test "peaks"

# Generate comparison graphs and analysis
echo "Generating comparison graphs and analysis..."
./analyze-kepler-metrics.py "${OUTPUT_DIR}/${TEST_ID}"

echo "====================================================================="
echo "Test completed successfully!"
echo "Results and graphs available in ${OUTPUT_DIR}/${TEST_ID}"
echo "====================================================================="
