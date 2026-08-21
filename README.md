# Designtist Documentation Assistant PoC

This proof of concept answers questions about the Katana
`kod-proteindesign` Open OnDemand app and ProteinDJ3 from a local, approved
documentation corpus. It is retrieval-first and starts without an LLM
provider; an optional OpenAI-compatible endpoint can be configured through the
environment.

The index builder reads only the configured source paths:

- the user guide configured by `DESIGNTIST_USER_GUIDE`
- the approved `ood-proteindesign` README, form, and launch script
- the local ProteinDJ3 README and selected docs, with an optional deployed
  checkout configured by `DESIGNTIST_DEPLOYED_PROTEINDJ_ROOT`
- a local shallow checkout of the related `nf-binder-design` documentation when
  available through `DESIGNTIST_NF_BINDER_DESIGN_ROOT`
- a short research-context record for the ProteinDJ paper identified by DOI
  `10.1002/pro.70464`

On Katana, the default paths use the current user's home and scratch
directories. On another system, set `DESIGNTIST_USER_GUIDE`,
`DESIGNTIST_APP_ROOT`, `DESIGNTIST_PROTEINDJ_ROOT`, and
`DESIGNTIST_NF_BINDER_DESIGN_ROOT` before running `ingest.py`.

It does not ingest `.env` files, PDB/MSA/model files, logs, results, work
directories, or Git metadata. Generated data lives under `data/index/` and is
ignored by Git.

The ProteinDJ3 checkout covers the execution, modes, parameters, and
binder-design tutorial content. The upstream raw URLs with access-token query
strings are not stored; a local checkout is used instead. The related public
repository is named `nf-binder-design` (without
the trailing `3`) and is indexed only as general workflow guidance, not as
evidence that those workflows are exposed by kod-proteindesign.

## Local setup

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env with paths to the local documentation checkouts.
.venv/bin/python ingest.py
.venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 18501 --server.headless true
```

`.env` is loaded automatically from the project root and is ignored by Git.
Values already exported in the shell take precedence, so job launchers and
continuous-integration environments can configure the app without writing a
file.

The app binds to loopback only. On Katana, use an allocated interactive job
where site policy requires it, then tunnel port `18501` from a developer
laptop. The project does not commit credentials or cluster-specific secrets.
Chat history is persisted per browser URL under `data/chats/` and can be
cleared from the sidebar. Override that location with
`DESIGNTIST_CHAT_STORAGE_DIR` when needed.

The site-specific PBS modules and source revisions are intentionally supplied
by the local environment rather than recorded in this public PoC.

## Katana local model

Katana provides Ollama as an environment module. The launcher below requests
one GPU, 4 CPU cores, 32 GB RAM, and 12 hours, then starts a pre-pulled Ollama
model and Streamlit on the same compute node. It defaults to
`qwen2.5:7b-instruct` and stores model files under
`/srv/scratch/$USER/ollama/models`.

Because Katana's `safe_ollama` runs the service in a separate network namespace,
use it to pull the model in an interactive compute job, then use plain
`ollama serve` for the app service so Streamlit can reach it on loopback:

```bash
qsub -I -l select=1:ncpus=4:mem=32gb:ngpus=1 -l walltime=12:00:00
cd /path/to/designtist
bash scripts/pull_ollama_model_katana.sh
```

Leave that interactive job running and start the app there with:

```bash
bash scripts/run_local_assistant_katana.pbs
```

Or exit the interactive job after the model is downloaded and submit the app
launcher as a batch job:

Submit it from this project directory:

```bash
qsub scripts/run_local_assistant_katana.pbs
```

To choose another model already supported by the Ollama module/library:

```bash
qsub -v DESIGNTIST_MODEL=llama3.1:8b scripts/run_local_assistant_katana.pbs
```

Inspect the job with `qstat <job-id>`. PBS stdout may be delayed, so use the
shared connection helper while the job is running:

```bash
bash scripts/show_katana_connection.sh <job-id>
```

Run the printed tunnel from a laptop and open `http://127.0.0.1:18501`. The
app will show `Optional LLM provider configured` in the sidebar. Do not run
Ollama or Streamlit on a Katana login node. Stop the job with `qdel <job-id>`
when finished so the GPU is released.

For a short interactive experiment, request the same resources with
`qsub -I -l select=1:ncpus=4:mem=32gb:ngpus=1 -l walltime=12:00:00`, then run the
launcher commands manually after loading `ollama` and `netsandbox`.
