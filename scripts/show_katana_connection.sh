#!/usr/bin/env bash
# Show the connection details for a running PBS assistant job.

set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <job-id>" >&2
  exit 2
fi

job_id="$1"
connection_file="${DESIGNTIST_CONNECTION_FILE:-./designtist.${job_id}.connection}"
if [[ -f "${connection_file}" ]]; then
  cat "${connection_file}"
  exit 0
fi

exec_host="$(qstat -f "${job_id}" 2>/dev/null | awk -F= '$1 ~ /^[[:space:]]*exec_host[[:space:]]*$/ {gsub(/[[:space:]]/, "", $2); print $2; exit}')"
if [[ -z "${exec_host}" ]]; then
  echo "Job ${job_id} is queued or no longer running; connection file not found at ${connection_file}." >&2
  exit 1
fi

node="${exec_host%%/*}"
port="${DESIGNTIST_PORT:-18501}"
printf 'job_id=%s\nhostname=%s\nport=%s\ntunnel=ssh -J <user>@katana.restech.unsw.edu.au -N -L %s:127.0.0.1:%s <user>@%s\n' \
  "${job_id}" "${node}" "${port}" "${port}" "${port}" "${node}"
