#!/bin/bash
# Times the two language models on the AXON. Run from this folder:  bash run_on_axon.sh
cd "$(dirname "$0")" || exit 1
OUT=axon_result.txt

{
  echo "== board"; date; uname -a; free -h
  echo "== NPU driver (the published test used 0.9.8)"
  cat /sys/module/rknpu/version 2>/dev/null \
    || sudo cat /sys/kernel/debug/rknpu/version 2>/dev/null \
    || echo "NPU driver version not found"
} 2>&1 | tee "$OUT"

if ! command -v cmake >/dev/null || ! command -v g++ >/dev/null; then
  echo "cmake or g++ is missing. With internet, run:  sudo apt install -y cmake g++   then run this again." | tee -a "$OUT"
  exit 1
fi

echo "== building" | tee -a "$OUT"
{ cmake -S sdk/examples/rkllm_api_demo/deploy -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build; } 2>&1 | tee -a "$OUT"
if [ ! -x build/llm_demo ]; then
  echo "Build failed. Send axon_result.txt to Claude." | tee -a "$OUT"
  exit 1
fi

export LD_LIBRARY_PATH="$PWD/sdk/rkllm-runtime/Linux/librkllm_api/aarch64"
export RKLLM_LOG_LEVEL=1   # prints the timing table after every answer

for model in models/*.rkllm; do
  [ -f "$model" ] || { echo "No model files in the models folder." | tee -a "$OUT"; exit 1; }
  echo "===== $model" | tee -a "$OUT"
  { tr -d '\r' < prompts.txt; echo exit; } | timeout 600 ./build/llm_demo "$model" 128 2048 2>&1 | tee -a "$OUT"
  echo "exit code ${PIPESTATUS[1]}" | tee -a "$OUT"
  free -h | tee -a "$OUT"
done

echo
echo "Done. Send the file $PWD/axon_result.txt to Claude."
