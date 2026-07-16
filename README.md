# FitnessSupportAgent - Agentic AI Solution

An agentic AI solution for FitForge fitness equipment support using LangGraph, FAISS semantic search, and Groq LLM.

## Architecture

```mermaid
flowchart TD
    START((START))
    APPEND["📨 append_user_message"]
    IDENTIFY["🔍 identify_model"]
    ROUTE1{Flow<br/>Status?}
    ASK_MODEL["❓ ask_for_model"]
    ASK_ISSUE["❓ ask_for_issue"]
    CREATE["🎫 create_tickets"]
    SOLVE["🔧 solve_ticket"]
    FINALIZE["💬 finalize_response"]
    END((END))

    START --> APPEND
    APPEND --> IDENTIFY
    IDENTIFY --> ROUTE1
    ROUTE1 -->|awaiting_model| ASK_MODEL
    ROUTE1 -->|awaiting_issue| ASK_ISSUE
    ROUTE1 -->|active ticket<br/>waiting_customer| SOLVE
    ROUTE1 -->|new issue| CREATE
    
    ASK_MODEL --> FINALIZE
    ASK_ISSUE --> FINALIZE
    CREATE --> SOLVE
    SOLVE --> FINALIZE
    FINALIZE --> END
```

**5 Core Nodes:**
- **identify_model** — Catalog lookup (regex, alias, serial number matching); decides routing
- **create_tickets** — Split issue description into tickets (multi-issue support); only called for new issues
- **solve_ticket** — Service orchestration (warranty → parts → payment → order); can be called directly for follow-ups
- **ask_for_model/issue** — Interactive gates for missing info
- **finalize_response** — Format and display assistant message

## Key Features

| Feature | Description |
|---------|-------------|
| **Simple 5-Node Workflow** | Minimal LangGraph orchestration — easy to understand and debug |
| **Model-First Gate** | Confirms device model before creating tickets |
| **Groq LLM Integration** | Uses `llama-3.1-8b-instant` for response synthesis (fallback to RAG if disabled) |
| **FAISS Semantic Search** | Embeddings-based RAG with keyword fallback for robust retrieval |
| **Service Chain** | catalog → warranty → parts → payment → order |
| **Event Logging** | Every node and service emits timestamped events with source metadata |

## Flow Summary

1. **Capture Message** — append_user_message stores user input
2. **Model Identification** — identify_model looks up device (regex/alias/serial)
3. **Smart Routing** (from identify_model):
   - If model unknown → ask_for_model, then finalize
   - If model found but issue unclear → ask_for_issue, then finalize
   - If model found AND active ticket waiting for customer response → solve_ticket (advance existing ticket)
   - If model found AND new issue → create_tickets (new ticket), then solve_ticket
4. **Create Tickets** — Split multi-issue messages into separate tickets (if needed)
5. **Solve Ticket** — Orchestrate services:
   - Retrieve manual context via FAISS semantic search (with keyword fallback)
   - Check warranty coverage
   - Lookup part details
   - Collect payment (if not covered)
   - Place order
   - Synthesize response via Groq LLM (or manual context only)
6. **Finalize** — Format and display assistant message

## Run Locally

```bash
cd FitnessSupportAgent
uv sync
uv run streamlit run streamlit_app.py
```

### Enable Groq (LLM)

Set `GROQ_API_KEY` in a local `.env` file:

```
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.1-8b-instant
```

When enabled, the agent uses LLM + retrieval for smarter troubleshooting responses.

### Disable LLM (Fallback)

Run without `GROQ_API_KEY` - the agent uses retrieval-only fallback with keyword matching.

## Project Structure

```
fitnesssupportagent/
├── __init__.py          # Package initialization
├── graph.py             # 5-node LangGraph workflow
├── nodes.py             # Core nodes (append, identify, create, solve, finalize)
├── state.py             # State schema (SupportState, IssueTicket, EventRecord)
├── services.py          # Utility functions (model lookup, issue classification)
├── service_nodes.py     # Service implementations (catalog, warranty, parts, order)
├── retrieval.py         # Keyword-based RAG pipeline
├── llm.py               # Groq LLM client with .env loading
└── demo_data.py         # Mock data (CATALOG, PARTS_CATALOG, MANUAL_LIBRARY)
```

## State Schema

