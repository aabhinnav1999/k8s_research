#!/bin/bash

# Enhanced PEAKS vs Default Scheduler Comparison Test
# Implements phased load testing for Default vs Custom scheduler (PEAKS)

set -e

# -------- Config (5-minute run by default) --------
TOTAL_MINUTES=${TOTAL_MINUTES:-5}
PHASES=4
PHASE_DURATION=$(( (TOTAL_MINUTES*60) / PHASES ))   # e.g., 75s
TEST_DURATION=$(( PHASE_DURATION * PHASES ))        # e.g., 300s total
METRICS_INTERVAL=${METRICS_INTERVAL:-10}
STABILIZE_SLEEP=${STABILIZE_SLEEP:-120}

OUTPUT_DIR="./results"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
TEST_ID="enhanced-peaks-comparison-${TIMESTAMP}"
PROMETHEUS_URL=${1:-"http://localhost:32119"}

# Create base output directory; per-scheduler subfolders created by the runner
mkdir -p "${OUTPUT_DIR}/${TEST_ID}"
mkdir -p "${OUTPUT_DIR}/${TEST_ID}/graphs"

echo "====================================================================="
echo "Enhanced PEAKS vs Default Scheduler Comparison Test"
echo "====================================================================="
echo "Test ID: ${TEST_ID}"
echo "Test duration: ${TEST_DURATION} seconds (~$((TEST_DURATION/60)) minutes)"
echo "Phase duration: ${PHASE_DURATION} seconds (~$((PHASE_DURATION/60)) minutes per phase)"
echo "Metrics interval: ${METRICS_INTERVAL} seconds"
echo "Prometheus URL: ${PROMETHEUS_URL}"
echo "Results will be saved to: ${OUTPUT_DIR}/${TEST_ID}"
echo "====================================================================="

# Export variables for the metrics collection script
export PROMETHEUS_URL
export TEST_DURATION
export PHASE_DURATION
export METRICS_INTERVAL

# ------------- Runner -------------
# Args:
#   $1 = scheduler key used in YAML names ("default" | "peaks")
#   $2 = output label for folder name ("default" | "custom-scheduler")
run_phased_test() {
    local scheduler="$1"
    local out_label="${2:-$1}"
    local output_dir="${OUTPUT_DIR}/${TEST_ID}/${out_label}"
    local phase_file="${output_dir}/phase_markers.csv"

    echo "====================================================================="
    echo "Starting phased test for ${scheduler} scheduler (output -> ${out_label}/)"
    echo "====================================================================="

    mkdir -p "${output_dir}"

    # Create phase markers file immediately so analyzer always finds it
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
    echo "Phase 1: Initial Deployment (~$((PHASE_DURATION/60)) min)"
    echo "Applying HPA for ${scheduler}..."
    kubectl apply -f "hpa-${scheduler}.yaml"

    # Wait for deployment to be ready
    kubectl rollout status "deployment/${scheduler}-deployment" --timeout=60s || true

    # Wait for Phase 1 duration
    echo "Running Phase 1 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 2: First Scaling Event
    echo "$(date +%s),2,First Scaling Event" >> "${phase_file}"
    echo "Phase 2: First Scaling Event (~$((PHASE_DURATION/60)) min)"
    echo "Increasing load to trigger first scaling event..."
    kubectl delete -f "cpu-stress-${scheduler}-phase2.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase2.yaml"

    echo "Running Phase 2 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 3: Second Scaling Event
    echo "$(date +%s),3,Second Scaling Event" >> "${phase_file}"
    echo "Phase 3: Second Scaling Event (~$((PHASE_DURATION/60)) min)"
    echo "Increasing load to trigger second scaling event..."
    kubectl delete -f "cpu-stress-${scheduler}-phase3.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase3.yaml"

    echo "Running Phase 3 for ${PHASE_DURATION} seconds..."
    sleep "${PHASE_DURATION}"

    # Phase 4: Maximum Load
    echo "$(date +%s),4,Maximum Load" >> "${phase_file}"
    echo "Phase 4: Maximum Load (~$((PHASE_DURATION/60)) min)"
    echo "Maintaining maximum load for steady-state analysis..."
    kubectl delete -f "cpu-stress-${scheduler}-phase4.yaml" --ignore-not-found
    kubectl apply  -f "cpu-stress-${scheduler}-phase4.yaml"

    # Calculate remaining time to complete the full test duration
    local elapsed remaining
    elapsed=$(( $(date +%s) - start_time ))
    remaining=$(( TEST_DURATION - elapsed ))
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

# Run test for default scheduler -> saves under default/
echo "Starting phased test sequence with DEFAULT scheduler..."
run_phased_test "default" "default"

# Wait between tests to ensure cluster stabilizes
echo "Waiting ${STABILIZE_SLEEP} seconds between tests to stabilize cluster..."
sleep "${STABILIZE_SLEEP}"

# Run test for PEAKS scheduler -> saves under custom-scheduler/
echo "Starting phased test sequence with PEAKS scheduler..."
run_phased_test "peaks" "custom-scheduler"

echo "Generating comparison graphs and analysis..."
python3 ./analyze-enhanced-metrics.py "${OUTPUT_DIR}/${TEST_ID}"

echo "====================================================================="
echo "Test completed successfully!"
echo "Results and graphs available in ${OUTPUT_DIR}/${TEST_ID}/graphs"
echo "====================================================================="
