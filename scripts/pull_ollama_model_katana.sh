#!/usr/bin/env bash
# Pull a model through Katana's safe Ollama network wrapper.
# Run this inside an interactive qsub -I compute-node session.

set -euo pipefail

if [[ -z "${PBS_JOBID:-}" ]]; then
  echo "ERROR: run this script inside a qsub -I job on a compute node." >&2
  exit 1
fi

model="${DESIGNTIST_MODEL:-qwen2.5:7b-instruct}"
ollama_module="${DESIGNTIST_OLLAMA_MODULE:-ollama}"
netsandbox_module="${DESIGNTIST_NETSANDBOX_MODULE:-netsandbox}"
export OLLAMA_MODELS="${OLLAMA_MODELS:-/srv/scratch/${USER}/ollama/models}"

module load "${ollama_module}"
module load "${netsandbox_module}"
mkdir -p "${OLLAMA_MODELS}"

{
  printf 'for attempt in $(seq 1 60); do\n'
  printf '  if ollama list >/dev/null 2>&1; then break; fi\n'
  printf '  if [ "${attempt}" = 60 ]; then echo "Ollama did not become ready" >&2; exit 1; fi\n'
  printf '  sleep 1\n'
  printf 'done\n'
  printf 'ollama pull %q\nexit\n' "${model}"
} | safe_ollama
echo "Model '${model}' is available under ${OLLAMA_MODELS}."