```python
SupportState {
    # Session & Chat
    session_id: str
    messages: list[{"role": "user"|"assistant", "content": str}]
    user_message: str
    assistant_message: str
    
    # Model & Tickets
    customer_model: str | None           # e.g., "FIT-TR-2000"
    customer_serial: str | None
    model_match: dict | None             # Full model record from CATALOG
    tickets: list[IssueTicket]           # Active issues
    active_ticket_id: str | None
    
    # Flow Control
    awaiting_model: bool                 # Needs model confirmation
    awaiting_issue: bool                 # Needs issue description after model
    
    # Support Context
    customer_name: str
    shipping_address: str
    handoff: dict | None                 # Human escalation summary
    
    # Observability
    events: list[EventRecord]            # Timestamped logs with emitter metadata
}

IssueTicket {
    id: str
    title: str
    issue_type: str                      # "parts_request", "troubleshooting", etc.
    status: str                          # "open", "waiting_customer", "resolved", "escalated"
    current_step: int
    model_id: str
    warranty: dict | None
    part_order: dict | None
    payment: dict | None
    notes: list[str]
}

EventRecord {
    time: str                            # ISO 8601 timestamp
    emitter_kind: str                    # "node" or "service"
    emitter_name: str                    # Which node/service emitted it
    detail: str                          # What happened
    ticket_id: str | None                # If relevant to a ticket
}
```

## Design Intent

- **Simple & Clear**: 5-node workflow is easy to explain, debug, and modify
- **Model-First**: Always confirm device before troubleshooting (awaiting_model → awaiting_issue gates)
- **Multi-Issue Support**: Split messages like "belt is broken AND display broken" into separate tickets
- **LLM-Ready**: Groq integration for smarter responses (gracefully degrades to manual RAG)
- **Observable**: Every node/service emits events with source metadata for debugging

---

## System Design

### End-to-End Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      STREAMLIT UI LAYER                          │
│  • Chat interface                                                 │
│  • Event log sidebar (last 8 events, reversed chronologically)  │
│  • Session state display (model, tickets, LLM status)           │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                    LANGGRAPH ORCHESTRATOR                        │
│  • 5 nodes with conditional routing                              │
│  • State management (SupportState TypedDict)                     │
│  • Multi-turn conversation handling                              │
└────────────────────────────┬────────────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
┌───────▼──────┐  ┌─────────▼──────┐  ┌─────────▼──────┐
│  CATALOG     │  │  WARRANTY      │  │  PARTS         │
│  SERVICE     │  │  SERVICE       │  │  SERVICE       │
│              │  │                │  │                │
│• Model regex │  │• Coverage      │  │• Part lookup   │
│• Alias map   │  │  rules         │  │• Price         │
│• Serial DB   │  │• Issue types   │  │• Availability  │
└──────┬───────┘  └────────┬───────┘  └────────┬───────┘
       │                   │                    │
       └───────────────────┼────────────────────┘
                          │
        ┌─────────────────┬▼────────────────┬────────────────┐
        │                 │                 │                │
┌───────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐  ┌──────▼──────┐
│  RETRIEVAL   │  │  PAYMENT     │  │  ORDER       │  │  HANDOFF     │
│  SERVICE     │  │  SERVICE     │  │  SERVICE     │  │  SERVICE     │
│              │  │              │  │              │  │              │
│• Keyword RAG │  │• Auth mock   │  │• Order mock  │  │• Escalation  │
│• Manual docs │  │• Payment ID  │  │• Order ID    │  │  summary     │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                 │                │
       └─────────────────┼─────────────────┼────────────────┘
                         │
                ┌────────▼────────┐
                │  GROQ LLM       │
                │                 │
                │ llama-3.1-8b   │
                │ (optional)      │
                │ temp=0.2        │
                └─────────────────┘

Data Flow:
1. User input → append_user_message (chat history update)
2. Model identification → catalog_service (regex/serial lookup)
3. Multi-issue splitting → create_tickets (parse segments)
4. Service orchestration (solve_ticket):
   - retrieval_service → fetch manual context
   - warranty_service → check coverage
   - parts_service → lookup part details
   - payment_service → auth (if needed)
   - order_service → place order
