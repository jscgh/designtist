# Designtist Documentation Assistant PoC

This proof of concept answers questions about the Katana
`kod-proteindesign` Open OnDemand app and ProteinDJ3 from an online-first,
source-preserving documentation corpus. It is retrieval-first and starts
without an LLM provider; an optional OpenAI-compatible endpoint can be
configured through the environment.

The index builder reads pinned public sources from
`sources/public_sources.json`, then adds local sources when configured or
available:

- [ProteinDJ3](https://github.com/PapenfussLab/proteindj) README, modes,
  parameters, and metrics from the public GitHub repository
- [nf-binder-design](https://australian-protein-design-initiative.github.io/nf-binder-design/latest/)
  README, setup, and selected workflow documentation from its public
  documentation repository
- the user guide configured by `DESIGNTIST_USER_GUIDE` (local-only)
- the approved `ood-proteindesign` README, form, and launch script
- the local ProteinDJ3 README and selected docs, with an optional deployed
  checkout configured by `DESIGNTIST_DEPLOYED_PROTEINDJ_ROOT`
- a short research-context record for the ProteinDJ paper identified by DOI
  `10.1002/pro.70464`

Public sources are downloaded at index-build time into ignored
`data/sources/` and cited using their HTTPS URLs. On Katana, local optional
paths use the current user's home and scratch directories. To add app-specific
documentation on another system, set `DESIGNTIST_USER_GUIDE`,
`DESIGNTIST_APP_ROOT`, `DESIGNTIST_PROTEINDJ_ROOT`, and
`DESIGNTIST_NF_BINDER_DESIGN_ROOT` before running `ingest.py`.

It does not ingest `.env` files, PDB/MSA/model files, logs, results, work
directories, or Git metadata. Generated indexes, source caches, and chat
history live under `data/` and are ignored by Git.

The pinned public sources cover ProteinDJ3 execution, modes, parameters, and
binder-design tutorial content without storing access-token query strings. A
local checkout can extend that corpus with site-specific material. The related
public repository is named `nf-binder-design` (without the trailing `3`) and is
indexed only as general workflow guidance, not as evidence that those
workflows are exposed by kod-proteindesign.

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

Run the checks locally with:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python ingest.py
.venv/bin/python eval/evaluate.py
```

The evaluator checks source retrieval and configured expected terms. Questions
whose required local source is unavailable are reported as skipped rather than
silently counted as failures; the public baseline therefore reports its
available coverage honestly.

The app binds to loopback only. On Katana, use an allocated interactive job
where site policy requires it, then tunnel port `18501` from a developer
laptop. The project does not commit credentials or cluster-specific secrets.
Chat history is persisted per browser URL under `data/chats/` and can be
cleared from the sidebar. Override that location with
`DESIGNTIST_CHAT_STORAGE_DIR` when needed.

The site-specific PBS modules and source revisions are intentionally supplied
by the local environment rather than recorded in this public PoC.

See [the architecture and PoC boundaries](docs/ARCHITECTURE.md) and [the
security and privacy notes](docs/SECURITY.md) before exposing the app beyond a
single-user loopback or SSH-tunnelled session. Some upstream protein-design
dependencies have separate licensing restrictions; this repository does not
download models or run design workflows.

## Licence

The original code and documentation in this repository are released under the
MIT Licence. See [LICENSE](LICENSE). Upstream software, documentation, and
runtime dependencies retain their own terms.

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
