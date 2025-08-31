#!/bin/bash

# Enhanced PEAKS vs Default Scheduler Comparison Test
# This script implements phased load testing to compare PEAKS and default Kubernetes scheduler
# using Kepler metrics from Prometheus, with visualizations matching the reference slides

set -e

# Configuration
# TEST_DURATION=2400  # 40 minutes in seconds (can be adjusted)
# PHASE_DURATION=900  # 10 minutes per phase
# METRICS_INTERVAL=30  # Collect metrics every 30 seconds

TOTAL_MINUTES=5
PHASES=4
PHASE_DURATION=$(( (TOTAL_MINUTES*60) / PHASES ))   # 75 seconds per phase
TEST_DURATION=$(( PHASE_DURATION * PHASES ))        # 300 seconds total
METRICS_INTERVAL=10   


OUTPUT_DIR="./results"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
TEST_ID="enhanced-peaks-comparison-${TIMESTAMP}"
PROMETHEUS_URL=${1:-"http://localhost:32119"}

# Create output directory structure
mkdir -p "${OUTPUT_DIR}/${TEST_ID}"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/default"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/custom-scheduler"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/graphs"

echo "====================================================================="
echo "Enhanced PEAKS vs Default Scheduler Comparison Test"
echo "====================================================================="
echo "Test ID: ${TEST_ID}"
echo "Test duration: ${TEST_DURATION} seconds (40 minutes)"
echo "Phase duration: ${PHASE_DURATION} seconds (10 minutes per phase)"
echo "Metrics interval: ${METRICS_INTERVAL} seconds"
echo "Prometheus URL: ${PROMETHEUS_URL}"
echo "Results will be saved to: ${OUTPUT_DIR}/${TEST_ID}"
echo "====================================================================="

# Export variables for the metrics collection script
export PROMETHEUS_URL
export TEST_DURATION
export PHASE_DURATION
export METRICS_INTERVAL

# Function to run phased test for a specific scheduler
# run_phased_test() {
#     local scheduler=$1
#     local output_dir="${OUTPUT_DIR}/${TEST_ID}/${scheduler}"
#     local phase_file="${output_dir}/phase_markers.csv"
    
#     echo "====================================================================="
#     echo "Starting phased test for ${scheduler} scheduler"
#     echo "====================================================================="
    
#     # Create phase markers file
#     echo "timestamp,phase,description" > "${phase_file}"
    
#     # Apply deployment
#     echo "Applying ${scheduler} deployment..."
#     kubectl apply -f "${scheduler}-deployment.yaml"
    
#     # Start metrics collection in background
#     echo "Starting Prometheus metrics collection..."
#     python3 ./collect-enhanced-metrics.py "${scheduler}" "${output_dir}" "${TEST_DURATION}" "${METRICS_INTERVAL}" "${PROMETHEUS_URL}" &
#     local metrics_pid=$!
    
#     # Record start time
#     local start_time=$(date +%s)
#     echo "$(date +%s),1,Initial Deployment" >> "${phase_file}"
    
#     # Phase 1: Initial Deployment (0-10 minutes)
#     echo "Phase 1: Initial Deployment (0-10 minutes)"
#     echo "Applying HPA for ${scheduler}..."
#     kubectl apply -f "hpa-${scheduler}.yaml"
    
#     # Wait for deployment to be ready
#     kubectl rollout status deployment/${scheduler}-deployment --timeout=60s
    
#     # Wait for Phase 1 duration
#     echo "Running Phase 1 for ${PHASE_DURATION} seconds..."
#     sleep "${PHASE_DURATION}"
    
#     # Phase 2: First Scaling Event (10-20 minutes)
#     echo "$(date +%s),2,First Scaling Event" >> "${phase_file}"
#     echo "Phase 2: First Scaling Event (10-20 minutes)"
#     echo "Increasing load to trigger first scaling event..."
    
#     # Apply CPU stress to trigger HPA
#     # kubectl apply -f "cpu-stress-${scheduler}-phase2.yaml"  -- old line
#     kubectl delete -f "cpu-stress-${scheduler}-phase2.yaml" --ignore-not-found
#     kubectl apply -f "cpu-stress-${scheduler}-phase2.yaml"
    
#     # Wait for Phase 2 duration
#     echo "Running Phase 2 for ${PHASE_DURATION} seconds..."
#     sleep "${PHASE_DURATION}"
    
#     # Phase 3: Second Scaling Event (20-30 minutes)
#     echo "$(date +%s),3,Second Scaling Event" >> "${phase_file}"
#     echo "Phase 3: Second Scaling Event (20-30 minutes)"
#     echo "Increasing load to trigger second scaling event..."
    
#     # Apply increased CPU stress to trigger additional scaling
#     kubectl delete -f cpu-stress-${scheduler}-phase3.yaml --ignore-not-found
#     kubectl apply -f "cpu-stress-${scheduler}-phase3.yaml"
    
#     # Wait for Phase 3 duration
#     echo "Running Phase 3 for ${PHASE_DURATION} seconds..."
#     sleep "${PHASE_DURATION}"
    
#     # Phase 4: Maximum Load (30-40 minutes)
#     echo "$(date +%s),4,Maximum Load" >> "${phase_file}"
#     echo "Phase 4: Maximum Load (30-40 minutes)"
#     echo "Maintaining maximum load for steady-state analysis..."
    
#     # Apply maximum CPU stress
#     kubectl delete -f "cpu-stress-${scheduler}-phase4.yaml" --ignore-not-found
#     kubectl apply -f "cpu-stress-${scheduler}-phase4.yaml"
    
