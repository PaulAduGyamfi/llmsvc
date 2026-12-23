# Project rules for coding agents
## Commands
- make test · make lint · make fmt · make dev
## Conventions
- Python 3.12, type hints everywhere, Pydantic models for all data crossing a boundary
- Business logic lives in src/llmsvc/core and never imports an LLM SDK or FastAPI
- All model calls go through llmkit
- Every new function gets a test in tests/
## Rules
- Do not add dependencies without asking me first
- Do not edit .env, prompts/, or evals/datasets/ unless I ask
- Make the smallest change that satisfies the task; show me the plan before large edits
## Code Style & Simplicity
- Keep implementations as simple, direct, and readable as possible. Favor boring, obvious code over cleverness.
- Do not over-engineer, add speculative features, or build abstractions for hypothetical future needs.
- Match the existing codebase style, formatting, and conventions. Keep changes tightly scoped to what was requested.
- Prefer plain functions, clear data structures, and direct control flow over heavy OOP, design patterns, or multi-file indirection unless clearly needed.
- Only add new dependencies or extra files when strictly necessary.
- In Python: prefer clear functions, explicit `Pydantic` models or simple dicts where appropriate, and straightforward error handling over deep class hierarchies or metaprogramming.
- In TypeScript/React: keep components and state simple; avoid splitting small logic into extra files or over-abstracted hooks unless reused meaningfully.
- When choosing between a clever/flexible design and a plain/direct one, always choose plain and direct.