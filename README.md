# testing-gpt5.4

This repository is a local experimentation workspace. The publishable source currently centers on:

- `project/` contains a Python IoT streaming pipeline simulator, anomaly detection code, storage/reporting helpers, SQL analysis, and tests.
- `Multi-Agent/project/` contains a small multi-agent PCB review framework with agents, orchestration code, reports, sample design data, and tests.

There is also local EdgeAI speech-command work in this workspace, but its checked-out dependencies, datasets, model artifacts, and build outputs are intentionally excluded from the public snapshot.

## What is intentionally not committed

Datasets, audio corpora, generated queues, metrics, DuckDB files, model preprocessing outputs, archives, virtual environments, and build caches are kept out of Git. The project expects these artifacts to be created or downloaded locally when needed.

The root `.gitignore` excludes `data/` directories and common audio/data formats such as `.wav`, `.parquet`, `.npz`, `.jsonl`, and `.duckdb`.

## Getting oriented

Start with the code in `project/pipeline/` if you are looking for the streaming pipeline implementation. The tests in `project/tests/` show the expected behavior for detection and pipeline flow.

Useful paths:

- `project/config/pipeline.yaml` - pipeline configuration
- `project/generator/simulator.py` - event generation
- `project/pipeline/main.py` - pipeline entry point
- `project/analysis/` - SQL and sample analysis outputs
- `Multi-Agent/project/agents/` - PCB review agents
- `Multi-Agent/project/framework/` - shared agent framework

## Local data

For speech-command experiments, place downloaded audio datasets under `EdgeAI/data/`. For the IoT pipeline, generated runtime state belongs under `project/data/`. These locations are ignored by Git so public pushes stay lightweight.

The local `EdgeAI/tflite-micro/` checkout is also ignored because it is an external repository. Add it back as a submodule or document a pinned upstream revision if the embedded inference work needs to be reproduced exactly.
