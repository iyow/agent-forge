# eeAgentForge

A universal **agent factory framework** powered by YAML configuration, built on LangGraph for robust ReAct reasoning loops.

[中文](./README_zh.md) | English

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.1-purple.svg)](https://langchain-ai.github.io/langgraph/)

## Features

- **YAML-Driven Configuration** — Define agents declaratively with no code
- **Multi-Provider LLM Support** — OpenAI, Anthropic, Google Gemini, Ollama
- **ReAct Reasoning Loop** — Built on LangGraph for reliable agent execution
- **Memory System** — Session-only or persistent vector memory (Chroma/Qdrant)
- **Built-in Tools** — Echo and Calculator ready to use
- **Tool Registry** — Extensible custom tool system
- **Session Persistence** — SQLite checkpointer for state continuity
- **REST API** — FastAPI backend with SSE streaming
- **Modern Frontend** — React 19 + Vite + Tailwind UI

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         Frontend                             │
│                    (React + Vite)                            │
│                    localhost:5173                            │
└─────────────────────┬───────────────────────────────────────┘
                      │ HTTP/SSE
┌─────────────────────▼───────────────────────────────────────┐
│                    FastAPI Backend                          │
│                   (REST API + SSE)                         │
│                   localhost:8000                            │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    AgentRuntime                             │
│            (LangGraph ReAct Loop)                           │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│ Provider │ Provider │ Provider │ Provider │   Tool         │
│  (OpenAI)│(Anthropic)│ (Gemini) │ (Ollama) │   Registry    │
└──────────┴──────────┴──────────┴──────────┴────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    Memory Layer                            │
│              (Mem0ai + Chroma/Qdrant)                       │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- API keys for your chosen LLM provider

### Backend Setup

```bash
# Install dependencies
uv sync

# Set environment variables
export ANTHROPIC_API_KEY="sk-ant-..."   # For Anthropic models
export OPENAI_API_KEY="sk-..."          # For OpenAI models
# Or use .env file

# Start the API server
uv run uvicorn eeagentforge.api.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:5173` to use the web UI.

## Agent Configuration

Agents are defined as YAML files in the `agents/` directory:

```yaml
# agents/my_agent.yaml
schema_version: "1.0"
agent_id: my-agent
name: My Agent
model: anthropic/claude-sonnet-4-20250514
system_prompt: |
  You are a helpful assistant that ...
tools:
  - echo
  - calculator
max_steps: 25
memory:
  strategy: session_only  # none | session_only | persistent
  vector_store: chroma    # chroma | qdrant
```

### Supported Models

| Provider | Prefix | Example |
|----------|--------|---------|
| Anthropic | `anthropic/` | `anthropic/claude-opus-4-6` |
| OpenAI | `openai/` | `openai/gpt-4o` |
| Google | `google/` | `google/gemini-2.0-flash` |
| Ollama | `ollama/` | `ollama/llama3` |

### Custom Endpoints

For company proxies or self-hosted models:

```yaml
model: openai/custom-model
base_url: https://company.internal/v1
api_key_env: COMPANY_API_KEY
headers:
  X-Corp-Tenant: team-a
```

## API Reference

### POST /api/v1/agents/{agent_id}/chat

Stream chat with an agent:

```bash
curl -X POST http://localhost:8000/api/v1/agents/echo-agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello, world!", "session_id": null}' \
  --no-buffer
```

### POST /api/v1/agents

Register a new agent from YAML:

```bash
curl -X POST http://localhost:8000/api/v1/agents \
  -H "Content-Type: application/yaml" \
  --data-binary @agents/calculator_agent.yaml
```

### GET /api/v1/agents

List all registered agents:

```bash
curl http://localhost:8000/api/v1/agents
```

## Memory Strategies

| Strategy | Description |
|----------|-------------|
| `none` | No memory, fresh session each time |
| `session_only` | In-memory, single session only |
| `persistent` | Vector store (Chroma/Qdrant), cross-session |

## Development

### Run Tests

```bash
uv run pytest
```

### Code Quality

```bash
# Type checking
uv run mypy eeagentforge/

# Linting
uv run ruff check eeagentforge/
```

### Project Structure

```
eeagentforge/
├── api/              # FastAPI routes and schemas
├── config/           # Pydantic models and loaders
├── factory/         # Agent registry and session management
├── memory/          # Mem0ai integration
├── providers/       # LLM provider adapters
├── runtime/        # LangGraph execution engine
└── tools/          # Tool registry and built-in tools

agents/              # Agent YAML definitions
frontend/            # React + Vite UI
tests/               # Pytest test suite
```

## License

MIT
