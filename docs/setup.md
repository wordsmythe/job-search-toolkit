# Setup Guide

## Prerequisites

- Python 3.9+
- pip

## Installation

```bash
git clone https://github.com/wordsmythe/job-search-toolkit.git
cd job-search-toolkit
pip install -r requirements.txt   # coming soon
```

## Configuration

Copy the example config and fill in your values:

```bash
cp config.example.py config.py
```

Edit `config.py` with your home location, compensation floor, and scoring
preferences. This file is gitignored — it will never be committed.

## Pipeline setup

Copy the pipeline templates into a `pipeline/` directory:

```bash
cp -r templates/pipeline pipeline
```

Edit `pipeline/tier1.md` to start tracking active applications.
Move closed roles to `pipeline/archive.md` as they resolve.

## Accomplishments database

Copy the accomplishments template:

```bash
cp templates/accomplishments/database.md accomplishments/database.md
```

Fill in your STAR stories by skill domain. This becomes the source of truth
for resume and cover letter generation.

## Scoring jobs

```bash
python scripts/job_scorer.py --help
```

See `scripts/job_scorer.py` for scoring criteria and how to extend them.

## Gmail integration (Claude Code only)

The `scan_job_alerts.py` script is designed to work with Claude Code's Gmail
MCP integration. Without it, you can still use the scorer manually by passing
job data directly. See the script header for details.
