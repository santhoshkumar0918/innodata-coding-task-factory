# Innodata Coding Task Factory (Track 1)

Automated task-factory pipeline that reads a pinned local clone of `pallets/click` and produces 5 distinct, substantively different new-feature task packages in **Harbor 0.25.x** format, validated via Harbor `nop` (reward `0.0`) and `oracle` (reward `1.0`) runs inside Docker.

See [ARCHITECTURE.md](ARCHITECTURE.md) for a teammate-friendly explanation and Mermaid diagrams of the full system.

## Prerequisites

- Python 3.11+
- Git
- Docker (running daemon; `linux/amd64` tested for submission)
- `uv` or `pip`

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Verify Harbor:

```bash
harbor --version
```

## Usage

```bash
factory --help
```

*(Pipeline stages and full run commands will be documented here as each phase is implemented.)*
