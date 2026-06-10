#!/usr/bin/env bash
set -e
for m in qwen2.5:7b-instruct mistral:7b-instruct-v0.3 llama3.1:8b-instruct; do
  echo "Pulling $m ..."
  ollama pull "$m"
done
echo "Done. Embeddings (BGE/E5) load via sentence-transformers on first API call."
