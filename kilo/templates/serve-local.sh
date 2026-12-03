#!/usr/bin/env bash
# Запускать вручную после активации окружения с vLLM.
vllm serve Qwen/Qwen2.5-Coder-0.5B-Instruct \
    --host 127.0.0.1 \
    --port 8000 \
    --dtype bfloat16 \
    --max-model-len 32768 \
    --max-num-batched-tokens 1024 \
    --max-num-seqs 1 \
    --gpu-memory-utilization 0.65 \
    --enforce-eager \
    --attention-backend TRITON_ATTN \
    --enable-auto-tool-choice \
    --tool-call-parser hermes \
    --served-model-name qwen-coder