5. LLM synthesis → groq (optional, falls back to retrieval)
6. Response formatting → finalize_response
7. Event emission → events list (observable throughout)
```

### Key Data Structures

**SupportState** (root state dict):
- **session_id**: Unique identifier for this support session
- **messages**: Full chat history (user + assistant)
- **tickets**: List of IssueTicket objects (one per distinct issue)
- **active_ticket_id**: Currently solving this ticket
- **customer_model**: Identified device (e.g., "FIT-TR-2000")
- **awaiting_model** / **awaiting_issue**: Flow control gates
- **events**: Timestamped logs with emitter kind + name (for observability)

**IssueTicket** (per-issue tracking):
- **id**: Unique ticket ID
- **issue_type**: "parts_request", "troubleshooting", "warranty_check", etc.
- **status**: "open" → "waiting_customer" → "resolved" or "escalated"
- **warranty**, **part_order**, **payment**: Service results

**EventRecord** (observability):
- **time**: ISO 8601 timestamp
- **emitter_kind**: "node" (orchestrator) or "service" (catalog, warranty, etc.)
- **emitter_name**: Specific node/service name
- **detail**: Human-readable event description
- **ticket_id**: If relevant to a ticket

---

## Key Design Considerations

### Problem 1: Model Identification Must Happen First
**Why it's hard:** Without knowing the device, we can't look up warranty coverage, find replacement parts, or match troubleshooting playbooks. If we let users describe issues first without confirming the model, we get stuck.

**Solution:** Two-gate model confirmation:
1. **awaiting_model** flag: After first message, identify_model runs catalog lookup (regex on model name/alias, serial number pattern match)
2. **awaiting_issue** flag: After model found, ask_for_issue node explicitly confirms the model and asks for issue description
3. Only after both gates pass does create_tickets run

This prevents ticket creation with ambiguous model context.

### Problem 2: Multi-Issue Messages Need Decomposition + Follow-up Handling
**Why it's hard:** (1) A user might say "my belt is broken AND the display won't turn on" (separate issues, separate solutions). (2) User then follows up with "the step didn't work" — should advance existing ticket, not create a new one. Without smart routing, we create duplicate tickets for follow-ups.

**Solution:** 
1. `_split_issue_segments()` in nodes.py uses regex to detect multi-issue markers ("also", "another issue", "plus", etc.) and splits into separate ticket objects. Each ticket maintains its own state (status, warranty, parts_result).
2. Enhanced `route_after_model_check()` in nodes.py checks if there's an active ticket with `status="waiting_customer"`. If yes, routes to solve_ticket (advance existing). If no, routes to create_tickets (new issue). This prevents duplicate ticket creation on follow-up responses.

### Problem 3: Ticket Step Progression Can Get Stuck
**Why it's hard:** If a ticket has N troubleshooting steps (e.g., 3 steps for belt_slip), and the user keeps responding with "still didn't work", the agent needs to advance through steps 1→2→3 and then escalate when all steps are exhausted. The old logic would get stuck repeating the last step forever.

**Solution:** Proper bounds checking in solve_ticket_node:
- If `current_step < len(steps)`: Show step at index `current_step`, increment counter
- If `current_step >= len(steps)`: Escalate to human agent immediately
- This ensures tickets either resolve or escalate, never loop infinitely

### Problem 4: Service Orchestration Data Threading
**Why it's hard:** Parts lookup requires warranty status (to know if we need to collect payment). Warranty lookup requires parts info (to check if that part is covered). We need to thread results forward through the service chain without repeating lookups.

**Solution:** State threading in solve_ticket_node:
```python
# 1. Get parts details
parts_result = parts_service_node(state)
parts_state = {**state, **parts_result}

# 2. Check warranty (receives updated state with parts_result)
warranty_result = warranty_service_node(parts_state)
warranty_state = {**parts_state, **warranty_result}

