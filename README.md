# eeAgentForge

A universal **agent factory framework** powered by YAML configuration, built on LangGraph for robust ReAct reasoning loops. Define agents declaratively — no code required.

[中文](./README_zh.md) | English

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.1-purple.svg)](https://langchain-ai.github.io/langgraph/)
[![Tests](https://img.shields.io/badge/tests-116%20passing-brightgreen.svg)](#development)

## Overview

eeAgentForge lets you create specialized AI agents by writing YAML configuration files. One framework, infinite agent types — research assistants, code agents, customer service bots, and more.

**The core promise:** Switch from Claude to GPT-4 to Gemini with a single YAML field change. No code rewrites, no infrastructure changes.

## Features

| Feature | Description |
|---------|-------------|
| **YAML-Driven Configuration** | Define agent personality, tools, memory strategy, and model in a single YAML file |
| **Multi-Provider LLM Support** | OpenAI, Anthropic, Google Gemini, Ollama — swap providers with one config field |
| **ReAct Reasoning Loop** | Built on LangGraph for reliable, observable agent execution with step logging |
| **Memory System** | Three tiers: `none` (fresh session), `session_only` (in-memory), `persistent` (vector store) |
| **Tool Registry** | Extensible custom tool system with built-in Echo and Calculator |
| **Session Persistence** | SQLite checkpointer for state continuity across requests |
| **REST API + SSE** | FastAPI backend with real-time streaming responses |
| **Modern Web UI** | React 19 + Vite + Tailwind + shadcn/ui for agent management |
| **Multi-Agent Group Chat** | Orchestrate multiple agents with @mention, parallel/serial/dependency dispatch |

## Why eeAgentForge?

```
Traditional Approach:
┌─────────────────────────────────────────────────────┐
│  Research Agent    │ Code Agent    │客服 Agent     │
│  ┌─────────────┐   │ ┌───────────┐ │ ┌─────────┐  │
│  │ LangChain   │   │ │ LangChain │ │ │LangChain│  │
│  │ Claude SDK  │   │ │  GPT-4    │ │ │ Gemini  │  │
│  └─────────────┘   │ └───────────┘ │ └─────────┘  │
└─────────────────────────────────────────────────────┘
Each agent: different code, different provider, hard to maintain

eeAgentForge Approach:
┌─────────────────────────────────────────────────────┐
│              eeAgentForge Framework                  │
│  ┌─────────────────────────────────────────────┐   │
│  │  agents/research.yaml │ agents/code.yaml      │   │
│  └─────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────┐   │
│  │  Provider: Claude │ GPT-4 │ Gemini │ Ollama  │   │
│  └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
Same framework, same API, same UI — different YAML files
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                           Frontend                                │
│                    React 19 + Vite + Tailwind                    │
│                    http://localhost:8000                          │
└────────────────────────────┬────────────────────────────────────┘
                             │ SSE Streaming
┌────────────────────────────▼────────────────────────────────────┐
│                        FastAPI Backend                            │
│                   REST API + SSE Streaming                        │
│                   localhost:8000 /api/v1                          │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐    ┌─────────────────┐                     │
│  │  /agents/*      │    │  /groups/*      │                     │
│  │  Single Agent   │    │  Multi-Agent    │                     │
│  │  Chat           │    │  Group Chat     │                     │
│  └─────────────────┘    └─────────────────┘                     │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                      AgentRuntime                                 │
│               LangGraph ReAct Loop                                │
├──────────────┬──────────────┬──────────────┬────────────────────┤
│   Provider   │   Provider   │   Provider   │    Provider        │
│   (Anthropic)│   (OpenAI)   │   (Gemini)   │    (Ollama)       │
├──────────────┴──────────────┴──────────────┴────────────────────┤
│                      Tool Registry                                │
│                   Built-in + Custom Tools                         │
├─────────────────────────────────────────────────────────────────┤
│                      Memory Layer                                 │
│              Mem0ai + Chroma/Qdrant (optional)                    │
└─────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- API key for your chosen LLM provider

### 1. Clone & Install

```bash
git clone https://github.com/your-org/eeagentforge.git
cd eeagentforge

# Backend dependencies
uv sync

# Frontend dependencies
cd frontend && npm install && cd ..
```

### 2. Configure Environment

Create a `.env` file:

```bash
# Required: At least one LLM provider
ANTHROPIC_API_KEY="sk-ant-..."
OPENAI_API_KEY="sk-..."
GOOGLE_API_KEY="..."
# Or for local models:
# OLLAMA_BASE_URL="http://localhost:11434"
```

### 3. Start the Application

```bash
# Start backend + frontend together
uv run uvicorn eeagentforge.api.main:app --reload --port 8000
```

Visit `http://localhost:8000` to access the web UI.

## Agent Configuration

Agents live in the `agents/` directory as YAML files:

```yaml
# agents/my_agent.yaml
schema_version: "1.0"
agent_id: my-agent
name: My Agent
model: anthropic/claude-sonnet-4-20250514
system_prompt: |
  You are a helpful assistant specialized in...
tools:
  - echo
  - calculator
max_steps: 25
memory:
  strategy: session_only  # none | session_only | persistent
  vector_store: chroma    # chroma | qdrant (for persistent)
```

### Supported Models

| Provider | Model Prefix | Example |
|----------|-------------|---------|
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

## Built-in Tools

### Echo Tool

Repeats input text — useful for testing.

```yaml
tools:
  - echo
```

### Calculator Tool

Safe mathematical expression evaluator (AST-based, no `eval`).

```yaml
tools:
  - calculator
```

### Custom Tools

Extend the tool registry in `eeagentforge/tools/`:

```python
from eeagentforge.tools.registry import tool

@tool(name="weather", description="Get weather for a city")
def get_weather(city: str) -> str:
    # Your implementation
    return f"The weather in {city} is sunny."
```

## API Reference

### Single Agent Chat

**POST** `/api/v1/agents/{agent_id}/chat`

Stream chat with an agent:

```bash
curl -X POST http://localhost:8000/api/v1/agents/echo-agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello!", "session_id": null}'
```

**Response (SSE):**

```
event: agent_start
data: {"agent_id": "echo-agent", "round": 1}

event: agent_step
data: {"tool_name": "echo", "tool_input": {"text": "Hello!"}}

event: agent_done
data: {"answer": "Hello!"}

event: round_done
data: {"round": 1}
```

### Agent Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/agents` | List all registered agents |
| POST | `/api/v1/agents` | Register agent from YAML |
| GET | `/api/v1/agents/{id}` | Get agent details |
| DELETE | `/api/v1/agents/{id}` | Remove agent |

Register a new agent:

```bash
curl -X POST http://localhost:8000/api/v1/agents \
  -H "Content-Type: application/yaml" \
  --data-binary @agents/calculator_agent.yaml
```

### Group Chat

**POST** `/api/v1/groups/{group_id}/chat`

Multi-agent conversation:

```bash
curl -X POST http://localhost:8000/api/v1/groups/my-group/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "@researcher Find info, @coder implement it", "user_id": "user1"}'
```

**Group Management:**

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/groups` | List all groups |
| POST | `/api/v1/groups` | Create group |
| POST | `/api/v1/groups/{id}/members` | Add agent to group |
| DELETE | `/api/v1/groups/{id}` | Delete group |

### Memory Strategies

| Strategy | Behavior | Use Case |
|----------|----------|----------|
| `none` | No memory, fresh session each time | Stateless tasks |
| `session_only` | In-memory, single session | Short conversations |
| `persistent` | Vector store (Chroma/Qdrant) | Long-term knowledge |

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

# Format code
uv run ruff format eeagentforge/
```

### Project Structure

```
eeagentforge/
├── api/                    # FastAPI routes and schemas
│   ├── main.py            # App entry point with lifespan management
│   ├── routers/           # API endpoint handlers
│   ├── schemas.py         # Pydantic request/response models
│   └── settings.py        # Environment configuration
├── config/                # YAML configuration system
│   ├── models.py         # Pydantic data contracts
│   ├── loader.py         # YAML loading and validation
│   └── errors.py         # Human-readable error formatting
├── factory/              # Agent factory and session management
│   ├── agent_registry.py # Agent YAML registry
│   ├── factory.py        # AgentRuntime builder
│   ├── checkpointer.py   # SQLite state persistence
│   └── sessions.py       # Session tracking
├── groupchat/           # Multi-agent orchestration
│   ├── orchestrator.py  # Dispatch engine (parallel/serial/dependency)
│   ├── models.py        # Group chat data models
│   ├── mention.py       # @mention parsing
│   ├── strategy.py      # Receive/visibility strategies
│   └── store.py         # In-memory message store
├── memory/             # Mem0ai integration
│   └── factory.py      # Memory factory (persistent/session_only/none)
├── providers/         # LLM provider adapters
│   ├── anthropic.py   # ChatAnthropic wrapper
│   ├── openai.py      # ChatOpenAI wrapper
│   ├── gemini.py      # ChatGoogleGenerativeAI wrapper
│   └── ollama.py      # ChatOllama wrapper
├── runtime/          # LangGraph execution engine
│   ├── agent.py       # AgentRuntime public API
│   ├── graph.py       # StateGraph construction
│   ├── nodes.py       # ReAct loop nodes
│   └── state.py       # AgentState + StepLog
└── tools/             # Tool registry and built-ins
    ├── registry.py   # @tool decorator
    └── builtin/      # echo, calculator

agents/                 # Agent YAML definitions
├── echo_agent.yaml
└── calculator_agent.yaml

frontend/              # React 19 + Vite UI
├── src/
│   ├── components/   # React components
│   ├── lib/         # Utilities
│   └── App.tsx      # Main app
└── package.json

tests/                  # Pytest test suite
├── api/               # API endpoint tests
├── config/            # Config loading tests
├── factory/           # Factory tests
├── groupchat/         # Group chat tests
├── memory/           # Memory integration tests
├── providers/        # Provider adapter tests
├── runtime/          # Runtime tests
└── tools/            # Tool registry tests
```

## Roadmap

| Version | Milestone | Status |
|---------|-----------|--------|
| v1.0 | MVP — YAML config, 4 LLM providers, ReAct runtime, memory, API, Web UI | ✅ Shipped |
| v2.0 | Agent templates, streaming output schema, multi-tenancy | Planned |

## License

MIT