#     # Calculate remaining time to complete the full test duration
#     local elapsed=$(($(date +%s) - start_time))
#     local remaining=$((TEST_DURATION - elapsed))
    
#     if [ "${remaining}" -gt 0 ]; then
#         echo "Running Phase 4 for ${remaining} seconds..."
#         sleep "${remaining}"
#     fi
    
#     # Wait for metrics collection to complete
#     wait "${metrics_pid}" || {
#         echo "Warning: Metrics collection process exited with non-zero status"
#     }
    
#     # Clean up resources
#     echo "Cleaning up ${scheduler} resources..."
#     kubectl delete -f "cpu-stress-${scheduler}-phase4.yaml" --ignore-not-found
#     kubectl delete -f "cpu-stress-${scheduler}-phase3.yaml" --ignore-not-found
#     kubectl delete -f "cpu-stress-${scheduler}-phase2.yaml" --ignore-not-found
#     kubectl delete hpa "${scheduler}-hpa" --ignore-not-found
#     kubectl delete deployment "${scheduler}-deployment" --ignore-not-found
    
#     echo "Test for ${scheduler} scheduler completed"
#     echo "====================================================================="
# }

run_phased_test() {
    local scheduler="$1"
    local output_dir="${OUTPUT_DIR}/${TEST_ID}/${scheduler}"
    local phase_file="${output_dir}/phase_markers.csv"

    echo "====================================================================="
    echo "Starting phased test for ${scheduler} scheduler"
    echo "====================================================================="

    # Ensure per-scheduler output folder exists
    mkdir -p "${output_dir}"

    # Create phase markers file
    echo "timestamp,phase,description" > "${phase_file}"

    # Apply deployment
    echo "Applying ${scheduler} deployment..."
    kubectl apply -f "${scheduler}-deployment.yaml"

    # Start metrics collection in background
    echo "Starting Prometheus metrics collection..."
    python3 ./collect-enhanced-metrics.py "${scheduler}" "${output_dir}" "${TEST_DURATION}" "${METRICS_INTERVAL}" "${PROMETHEUS_URL}" &
    local metrics_pid=$!

    # Record start time
    local start_time
    start_time="$(date +%s)"
    echo "$(date +%s),1,Initial Deployment" >> "${phase_file}"

    # Phase 1: Initial Deployment
    echo "Phase 1: Initial Deployment (0-10 minutes)"
    echo "Applying HPA for ${scheduler}..."
    kubectl apply -f "hpa-${scheduler}.yaml"

    # Wait for deployment to be ready
    kubectl rollout status "deployment/${scheduler}-deployment" --timeout=60s

    # Wait for Phase 1 duration
    echo "Running Phase 1 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 2: First Scaling Event
    echo "$(date +%s),2,First Scaling Event" >> "${phase_file}"
    echo "Phase 2: First Scaling Event (10-20 minutes)"
    echo "Increasing load to trigger first scaling event..."
    # Delete-then-apply to avoid immutable Job template errors
    kubectl delete -f "cpu-stress-${scheduler}-phase2.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase2.yaml"

    echo "Running Phase 2 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 3: Second Scaling Event
    echo "$(date +%s),3,Second Scaling Event" >> "${phase_file}"
    echo "Phase 3: Second Scaling Event (20-30 minutes)"
    echo "Increasing load to trigger second scaling event..."
    kubectl delete -f "cpu-stress-${scheduler}-phase3.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase3.yaml"

    echo "Running Phase 3 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 4: Maximum Load
    echo "$(date +%s),4,Maximum Load" >> "${phase_file}"
    echo "Phase 4: Maximum Load (30-40 minutes)"
    echo "Maintaining maximum load for steady-state analysis..."
    kubectl delete -f "cpu-stress-${scheduler}-phase4.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase4.yaml"

    # Calculate remaining time to complete the full test duration
    local elapsed
    elapsed=$(( $(date +%s) - start_time ))
    local remaining=$(( TEST_DURATION - elapsed ))
    if [ "${remaining}" -gt 0 ]; then
        echo "Running Phase 4 for ${remaining} seconds..."
        sleep "${remaining}"
    else
        echo "Phase 4 duration already satisfied by earlier phases (remaining=${remaining})."
    fi

    # Wait for metrics collection to complete
    wait "${metrics_pid}" || {
        echo "Warning: Metrics collection process exited with non-zero status"
    }

    # Clean up resources
    echo "Cleaning up ${scheduler} resources..."
    kubectl delete -f "cpu-stress-${scheduler}-phase4.yaml" --ignore-not-found
    kubectl delete -f "cpu-stress-${scheduler}-phase3.yaml" --ignore-not-found
    kubectl delete -f "cpu-stress-${scheduler}-phase2.yaml" --ignore-not-found
    kubectl delete -f "hpa-${scheduler}.yaml" --ignore-not-found
    kubectl delete deployment "${scheduler}-deployment" --ignore-not-found

    echo "Test for ${scheduler} scheduler completed"
    echo "====================================================================="
}


# Run test for default scheduler
echo "Starting phased test sequence with DEFAULT scheduler..."
run_phased_test "default"

# Wait between tests to ensure cluster stabilizes
echo "Waiting 120 seconds between tests to stabilize cluster..."
sleep 120

# Run test for PEAKS scheduler
echo "Starting phased test sequence with PEAKS scheduler..."
run_phased_test "peaks"

echo "Generating comparison graphs and analysis..."
python3 ./analyze-enhanced-metrics.py "${OUTPUT_DIR}/${TEST_ID}"

echo "====================================================================="
echo "Test completed successfully!"
echo "Results and graphs available in ${OUTPUT_DIR}/${TEST_ID}/graphs"
echo "====================================================================="