# 3. Collect payment if needed (receives warranty decision)
payment_result = payment_service_node(warranty_state)
```
Each service receives the accumulated state, so later services have all prior results available.

### Problem 5: LLM Integration costs money
**Why it's hard:** Adding Groq makes responses smarter but introduces a dependency (API key, rate limits, cost). Users might not want to pay for LLM inference in dev/test.

**Solution:** Environment-driven graceful degradation:
- `groq_is_configured()` checks if `GROQ_API_KEY` is set
- If yes: use Groq to synthesize response from manual context + troubleshooting steps
- If no: fall back to retrieval-only (return manual context directly)
- Both paths result in valid assistant messages; LLM is an enhancer, not a blocker

---

## Technology Stack

### LangGraph (Orchestration)
- **Why**: Graph-based state machines are ideal for multi-turn agentic workflows. Clear node definitions + conditional routing make the flow explicit and testable.
- **Alternative rejected**: Pure function-based routing (too implicit, hard to debug). Custom async orchestration (too much complexity for this scale).

### Groq LLM (Intelligence)
- **Why**: Fast, low-latency inference for response synthesis. Llama-3.1-8b is capable enough for customer support context.
- **Alternative rejected**: OpenAI GPT-4 (cost too high for support workload). In-house embeddings + FAISS (overkill for keyword-based RAG on small manual corpus).

### RAG (Vector Search with FAISS)
- **Why**: Semantic search for accurate manual retrieval; embeddings capture meaning better than keyword matching
- **Implementation**: 
  - **Embeddings Model**: sentence-transformers "all-MiniLM-L6-v2" (384-dim, fast, no API key required)
  - **Vector Store**: FAISS IndexFlatL2 with L2 distance metric
  - **Per-Model Indices**: Separate FAISS index per device model (FIT-TR-2000, FIT-BK-1000, etc.)
  - **Fallback**: Automatic fallback to keyword matching if embeddings model can't load (graceful degradation)
  - **Initialization**: Loaded at app startup via `@st.cache_resource` (cached for entire session) to ensure RAG is ready before first user query
- **Alternative rejected**: OpenAI embeddings (API key required, adds cost/latency). BM25 full-text search (good for large corpus, overkill for ~10 docs per model).

### Python + TypedDict (Type Safety)
- **Why**: TypedDict provides compile-time type checking without overhead. Makes state schema explicit and IDE-friendly.
- **Alternative rejected**: Dataclasses (more boilerplate). Pydantic (overkill for internal state; we only validate at entry points).

### Streamlit (Frontend)
- **Why**: Rapid prototyping with zero frontend code. Event log sidebar and chat UI are built-in.
- **Alternative rejected**: Custom React SPA (too much overhead for demo). FastAPI + web framework (adds infrastructure complexity).

### uv (Dependency Management)
- **Why**: Fast Python package installer with lock file support. Simpler than poetry for this project scale.
- **Alternative rejected**: pip + virtualenv (works but manual). Poetry (good for libraries, overkill for app).

---

## Trade-offs Evaluated

### 1. Deterministic Services vs. Real Integrations
- **Choice**: Deterministic mock services (catalog, warranty, parts, payment, order)
- **Why**: Faster development, reproducible behavior for testing/demos, no external API dependencies
- **Trade-off given up**: Real-time data (inventory, actual warranty terms, live payment processing)
- **Mitigation**: Service layer abstraction in `service_nodes.py` makes it easy to swap mock for real implementations later

### 2. Vector Embeddings with Fallback vs. Pure Keyword Search
- **Choice**: FAISS semantic search (embeddings-based) with automatic keyword fallback
- **Why**: Handles multiple manual documents and PDF content robustly; synonyms/misspellings match better; keyword fallback ensures system works even if embedding model unavailable
- **Trade-off given up**: Faster inference (embeddings add ~50-100ms per query vs. keyword matching <10ms)
- **Mitigation**: Lazy-load embedding model on first query (not at import); cache indices per model; keyword fallback ensures graceful degradation in network-constrained environments

### 3. Sequential Ticket Processing vs. Concurrent
- **Choice**: Process one ticket at a time (active_ticket_id = first in queue)
- **Why**: Simpler state management, easier to debug
- **Trade-off given up**: Multi-threaded response generation
- **Mitigation**: Sequential processing is appropriate for single-turn chatbot UX; can parallelize if needed

### 4. LangGraph vs. Langchain/Strands Agents
- **Choice**: LangGraph for explicit orchestration
- **Why**: Full control over routing, state transitions, and service calls
- **Trade-off given up**: Auto-planning capabilities (LLamaIndex agents can reason about tool order)
- **Mitigation**: For this domain (support), fixed workflow is better than learned planning

### 5. Optional LLM vs. Always-On
- **Choice**: LLM is optional (env var gated), fallback to RAG
- **Why**: Supports both cost-aware deployments and high-quality inference
- **Trade-off given up**: Consistent response quality (RAG-only is lower quality)
- **Mitigation**: Make LLM default in production, offer RAG fallback in cost-sensitive environments

---

## Risks and Assumptions

### Assumption 1: Model Identification Will Succeed
- **Assumption**: User provides enough info (model name, alias, or serial) for regex matching to work
- **Risk**: User says "My fitness thing is broken" (ambiguous); regex fails to match
- **Mitigation**: ask_for_model_node explicitly asks for model/serial; if still no match, handoff to human agent

### Assumption 2: Follow-up Messages Are Correctly Routed
- **Assumption**: When a user provides a follow-up response (e.g., "still the issue"), the system correctly detects the active ticket and routes to solve_ticket (not create_tickets)
- **Risk**: Routing logic fails; new ticket created instead of advancing existing one
- **Mitigation**: Check `active_ticket_id` and ticket status before routing; unit tests for routing logic

### Assumption 3: Troubleshooting Steps Escalate Properly
- **Assumption**: When all troubleshooting steps are exhausted, the system escalates instead of repeating the last step forever
- **Risk**: Get stuck in infinite loop on final step (old bug, now fixed)
- **Mitigation**: Proper bounds checking in solve_ticket_node; escalate if `current_step >= len(steps)`

### Assumption 4: Warranty/Parts Data Stays Consistent
- **Assumption**: CATALOG, PARTS_CATALOG, and warranty rules don't change mid-session
- **Risk**: Warranty rules change between start and end of support session (edge case)
- **Mitigation**: In production, fetch warranty/parts from versioned APIs; session-lock the data at start

### Assumption 5: LLM Response Quality is Sufficient
- **Assumption**: Groq's llama-3.1-8b + manual context produces good troubleshooting steps
- **Risk**: LLM hallucinates, gives incorrect instructions
- **Mitigation**: (1) Use low temperature (0.2) to reduce creativity, (2) Manual context + prompt constraints, (3) Human review before shipping

### Assumption 6: Single Issue per Message is Rare
- **Assumption**: Multi-issue splitting regex catches most cases ("also", "plus", "another")
- **Risk**: User says "The belt is broken. The display is also broken." (period-delimited, not keywords)
- **Mitigation**: Enhance regex to split on punctuation; add LLM-based intent detection if regex fails

### Risk 1: API Key Leakage
- **Risk**: User commits .env file with GROQ_API_KEY to version control
- **Mitigation**: (1) .gitignore already includes .env, (2) Add pre-commit hooks to scan for leaked keys, (3) Rotate keys regularly

### Risk 2: Session State Lost on Crash
- **Risk**: Streamlit reruns can lose in-memory state (tickets, chat history)
- **Mitigation**: (1) Streamlit session_state persists across reruns, (2) Add persistent session store (SQLite) for production

### Risk 3: Warranty Logic Doesn't Match Real Business Rules
- **Risk**: Mock warranty rules are too simplistic (only checks issue_type in covered_issues set)
- **Mitigation**: (1) Interview business stakeholders on real rules, (2) Add rule engine (e.g., Drools) if rules become complex

### Risk 4: Groq API Downtime
- **Risk**: Groq API goes down; LLM calls fail, no graceful fallback
- **Mitigation**: Already implemented — catch exceptions in solve_ticket_node, fall back to RAG-only mode

### Risk 5: Infinite Loop on Troubleshooting Steps (FIXED)
- **Risk**: Repeating the same troubleshooting step indefinitely (old bug)
- **Status**: ✅ Fixed with proper step progression bounds checking
- **Mitigation**: solve_ticket_node now checks if `current_step >= len(steps)` and escalates immediately instead of repeating

### Risk 6: FAISS Vector DB Not Loaded at Startup
- **Risk**: RAG unavailable until first retrieval query; user sees loading delay on first troubleshooting question
- **Status**: ✅ Fixed with @st.cache_resource decorator
- **Mitigation**: FAISS initialized at app startup (streamlit_app.py); cached for entire session

---

## Deployment & Scaling Considerations

### Make it AWS Bedrock Ready
- Make it BedRock AgentCore Runtime ready (with entrypoint script)
- Replace Groq LLM with Bedrock LLM (e.g., Jurassic-2, Claude, Mistral) via Bedrock API
- Replace FAISS with Amazon Kendra for semantic search (managed service, scales better)
- Replace mock services with real AWS services (DynamoDB for catalog, S3 for manuals, Lambda for warranty/parts lookup)
- Add CloudWatch logging and metrics for observability

### Current: Single-Session Chatbot
- One Streamlit browser tab = one SupportState in memory
- No user persistence across sessions
- Mock services = no external infra needed

### Scale to 100s of Concurrent Sessions
1. Add PostgreSQL session store (checkpoint_id per session)
2. Replace mock services with real API calls (inventory, warranty APIs)
3. Add request rate limiting to Groq
4. Run Streamlit on Cloud Run / create a FastAPI wrapper for multi-session support

### Scale to 1000s of Tickets/Day
1. Add message queue (Kafka/Redis) for async ticket processing
2. Split solve_ticket into separate microservice for warranty + parts lookup
3. Add caching layer (Redis) for warranty/parts data
4. Monitor LLM latency; consider switching to faster model if needed

### Observability at Scale
- Current: Event log in Streamlit UI (last 8 events)
- Scale: Ship events to structured logging
- Trace: Add OpenTelemetry instrumentation for end-to-end request tracing
- Metrics: LLM latency, ticket resolution rate, escalation %
- With Amazon CloudWatch or GenAI observability, we can monitor system health and performance at scale