# Technical Documentation (Draft)

*This document will be expanded as the pipeline is built and validated for final submission.*

## 1. Architecture Overview
- **Target Repository:** `pallets/click` (pinned commit TBD after Phase 0 verification)
- **Output Format:** Harbor 0.25.x task packages
- **Pipeline Stages:** Profile -> Map -> Propose -> Novelty & Variation Guard -> Spec-First Author -> Validate (G0-G8) -> Package & Report

## 2. Design Decisions & Assumptions
*(See `DECISIONS.md` and `OPEN_QUESTIONS.md`.)*

## 3. Declared Tools & Models
- **Harbor CLI:** `harbor==0.25.*`
- **Container Runtime:** Docker
- **Test & Analysis Tooling:** `pytest`, Python `ast` (additional tools to be declared as added)
- **Models:** TBD (provider-agnostic OpenAI-compatible layer; supports local Ollama and env-configured endpoints)

## 4. Task Variation Strategy
- Bucketed by change type: new rule, feature interaction, output/format behaviour, validation/error semantics, configuration/defaults.

## 5. Known Limitations & Manual Fixes
*(To be recorded honestly during Phase 1-5.)*
