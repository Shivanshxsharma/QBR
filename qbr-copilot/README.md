# QBR Copilot

An AI agent that automates a business analyst's quarterly review workflow. It takes a natural-language business question about a sales dataset, runs the analysis, evaluates significance, and produces a narrative summary with an action recommendation.

## Architecture

This project uses a 5-agent ADK Workflow graph in a sequential pipeline:
1. **Query Agent**: Converts natural language to structured queries and executes them.
2. **Analysis Agent**: Computes deltas/trends and flags changes crossing materiality thresholds.
3. **Significance Agent**: Ranks findings by business impact and identifies root causes.
4. **Narrative Agent**: Drafts a plain-language summary with an action recommendation.
5. **Validator Agent**: Verifies narrative claims against computed data as a safety guardrail.

![Architecture Diagram](architecture_diagram_placeholder.png)

## Setup

1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your API keys.
4. Place your dataset CSV in the `data/` directory.

## Running the Copilot

To execute the workflow:
```bash
adk run main.py
```
