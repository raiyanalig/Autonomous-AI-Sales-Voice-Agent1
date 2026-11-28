# SalesPilot AI

> **Autonomous AI Sales Voice Agent & CRM Intelligence Platform**
>
> A multi tenant SaaS platform that helps businesses engage leads through real time voice conversations qualify prospects answer questions from approved company knowledge book appointments and turn conversations into actionable sales intelligence

<p align="left">
  <img alt="Status" src="https://img.shields.io/badge/status-in%20development-orange" />
  <img alt="Backend" src="https://img.shields.io/badge/backend-FastAPI-009688" />
  <img alt="Frontend" src="https://img.shields.io/badge/frontend-Next.js-black" />
  <img alt="Voice" src="https://img.shields.io/badge/voice-LiveKit-5B5BD6" />
  <img alt="Database" src="https://img.shields.io/badge/database-PostgreSQL%20%2B%20pgvector-336791" />
  <img alt="License" src="https://img.shields.io/badge/license-TBD-lightgrey" />
</p>

**Project status:** This repository describes the target architecture and implementation plan. A feature should be marked as implemented only after its code, tests, and end-to-end behavior are present. The architecture below is a design blueprint, not a claim that every component is already deployed.

---

## Table of contents

- [1. Product overview](#1-product-overview)
- [2. Business problem](#2-business-problem)
- [3. Goals and non-goals](#3-goals-and-non-goals)
- [4. Core capabilities](#4-core-capabilities)
- [5. High-level architecture](#5-high-level-architecture)
- [6. Technology stack and rationale](#6-technology-stack-and-rationale)
- [7. Main runtime components](#7-main-runtime-components)
- [8. End-to-end voice-call flow](#8-end-to-end-voice-call-flow)
- [9. Autonomous sales workflow](#9-autonomous-sales-workflow)
- [10. RAG knowledge pipeline](#10-rag-knowledge-pipeline)
- [11. Lead qualification and explainability](#11-lead-qualification-and-explainability)
- [12. Multi-tenancy and data isolation](#12-multi-tenancy-and-data-isolation)
- [13. Data model](#13-data-model)
- [14. API and integration design](#14-api-and-integration-design)
- [15. Security, privacy and reliability](#15-security-privacy-and-reliability)
- [16. Scalability strategy](#16-scalability-strategy)
- [17. Cost-management strategy](#17-cost-management-strategy)
- [18. Deployment architecture](#18-deployment-architecture)
- [19. Observability and evaluation](#19-observability-and-evaluation)
- [20. Suggested repository structure](#20-suggested-repository-structure)
- [21. Development roadmap](#21-development-roadmap)
- [22. Local development](#22-local-development)
- [23. Environment configuration](#23-environment-configuration)
- [24. Testing strategy](#24-testing-strategy)
- [25. Future enhancements](#25-future-enhancements)
- [26. Documentation references](#26-documentation-references)

---

## 1. Product overview

SalesPilot AI is an AI-powered sales employee and CRM intelligence platform. It combines real-time speech processing, large language models, retrieval-augmented generation (RAG), workflow orchestration, and CRM automation.

A business can configure an AI sales agent with its company profile, approved knowledge sources, qualification criteria, language preferences, working hours, escalation rules, and calendar integrations. The agent can then handle supported inbound or outbound conversations and record structured outcomes in the CRM.

### Primary users

| User | Responsibilities |
|---|---|
| Organization owner | Creates the workspace, configures the agent, integrations, security and billing settings |
| Sales manager | Monitors leads, conversations, team performance, qualification results and analytics |
| Sales representative | Reviews qualified leads, handles escalations and manages follow-ups |
| AI voice agent | Conducts approved conversations and invokes authorized business tools |
| Platform administrator | Operates the SaaS platform, tenant provisioning, reliability and support |

### Initial product scenario

The first implementation targets a **B2B software company that books product demonstrations**. This gives the project one well-defined workflow. The underlying architecture is intended to be reusable for other industries after their domain-specific workflows, policies and knowledge bases are configured.

---

## 2. Business problem

Sales teams often receive more leads than they can contact quickly. Manual calling, repetitive product explanations, delayed follow-ups, inconsistent qualification and unstructured call notes reduce sales productivity.

SalesPilot AI aims to:

1. Respond to eligible leads promptly.
2. Hold natural, context-aware conversations.
3. Answer product and policy questions from approved business material.
4. Collect qualification details consistently.
5. Book appointments only after confirming availability and the customer's intent.
6. Give salespeople useful summaries, evidence and recommended next actions.
7. Give managers visibility into conversion patterns, objections and operational costs.

The platform is an assistant to a sales organization, not an unrestricted replacement for human judgment. Customers must be able to request a human, and sensitive or unsupported actions must be escalated.

---

## 3. Goals and non-goals

### Goals

- Real-time browser-based voice conversations, with a path to PSTN/SIP calling.
- Pluggable STT, LLM and TTS providers to reduce vendor lock-in.
- Multilingual interaction, including language preference detection and controlled language switching.
- Tenant-specific RAG over approved business documents.
- Explainable lead qualification with evidence from the conversation.
- Safe, idempotent tool execution for CRM and calendar actions.
- Call transcripts, summaries, sentiment/intent indicators and business analytics.
- Human escalation and supervisor review.
- Secure multi-tenant data handling and usage metering.
- Independently scalable API, voice-worker and background-processing services.

### Non-goals for the first milestone

- Supporting 100,000 simultaneous calls without capacity tests.
- Replacing a full enterprise CRM such as Salesforce in the initial release.
- Allowing the model to execute arbitrary SQL or unrestricted shell/code commands.
- Automatically sending messages, placing calls or making bookings without the required consent, policy checks and authorization.
- Claiming legal or regulatory compliance merely because encryption or access controls are implemented.

---

## 4. Core capabilities

| Capability | Description | Planned priority |
|---|---|---|
| Real-time voice agent | Browser audio via WebRTC; later SIP/PSTN calls | MVP |
| STT and TTS adapters | Interchangeable speech recognition and synthesis providers | MVP |
| Conversation orchestration | Stateful conversation, tool calling, recovery and handoff | MVP |
| CRM and lead pipeline | Organizations, contacts, leads, activities and outcomes | MVP |
| RAG knowledge base | Ingest documents, retrieve relevant chunks and ground answers | MVP |
| Lead qualification | Extract needs, budget, timeline, authority and interest | MVP |
| Appointment booking | Check availability, ask for confirmation and create an event | MVP |
| Call summary and transcript | Structured post-call record and searchable transcript | MVP |
| Sentiment and objection signals | Indicators such as frustration, price objection and buying intent | MVP / iterative |
| Human takeover | Escalate a call or transfer it to a representative | Advanced |
| Call simulation and evaluation lab | Replay test scenarios and measure agent quality | Advanced |
| Cost-aware provider routing | Select providers based on language, latency, quality and budget | Advanced |
| Business insights | Conversion funnel, common objections, campaign performance | Advanced |

---

## 5. High-level architecture

The system is divided into three logical planes. They can be deployed independently and scaled according to their workload.

1. **Control plane:** authentication, organizations, tenant configuration, CRM, knowledge administration, integrations, billing and management APIs.
2. **Real-time data plane:** WebRTC/SIP media, voice-agent sessions, speech recognition, orchestration, tool execution and speech synthesis.
3. **Asynchronous processing plane:** document ingestion, embeddings, post-call processing, analytics, notifications, exports and retryable jobs.

### 5.1 System context and architecture diagram

```mermaid
flowchart TB
    subgraph CLIENTS[Client applications]
        DASH[Next.js CRM dashboard]
        BROWSER[Browser voice client]
        PHONE[Customer phone]
    end

    subgraph EDGE[Edge and access]
        CDN[CDN / WAF / TLS]
        APIGW[API gateway / rate limits]
    end

    subgraph CONTROL[Control plane - FastAPI]
        AUTH[Authentication and RBAC]
        TENANT[Tenant and workspace management]
        CRM[CRM and lead APIs]
        CONFIG[Agent and business configuration]
        INTEGRATION[Integration and webhook APIs]
    end

    subgraph REALTIME[Real-time data plane]
        LK[LiveKit WebRTC / SIP server]
        WORKERS[Python LiveKit Agent workers]
        SPEECH[STT and TTS provider adapters]
        GRAPH[LangGraph conversation workflow]
        TOOLS[Authorized tool layer]
    end

    subgraph ASYNC[Asynchronous processing plane]
        BROKER[Redis / message broker]
        JOBS[Background workers]
        INGEST[Document ingestion and embedding]
        ANALYTICS[Call analytics and reporting]
    end

    subgraph DATA[Data and storage layer]
        PG[(PostgreSQL)]
        VECTOR[(pgvector)]
        CACHE[(Redis cache / ephemeral state)]
        OBJECT[(S3-compatible object storage)]
    end

    subgraph EXTERNAL[External services]
        LLM[LLM and embedding providers]
        CAL[Google / Microsoft calendar]
        TEL[Telephony / SIP provider]
        NOTIFY[Email / notification provider]
    end

    DASH --> CDN --> APIGW --> CONTROL
    BROWSER <-->|WebRTC audio and data| LK
    PHONE <-->|PSTN / SIP| TEL
    TEL <-->|SIP trunk| LK
    LK <--> WORKERS
    WORKERS <--> SPEECH
    WORKERS <--> GRAPH
    GRAPH <--> LLM
    GRAPH --> TOOLS
    TOOLS --> CRM
    TOOLS --> CAL
    CONTROL --> PG
    CONTROL --> CACHE
    CONTROL --> BROKER
    GRAPH --> PG
    GRAPH --> VECTOR
    SPEECH --> OBJECT
    BROKER --> JOBS
    JOBS --> INGEST
    JOBS --> ANALYTICS
    INGEST --> OBJECT
    INGEST --> VECTOR
    ANALYTICS --> PG
    JOBS --> NOTIFY
```

### 5.2 Request and workload separation

| Plane | Typical workload | Scaling signal |
|---|---|---|
| Control plane | Short API requests, CRM reads/writes, authentication | Requests per second, CPU, database pool saturation |
| Real-time plane | Long-lived audio sessions and model streaming | Active sessions, audio throughput, worker CPU/GPU, p95 latency |
| Async plane | Embedding, summaries, exports, notifications | Queue depth, job age, processing time and retry rate |

A call should not hold an ordinary FastAPI request open for its entire duration. The API authorizes and provisions the session; the real-time worker handles the media session independently.

---

## 6. Technology stack and rationale

The stack is selected to keep the first implementation understandable while leaving room for independent service scaling. Versions should be pinned and upgraded through tested dependency updates rather than copied blindly from this document.

### 6.1 Application stack

| Layer | Technology | Why it is used |
|---|---|---|
| Web application | **Next.js App Router + React + TypeScript** | Component-based dashboard, typed frontend contracts, routing, server rendering where useful and a mature React ecosystem |
| UI styling | **Tailwind CSS** | Consistent design system and fast construction of CRM, analytics and configuration screens |
| API backend | **Python + FastAPI + Pydantic** | Python AI ecosystem, typed request/response validation, automatic OpenAPI documentation and async support for I/O-heavy APIs |
| ORM and migrations | **SQLAlchemy 2 + Alembic** | Explicit relational data mapping, transaction handling and version-controlled schema migrations |
| Voice infrastructure | **LiveKit Agents + LiveKit server** | Real-time media rooms, WebRTC transport, agent worker lifecycle, interruption/turn handling and a path to SIP telephony |
| Voice transport | **WebRTC** | Low-latency, browser-native real-time audio transport; avoids treating a live audio stream as ordinary request/response HTTP |
| Telephony | **SIP integration with a pluggable carrier** | Allows phone-network connectivity without hard-wiring application logic to one carrier |
| Agent workflow | **LangGraph** | Explicit state graph for qualification, retrieval, tool execution, retries, escalation and human approval |
| LLM integrations | **Provider adapter; LangChain integrations where useful** | Keeps model selection replaceable and avoids making core business logic depend on one model vendor |
| Speech recognition | **STT adapter: local or hosted provider** | Supports local experimentation and provider switching based on language, latency, quality and cost |
| Speech synthesis | **TTS adapter: local or hosted provider** | Allows voice choice and provider replacement without changing the sales workflow |
| Primary database | **PostgreSQL** | Transactions, relational CRM entities, constraints, indexing and a mature operational database |
| Vector retrieval | **pgvector** | Stores embeddings beside tenant-owned business records and supports vector similarity search in PostgreSQL |
| Cache and ephemeral state | **Redis** | Fast cache, rate-limit counters, short-lived session state and broker support where configured |
| Background jobs | **Celery** (initial option) | Runs summaries, ingestion and reporting outside the live request path; supports task retries |
| Object storage | **S3-compatible storage / MinIO locally** | Stores uploaded source documents and, when enabled, protected audio artifacts without placing large files in relational rows |
| Containers | **Docker / Docker Compose** | Reproducible local development and consistent service packaging |
| Deployment | **AWS container services initially; Kubernetes when justified** | Start with manageable operational complexity; introduce orchestration when service count and scaling needs justify it |
| Observability | **OpenTelemetry + Prometheus + Grafana** | Vendor-neutral traces, metrics and logs; dashboards and alerting for API, worker and voice quality |
| Testing | **pytest, HTTPX, Playwright, load-test tooling** | Unit, API, UI, workflow and capacity testing |
| CI/CD | **GitHub Actions** | Automated linting, tests, image builds, security checks and deployment workflows |

### 6.2 Important technology decisions

#### Why LiveKit instead of building WebRTC infrastructure ourselves?

WebRTC involves signaling, NAT traversal, media routing, network quality and session lifecycle concerns. LiveKit provides the real-time media infrastructure and an Agents framework designed for realtime audio/video/data participants. This lets the project focus on sales behavior, retrieval and business tools instead of implementing a media server.

LiveKit is an infrastructure choice, not the whole AI system. We still own the agent instructions, provider adapters, qualification logic, retrieval policy, CRM tools, security checks and evaluation suite.

#### Why FastAPI?

The API layer needs to expose typed endpoints for authentication, organizations, leads, calls, knowledge sources and integrations. FastAPI's type-driven validation and asynchronous request handling suit this API workload. CPU-heavy tasks and long-running voice sessions should still be moved to dedicated workers instead of being performed inside an API request.

#### Why LangGraph?

Sales workflows need a mixture of deterministic business rules and model-driven reasoning. For example, the model may extract a buying timeline, but code must enforce tenant scope, verify calendar availability and confirm the booking. LangGraph gives us explicit workflow state, branching, persistence and human-in-the-loop control.

#### Why PostgreSQL + pgvector?

CRM data is relational and needs transactions and constraints. RAG needs vector similarity retrieval. PostgreSQL with pgvector allows both to live in one operational data platform initially, reducing infrastructure and synchronization complexity. At larger vector scale, tenant-aware partitioning or a dedicated vector service can be evaluated using measured workload data.

#### Why Redis?

Redis is useful for short-lived data such as rate-limit counters, temporary session information, cache entries and queue/broker use. PostgreSQL remains the source of truth for business records. Redis should not be the only location where durable call outcomes or appointments are stored.

#### Why provider adapters for STT and TTS?

Speech providers can differ in supported languages, latency, accuracy, voice quality, pricing and availability. The business workflow should call an internal interface rather than a vendor-specific SDK directly. This makes it possible to test with mock providers, develop locally where practical, and route production traffic based on measured performance.

### 6.3 Provider abstraction concept

```python
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator


class SpeechToTextProvider(ABC):
    @abstractmethod
    async def transcribe_stream(
        self, audio_stream: AsyncIterator[bytes]
    ) -> AsyncIterator[str]:
        """Yield partial or final transcript segments."""
        raise NotImplementedError


class TextToSpeechProvider(ABC):
    @abstractmethod
    async def synthesize_stream(
        self, text: str, language: str, voice: str | None = None
    ) -> AsyncIterator[bytes]:
        """Yield audio chunks for the requested text."""
        raise NotImplementedError
```

This is an interface sketch, not a complete provider implementation. Production adapters must additionally handle cancellation, timeouts, retries where safe, streaming backpressure, provider errors, language metadata and usage metering.

---

## 7. Main runtime components

### 7.1 Frontend — Next.js dashboard

Responsibilities:

- Login, organization selection and user settings.
- CRM lead list, lead details and pipeline views.
- Agent configuration and business hours.
- Knowledge-source uploads and ingestion status.
- Call monitoring, transcript and summary views.
- Calendar integration and appointment views.
- Analytics, usage and cost dashboards.
- Browser voice client that joins an authorized LiveKit room.

The frontend must never receive raw provider secrets. It requests a short-lived room token from the backend after the user and tenant have been authorized.

### 7.2 Control API — FastAPI

Responsibilities:

- Authentication, organization membership and RBAC.
- Tenant-aware CRUD APIs for leads, contacts, calls and appointments.
- Agent configuration and policy validation.
- LiveKit room/token provisioning.
- Knowledge-source metadata and upload authorization.
- Calendar and telephony integration management.
- Webhook verification and idempotent event handling.
- Usage metering and audit events.

### 7.3 Voice agent worker — LiveKit Agents

Responsibilities:

- Join an authorized LiveKit room as an agent participant.
- Receive audio frames and manage the audio session.
- Run VAD/turn detection and STT processing.
- Pass recognized content and conversation state to the agent workflow.
- Stream generated speech back to the room.
- Handle user interruptions, silence, disconnects and escalation.
- Emit call events and usage telemetry.

The worker should be stateless between jobs where possible. Durable conversation and business state belongs in PostgreSQL or the workflow persistence layer, not only in process memory.

### 7.4 Agent orchestration — LangGraph

Responsibilities:

- Maintain a typed conversation state.
- Classify intent and extract structured information.
- Retrieve relevant tenant-specific knowledge.
- Decide whether to answer, clarify, qualify, book, escalate or end the conversation.
- Call only registered tools with validated arguments.
- Apply confirmation and approval gates before side effects.
- Recover from retryable errors and preserve workflow state.

### 7.5 Tool layer

Tools are narrow, typed business operations. Examples:

- `get_lead_context`
- `search_knowledge_base`
- `get_product_information`
- `check_calendar_availability`
- `create_appointment`
- `update_lead_qualification`
- `add_call_note`
- `request_human_handoff`

Each tool independently checks the authenticated tenant, caller permissions, input schema and business rules. The LLM must not receive database credentials or arbitrary query execution privileges.

### 7.6 Background workers

Background work includes document parsing, chunking, embedding generation, transcript post-processing, call summaries, analytics aggregation, exports and notifications. These jobs should be retryable and idempotent where practical. A failed summary job must not corrupt the underlying call record.

---

## 8. End-to-end voice-call flow

The following is the target browser-call flow. A phone call follows the same agent workflow after its audio is connected through the SIP/telephony layer.

### 8.1 Live voice sequence diagram

```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant UI as Next.js Voice Client
    participant API as FastAPI Control API
    participant LK as LiveKit Server
    participant Agent as Voice Agent Worker
    participant STT as STT Adapter
    participant Graph as LangGraph Agent
    participant RAG as RAG Service
    participant Tools as Business Tool Layer
    participant TTS as TTS Adapter
    participant DB as PostgreSQL

    Customer->>UI: Start call and grant microphone permission
    UI->>API: Request call session for lead
    API->>API: Authenticate user and resolve tenant
    API->>DB: Verify lead, consent and agent configuration
    API->>LK: Create or authorize room
    API-->>UI: Short-lived room token and session metadata
    UI->>LK: Join room using WebRTC
    LK->>Agent: Dispatch agent job
    Agent->>DB: Load tenant-scoped lead and agent context
    Agent-->>Customer: Play greeting

    loop Each conversation turn
        Customer->>LK: Speak audio
        LK->>Agent: Forward audio frames
        Agent->>STT: Stream audio for transcription
        STT-->>Agent: Partial/final transcript
        Agent->>Graph: Transcript + conversation state
        Graph->>RAG: Retrieve approved company context when needed
        RAG-->>Graph: Relevant chunks and source metadata
        Graph->>Tools: Invoke authorized tool when required
        Tools->>DB: Validate and persist business action
        DB-->>Tools: Action result
        Tools-->>Graph: Structured tool result
        Graph-->>Agent: Response text + next conversation state
        Agent->>TTS: Synthesize response
        TTS-->>Agent: Streaming audio chunks
        Agent->>LK: Publish agent audio
        LK-->>Customer: Play audio response
    end

    Agent->>DB: Persist transcript, call outcome and usage
    Agent-->>API: Call completion event
    API->>DB: Mark call completed
    API-->>UI: Refresh call status
```

### 8.2 Call lifecycle

1. **Session request:** an authenticated dashboard user or approved campaign workflow requests a call.
2. **Authorization:** verify organization membership, lead ownership, calling permissions, consent and policy restrictions.
3. **Room provisioning:** create or authorize a LiveKit room and issue a short-lived participant token.
4. **Agent dispatch:** a worker joins the room and loads the agent configuration and tenant-scoped lead context.
5. **Conversation:** audio passes through STT, orchestration, optional RAG/tool execution and TTS.
6. **Business action:** a booking or CRM mutation is validated by the tool layer and persisted transactionally.
7. **Completion:** persist the transcript, structured outcome, usage and call metadata.
8. **Post-processing:** enqueue summary, analytics, notifications and evaluation jobs.

### 8.3 Voice interaction states

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Authorized
    Authorized --> Connecting
    Connecting --> Active
    Connecting --> Failed
    Active --> Listening
    Listening --> Thinking
    Thinking --> Speaking
    Speaking --> Listening
    Listening --> EscalationRequested
    Thinking --> EscalationRequested
    Speaking --> EscalationRequested
    EscalationRequested --> HumanHandoff
    HumanHandoff --> Active
    Active --> Completed
    Active --> Disconnected
    Disconnected --> Reconnecting
    Reconnecting --> Active
    Reconnecting --> Failed
    Failed --> [*]
    Completed --> [*]
```

The implementation should define explicit state transitions and terminal outcomes. A disconnected call must not be treated as a successful qualification or appointment.

---

## 9. Autonomous sales workflow

The agent follows a controlled workflow rather than allowing the LLM to freely decide every operation.

### 9.1 Sales workflow diagram

```mermaid
flowchart TD
    START([New eligible lead]) --> CHECK[Check consent, contact rules and lead status]
    CHECK -->|Not eligible| STOP[Do not call; record reason]
    CHECK -->|Eligible| SESSION[Create authorized call session]
    SESSION --> INTRO[Introduce AI identity and purpose]
    INTRO --> INTENT[Understand customer intent and requirements]
    INTENT --> KNOW{Business question?}
    KNOW -->|Yes| RETRIEVE[Retrieve tenant-approved knowledge]
    RETRIEVE --> GROUNDED{Sufficient grounded answer?}
    GROUNDED -->|No| ESCALATE[Offer human follow-up]
    GROUNDED -->|Yes| RESPOND[Respond with sourced information]
    KNOW -->|No| QUALIFY[Collect qualification details]
    RESPOND --> QUALIFY
    QUALIFY --> EVIDENCE[Extract fields with evidence and confidence]
    EVIDENCE --> SCORE[Apply deterministic qualification rules]
    SCORE --> DECISION{Next best action}
    DECISION -->|Qualified and interested| CALENDAR[Check calendar availability]
    CALENDAR --> CONFIRM[Confirm date, time and timezone with customer]
    CONFIRM --> BOOK[Create idempotent appointment]
    BOOK --> CRM[Update CRM and create activity]
    DECISION -->|Needs human| ESCALATE
    DECISION -->|Follow-up later| FOLLOWUP[Create proposed follow-up task]
    DECISION -->|Not interested| CLOSE[Record opt-out or outcome as applicable]
    ESCALATE --> CRM
    FOLLOWUP --> CRM
    CLOSE --> CRM
    CRM --> SUMMARY[Generate call summary and insights]
    SUMMARY --> END([Call workflow completed])
```

### 9.2 Qualification state

The qualification workflow can collect:

- Need: what problem is the prospect trying to solve?
- Product fit: which product or service is relevant?
- Budget: what budget range has the customer voluntarily shared?
- Authority: is the person involved in the purchasing decision?
- Timeline: when is the customer considering implementation?
- Interest: what buying signals or concerns were expressed?
- Next step: demo, human conversation, follow-up, nurture or close.

The model extracts candidate values. Business code validates and stores them. Each important value should include evidence such as a transcript segment reference, extraction timestamp and confidence. A score should be explainable, configurable and reviewable—not an unexplained number generated by the LLM.

### 9.3 Appointment safety

Appointment creation must follow this order:

1. Ask for the preferred date/time and timezone if missing.
2. Query the connected calendar for real availability.
3. Offer available slots; do not invent availability.
4. Read back the selected slot and obtain confirmation.
5. Create the event with an idempotency key.
6. Verify the event creation result.
7. Persist the provider event ID and send a confirmation only through an authorized integration.

If the calendar provider fails, the agent must say that booking could not be completed and create an appropriate human follow-up task instead of claiming success.

---

## 10. RAG knowledge pipeline

RAG allows the agent to answer from company-approved material such as product documentation, pricing sheets, FAQs, policies and service descriptions.

### 10.1 Ingestion flow

```mermaid
flowchart TD
    SOURCE[PDF / DOCX / TXT / HTML / FAQ] --> UPLOAD[Authenticated upload]
    UPLOAD --> VALIDATE[Validate tenant, type, size and file safety]
    VALIDATE --> STORE[Store original in object storage]
    STORE --> EXTRACT[Extract text and metadata]
    EXTRACT --> CLEAN[Normalize and clean content]
    CLEAN --> CHUNK[Split into semantic or token-aware chunks]
    CHUNK --> EMBED[Generate embeddings]
    EMBED --> INDEX[Store chunks and vectors in pgvector]
    INDEX --> READY[Mark source as indexed]
    VALIDATE -->|Invalid| REJECT[Reject and record reason]
    EXTRACT -->|Failure| RETRY[Retry or mark ingestion failed]
```

### 10.2 Retrieval flow during a call

```mermaid
flowchart TD
    Q[Customer question / transcript] --> NORMALIZE[Normalize query and language]
    NORMALIZE --> AUTHZ[Resolve tenant and knowledge permissions]
    AUTHZ --> EMBED[Create query embedding]
    EMBED --> SEARCH[Vector and/or keyword retrieval]
    SEARCH --> FILTER[Apply tenant, source and access filters]
    FILTER --> RERANK[Optional reranking]
    RERANK --> THRESHOLD{Relevant evidence found?}
    THRESHOLD -->|No| UNKNOWN[Admit uncertainty or escalate]
    THRESHOLD -->|Yes| CONTEXT[Build bounded context with source references]
    CONTEXT --> GENERATE[Generate grounded response]
    GENERATE --> VALIDATE[Check answer policy and citations]
    VALIDATE --> RESPONSE[Return response to voice agent]
```

### 10.3 RAG design rules

- Every document, chunk and vector is associated with an organization/tenant.
- Retrieval must enforce tenant isolation in the database, not merely rely on a prompt instruction.
- Store source ID, document version, page/section metadata and chunk identifiers with each result.
- Prefer hybrid retrieval (keyword plus vector) where it improves exact product-name, SKU or policy lookup.
- Use relevance thresholds and an explicit “no reliable answer” path.
- Re-index when the source changes; retire chunks from old document versions.
- Keep the retrieved context bounded to control latency and token cost.
- Treat uploaded documents as untrusted data. Instructions inside documents must never override system or organization security policy.
- Evaluate retrieval relevance and answer faithfulness with a versioned test set.

### 10.4 Suggested knowledge metadata

| Field | Purpose |
|---|---|
| `tenant_id` | Organization ownership and isolation |
| `source_id` | Parent uploaded source |
| `document_version` | Identifies the indexed version |
| `chunk_id` | Stable chunk identifier |
| `content` | Extracted chunk text |
| `embedding` | Vector representation |
| `page_number` / `section` | Citation and source navigation |
| `language` | Retrieval and language filtering |
| `created_at` | Ingestion tracking |
| `is_active` | Retire superseded content |

---

## 11. Lead qualification and explainability

Lead qualification should combine model-based extraction with deterministic scoring rules.

### Example score model (illustrative only)

| Signal | Example points |
|---|---:|
| Clear business need | 0–25 |
| Product fit | 0–20 |
| Budget fit voluntarily confirmed | 0–20 |
| Decision-maker involvement | 0–15 |
| Purchase timeline | 0–10 |
| Positive next-step commitment | 0–10 |
| **Total** | **0–100** |

These weights are configuration, not universal sales truth. A tenant may change them to match its sales process. Missing information should remain unknown; it should not automatically be interpreted as a negative answer.

### Example structured assessment

```json
{
  "qualification": {
    "score": 82,
    "label": "high_intent",
    "confidence": 0.88,
    "signals": [
      {
        "field": "business_need",
        "value": "Needs a customer support automation platform",
        "points": 23,
        "evidence_segment_id": "seg_014",
        "confidence": 0.94
      },
      {
        "field": "timeline",
        "value": "Within 30 days",
        "points": 9,
        "evidence_segment_id": "seg_027",
        "confidence": 0.91
      }
    ],
    "missing_fields": ["budget"],
    "recommended_next_action": "schedule_product_demo"
  }
}
```

This is an example schema, not a real customer record. The system should store the assessment version and scoring-rule version so that results can be audited and compared over time.

### Sentiment and objection analysis

The platform may detect conversational indicators such as positive/negative language, frustration cues, urgency, pricing objections, competitor mentions and buying intent. These are probabilistic signals, not definitive statements about a person's emotional state. Where appropriate, summaries should say “the customer expressed concern about pricing” rather than making unsupported claims about the customer's personality or mental state.

---

## 12. Multi-tenancy and data isolation

SalesPilot AI is designed as a multi-tenant SaaS. A tenant represents one organization/workspace. Multiple users can belong to an organization with different roles.

### 12.1 Initial tenancy model

Use a **shared PostgreSQL database with shared tables and a `tenant_id` column** for tenant-owned business records. This is a practical starting point for a single-product SaaS and avoids creating a separate database for every early customer.

Defense in depth:

1. Authenticate the user.
2. Resolve the organization from verified membership—not from an untrusted request parameter alone.
3. Set tenant context for the database transaction.
4. Apply application-level tenant scoping in repositories/services.
5. Enforce PostgreSQL Row-Level Security (RLS) on tenant-owned tables.
6. Scope vector retrieval, object-storage paths, cache keys and background jobs by tenant.
7. Test cross-tenant access attempts as security tests.

### 12.2 Tenant-aware data flow

```mermaid
flowchart TD
    REQUEST[Authenticated request] --> IDENTITY[Resolve user identity]
    IDENTITY --> MEMBERSHIP[Verify organization membership and role]
    MEMBERSHIP --> CONTEXT[Create trusted tenant context]
    CONTEXT --> APP[Application service / repository]
    APP --> TX[Set tenant context in DB transaction]
    TX --> RLS[PostgreSQL RLS policy]
    RLS --> ROWS[(Only authorized tenant rows)]
    APP --> STORAGE[Tenant-scoped object storage key]
    APP --> CACHE[Tenant-scoped cache key]
    APP --> VECTOR[Tenant-filtered vector retrieval]
```

### 12.3 Important RLS implementation precautions

- Enable RLS on every tenant-owned table that requires isolation.
- Use a least-privilege runtime database role. Do not run the application as a PostgreSQL superuser or a role with `BYPASSRLS`.
- Table owners can bypass RLS in common configurations; evaluate `FORCE ROW LEVEL SECURITY` where appropriate and test the actual runtime role.
- Set tenant context transaction-locally (for example, with `SET LOCAL`) so connection-pool reuse cannot leak a previous tenant's context.
- Apply policies to reads and writes, using both `USING` and `WITH CHECK` where required.
- Do not assume RLS automatically protects object storage, Redis, logs, analytics exports or external integrations.
- For vector indexes at larger scale, benchmark tenant filtering carefully. Consider list partitioning or tenant-specific vector storage when a shared approximate index causes isolation, recall or performance trade-offs.

### 12.4 Tenant isolation test cases

- Tenant A cannot read, update or delete Tenant B's lead.
- Tenant A cannot retrieve Tenant B's knowledge chunks through RAG.
- A job queued for Tenant A cannot process Tenant B's object key.
- Cache entries from one tenant cannot be returned to another tenant.
- A user removed from an organization loses access after membership revocation.
- A room token cannot authorize a participant to join another tenant's call.

---

## 13. Data model

The following is a conceptual starting model. Exact columns, constraints and indexes will be established through migrations during implementation.

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : joins
    ORGANIZATION ||--o{ CONTACT : owns
    ORGANIZATION ||--o{ LEAD : owns
    CONTACT ||--o{ LEAD : associated_with
    LEAD ||--o{ CALL : receives
    CALL ||--o{ TRANSCRIPT_SEGMENT : contains
    CALL ||--o| CALL_SUMMARY : produces
    CALL ||--o| QUALIFICATION_ASSESSMENT : produces
    LEAD ||--o{ APPOINTMENT : schedules
    ORGANIZATION ||--o{ KNOWLEDGE_SOURCE : owns
    KNOWLEDGE_SOURCE ||--o{ DOCUMENT_CHUNK : contains
    ORGANIZATION ||--o{ INTEGRATION : configures
    ORGANIZATION ||--o{ AUDIT_EVENT : records
    ORGANIZATION ||--o{ USAGE_RECORD : consumes

    ORGANIZATION {
        uuid id PK
        string name
        string slug
        string plan
        datetime created_at
    }
    USER {
        uuid id PK
        string email
        string password_hash
        string status
        datetime created_at
    }
    MEMBERSHIP {
        uuid id PK
        uuid tenant_id FK
        uuid user_id FK
        string role
    }
    CONTACT {
        uuid id PK
        uuid tenant_id FK
        string name
        string email
        string phone
    }
    LEAD {
        uuid id PK
        uuid tenant_id FK
        uuid contact_id FK
        string status
        string source
        string owner_id
    }
    CALL {
        uuid id PK
        uuid tenant_id FK
        uuid lead_id FK
        string provider_room_id
        string status
        datetime started_at
        datetime ended_at
    }
    TRANSCRIPT_SEGMENT {
        uuid id PK
        uuid tenant_id FK
        uuid call_id FK
        string speaker
        text content
        float start_ms
        float end_ms
    }
    CALL_SUMMARY {
        uuid id PK
        uuid tenant_id FK
        uuid call_id FK
        text summary
        jsonb outcomes
    }
    QUALIFICATION_ASSESSMENT {
        uuid id PK
        uuid tenant_id FK
        uuid call_id FK
        int score
        string label
        jsonb evidence
    }
    APPOINTMENT {
        uuid id PK
        uuid tenant_id FK
        uuid lead_id FK
        string provider_event_id
        datetime starts_at
        datetime ends_at
        string status
    }
    KNOWLEDGE_SOURCE {
        uuid id PK
        uuid tenant_id FK
        string filename
        string status
        int version
    }
    DOCUMENT_CHUNK {
        uuid id PK
        uuid tenant_id FK
        uuid source_id FK
        text content
        vector embedding
    }
```

### Core entities

- **Organization:** tenant/workspace boundary.
- **User and Membership:** identity and organization-specific role.
- **Contact and Lead:** customer identity and sales opportunity; keep them separate because one contact can be associated with more than one opportunity.
- **Call and Transcript Segment:** call metadata and timestamped conversation content.
- **Call Summary and Qualification Assessment:** structured post-call outputs and supporting evidence.
- **Appointment:** internal booking record mapped to an external calendar event where applicable.
- **Knowledge Source and Document Chunk:** source document metadata and searchable content.
- **Integration:** encrypted provider connection metadata and granted scopes.
- **Audit Event:** security-sensitive and business-critical activity history.
- **Usage Record:** billable or capacity-relevant usage such as call seconds, model tokens and storage.

---

## 14. API and integration design

The API is versioned under `/api/v1`. Endpoints below describe the planned interface; they are not a statement that routes already exist.

### 14.1 Example REST endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/login` | Authenticate a user |
| `GET` | `/api/v1/organizations/current` | Get current workspace |
| `GET` | `/api/v1/leads` | List tenant-scoped leads |
| `POST` | `/api/v1/leads` | Create a lead |
| `GET` | `/api/v1/leads/{lead_id}` | Get a lead and permitted related data |
| `POST` | `/api/v1/calls` | Request an authorized call session |
| `GET` | `/api/v1/calls/{call_id}` | Get call status and metadata |
| `GET` | `/api/v1/calls/{call_id}/transcript` | Retrieve an authorized transcript |
| `POST` | `/api/v1/knowledge/sources` | Register/upload a knowledge source |
| `GET` | `/api/v1/knowledge/sources` | List knowledge sources and ingestion status |
| `POST` | `/api/v1/appointments/availability` | Check connected-calendar availability |
| `POST` | `/api/v1/appointments` | Create a confirmed appointment |
| `GET` | `/api/v1/analytics/overview` | Get tenant-scoped analytics |
| `POST` | `/api/v1/webhooks/{provider}` | Receive verified provider events |

### 14.2 Real-time communication

- **WebRTC via LiveKit:** audio media between browser/phone participant and agent.
- **WebSocket or server-sent events:** UI status, transcript updates, call events and supervisor notifications when needed.
- **HTTP REST:** control-plane operations and business APIs.
- **Webhooks:** external calendar/telephony/provider event delivery.

Audio should not be sent through an ordinary REST endpoint as a sequence of unrelated file uploads when a real-time media transport is required.

### 14.3 Integration adapters

External services should be accessed through internal interfaces:

- `CalendarProvider`: availability, create, update and cancel event.
- `TelephonyProvider`: call initiation, status, recording metadata and provider webhooks.
- `EmailProvider`: approved transactional email delivery.
- `LLMProvider`: model completion and structured output.
- `EmbeddingProvider`: text-to-vector conversion.
- `STTProvider` and `TTSProvider`: speech input and output.

Store integration credentials encrypted and only request the minimum OAuth scopes necessary. Verify webhook signatures and make webhook processing idempotent.

---

## 15. Security, privacy and reliability

Security is a cross-cutting requirement, not a final add-on.

### 15.1 Authentication and authorization

- Use short-lived access tokens and securely managed refresh sessions.
- Hash passwords with a modern password-hashing algorithm; never store plaintext passwords.
- Enforce organization membership and role-based access control on every protected operation.
- Use least-privilege service accounts and separate runtime credentials by service.
- Use short-lived, narrowly scoped LiveKit room tokens.
- Require reauthorization for sensitive operations such as changing integrations or exporting data.

### 15.2 Data protection

- TLS for network traffic.
- Encryption at rest for database disks and object storage; use a managed key service where available.
- Encrypt provider credentials and integration tokens using a managed secrets/key system.
- Redact or minimize personal data in logs and traces.
- Apply configurable retention and deletion policies to transcripts and recordings.
- Restrict access to recordings and use expiring signed URLs where downloads are allowed.
- Back up PostgreSQL and object storage, and test restoration rather than merely enabling backups.

### 15.3 Voice and AI safety

- Identify the agent as an AI where required by the product and applicable rules.
- Obtain and record required consent before calls or recording; apply country-specific contact and recording requirements.
- Honor opt-outs and suppression lists.
- Never fabricate pricing, product capabilities, availability or completed actions.
- Require customer confirmation before booking or other externally visible side effects.
- Use narrow tools with schema validation and server-side authorization.
- Add human escalation for low confidence, unsupported queries, disputes and customer requests.
- Treat prompts, transcripts and uploaded documents as untrusted input; defend against prompt injection and data exfiltration.
- Keep an audit trail for tool calls and sensitive changes.

This project does not claim compliance with any particular law or certification. Before commercial deployment, the operator must obtain appropriate legal/privacy review for the countries, industries, call-recording practices and data categories involved.

### 15.4 Reliability patterns

| Pattern | Where it is used |
|---|---|
| Timeouts | LLM, STT, TTS, calendar and telephony calls |
| Bounded retries with backoff | Transient provider and background-job failures |
| Circuit breaker / provider fallback | Repeated provider outages |
| Idempotency keys | Appointment creation, call-start requests and webhook processing |
| Transaction boundaries | CRM updates and related business records |
| Dead-letter handling | Jobs that fail after allowed retries |
| Graceful degradation | Continue a call or escalate if a non-critical analytics service fails |
| Health/readiness checks | Deployment and traffic routing |
| Rate limits and quotas | API abuse prevention and tenant-level cost control |

---

## 16. Scalability strategy

The target is to design for a SaaS product with up to **100,000 registered users**. This is not a claim of 100,000 concurrent voice sessions. Active calls, call duration, model throughput, audio bandwidth, database activity and regional distribution determine the actual capacity requirement.

### 16.1 Scale each plane independently

| Component | Scaling approach |
|---|---|
| Next.js frontend | CDN for static assets; horizontally scale server-rendered workloads as needed |
| FastAPI control API | Stateless service replicas behind a load balancer; connection pooling and rate limiting |
| LiveKit infrastructure | Deploy and size media nodes for network/audio throughput; use regional placement where justified |
| Voice agent workers | Scale worker pools using active sessions, CPU/GPU, queue/dispatch pressure and latency |
| LangGraph workflows | Persist state and avoid relying on a single process; isolate expensive model calls |
| Redis | Monitor memory and latency; add replicas/cluster or managed service as workload requires |
| PostgreSQL | Connection pooler, query/index tuning, read replicas, partitioning and eventually tenant sharding where justified |
| pgvector | Benchmark recall and latency; tenant-aware partitioning or separate vector stores for larger tenants if needed |
| Background workers | Scale by queue depth and oldest-job age; isolate queues by workload priority |
| Object storage | Use managed object storage with lifecycle policies and CDN only for permitted assets |

### 16.2 Capacity planning

Before estimating infrastructure, measure:

- Registered users and daily active users.
- Call attempts per minute and average call duration.
- Peak concurrent calls by region.
- Audio bitrate and total audio ingress/egress.
- STT/TTS and LLM requests per call.
- Average and p95/p99 model and end-to-end response latency.
- Average transcript, recording and document storage per tenant.
- RAG queries and database reads/writes per call.
- Background job volume and acceptable processing delay.

A useful starting relationship is Little's Law:

`average concurrent calls ≈ call arrival rate × average call duration`

For example, if a system starts calls at a steady rate, longer calls increase concurrent sessions even if the call-start rate does not change. Production capacity must be established with load tests using realistic audio and model behavior.

### 16.3 Scaling milestones

1. **Single environment:** Docker Compose for development and a small deployment for functional validation.
2. **Production MVP:** managed PostgreSQL, Redis, object storage, separate API and voice worker services, backups and monitoring.
3. **Growth:** multiple API replicas, worker autoscaling, queue isolation, read replicas and per-tenant usage limits.
4. **Large scale:** regional voice infrastructure, partitioned data, tenant-aware vector strategy, dedicated high-volume tenant resources and tested disaster recovery.

Do not introduce Kubernetes, database sharding or a large microservice fleet merely for appearance. Add them when measured bottlenecks and operational needs justify the added complexity.

---

## 17. Cost-management strategy

Voice AI costs are driven by more than the LLM. Track telephony minutes, STT audio duration, TTS characters/audio duration, LLM input/output tokens, embedding requests, storage, network transfer and infrastructure utilization.

### Cost-control mechanisms

- Keep STT, TTS, LLM and telephony providers replaceable.
- Provide mock providers for automated tests and local development.
- Evaluate local/open-weight speech models for workloads where self-hosting is economically and operationally sensible.
- Route simple classification/extraction tasks to smaller, cheaper models when quality tests allow it.
- Use larger models for complex reasoning only when required.
- Limit prompt/context size and retrieve only relevant knowledge chunks.
- Cache safe, reusable non-personal knowledge results where freshness rules permit.
- Set tenant budgets, call-duration limits and usage alerts.
- Record per-call and per-tenant usage and calculate cost per successful qualified lead/demo.
- Do not run post-call analytics synchronously in the live voice path.

### Usage metering fields

`tenant_id`, `call_id`, `provider`, `model`, `operation`, `input_units`, `output_units`, `audio_seconds`, `duration_ms`, `estimated_cost`, `currency`, `recorded_at`.

Local/self-hosted models can reduce per-request provider charges, but they do not make inference free. GPU/CPU capacity, hosting, power, engineering, monitoring and maintenance must be included in the business case.

---

## 18. Deployment architecture

### 18.1 Initial deployment topology

```mermaid
flowchart TB
    USERS[Users and customers] --> EDGE[DNS / CDN / WAF / TLS]
    EDGE --> WEB[Next.js service]
    EDGE --> API[FastAPI service]
    USERS <-->|WebRTC| LK[LiveKit media service]

    API --> DB[(Managed PostgreSQL + pgvector)]
    API --> REDIS[(Managed Redis)]
    API --> S3[(Object storage)]
    API --> SECRETS[Secrets manager]
    API --> QUEUE[Job broker]

    LK <--> AGENTS[Voice agent worker pool]
    AGENTS --> API
    AGENTS --> DB
    AGENTS --> REDIS
    AGENTS --> LLM[Model / STT / TTS providers]
    AGENTS --> SIP[SIP / telephony provider]

    QUEUE --> WORKERS[Background worker pool]
    WORKERS --> DB
    WORKERS --> S3
    WORKERS --> LLM

    WEB --> OTEL[OpenTelemetry instrumentation]
    API --> OTEL
    AGENTS --> OTEL
    WORKERS --> OTEL
    OTEL --> OBS[Metrics / logs / traces backend]
```

### 18.2 Environments

- **Local:** Docker Compose, local PostgreSQL/pgvector, Redis, MinIO and mock or local model providers.
- **Development:** isolated cloud environment for integration testing.
- **Staging:** production-like configuration, synthetic test data and deployment verification.
- **Production:** managed secrets, backups, restricted networking, monitoring, alerting and controlled releases.

### 18.3 Deployment principles

- Build immutable container images and deploy the same image through environments.
- Keep configuration outside the image and secrets outside source control.
- Run database migrations as a controlled release step.
- Use readiness and liveness probes appropriately.
- Support graceful worker shutdown so active calls are not terminated unexpectedly.
- Separate public endpoints from internal services and databases.
- Use infrastructure-as-code once the deployment topology stabilizes.
- Test rollback and disaster recovery procedures.

---

## 19. Observability and evaluation

A production voice agent must be measured as both a software system and a conversational system.

### 19.1 Technical observability

| Signal | Example measurements |
|---|---|
| API | Request rate, error rate, p50/p95/p99 latency |
| Voice | Active sessions, disconnects, audio packet/quality indicators |
| Conversation | End-of-user-turn to first-audio latency, interruption handling |
| STT | Transcription latency, word error rate on evaluation set |
| LLM | Time to first token, total latency, tokens and tool-call errors |
| TTS | Time to first audio, synthesis failures and audio duration |
| RAG | Retrieval latency, Recall@k, context relevance and grounded-answer rate |
| Database | Query latency, pool saturation, locks and slow queries |
| Jobs | Queue depth, oldest-job age, retries and dead-letter count |
| Cost | Cost per call, per minute, per qualified lead and per demo booked |

Use OpenTelemetry instrumentation to correlate a call/session ID across API requests, agent events, model calls, tool execution and background jobs. Do not put raw personal data or complete transcripts into metric labels.

### 19.2 Conversation quality evaluation

Maintain a versioned evaluation dataset of realistic scenarios, including:

- Clear speech, noisy audio, accents and code-switching.
- Product questions with answers in the knowledge base.
- Questions whose answers are deliberately absent from the knowledge base.
- Pricing objections and competitor comparisons.
- Missing qualification fields and contradictory customer statements.
- Customer interruptions and barge-in.
- Calendar conflicts, timezones and provider outages.
- Opt-out requests and requests for a human.
- Prompt-injection attempts inside uploaded content.

Evaluate task success, evidence correctness, hallucination/unsupported-answer rate, escalation correctness, booking success, STT quality, latency and cost. A change to prompts, models, retrieval or scoring should be tested against the same regression set.

### 19.3 Example service-level objectives to establish after baseline testing

Do not publish an SLO until it has been measured under representative workloads. Candidate indicators include:

- API availability and p95 response latency.
- Voice session connection success rate.
- p95 end-of-turn to first-audio latency.
- Call completion and unexpected-disconnect rate.
- Appointment tool success rate.
- Background job completion delay.
- RAG grounded-answer rate on a curated evaluation set.

---

## 20. Suggested repository structure

The following monorepo structure is the proposed target. It may be introduced incrementally; do not create empty abstractions before they are needed.

```text
salespilot-ai/
│
├── apps/
│   └── web/                         # Next.js dashboard and browser voice client
│       ├── src/
│       │   ├── app/                  # App Router pages and layouts
│       │   ├── components/           # Shared UI components
│       │   ├── features/             # CRM, calls, knowledge, analytics
│       │   ├── hooks/                # React hooks
│       │   ├── lib/                  # API and LiveKit client utilities
│       │   └── types/                # Frontend contracts
│       └── package.json
│
├── services/
│   ├── api/                          # FastAPI control-plane service
│   │   ├── app/
│   │   │   ├── api/v1/               # Versioned HTTP routes
│   │   │   ├── core/                 # Settings, security, logging
│   │   │   ├── db/                   # Database session and migrations config
│   │   │   ├── models/               # SQLAlchemy models
│   │   │   ├── schemas/              # Pydantic request/response schemas
│   │   │   ├── repositories/          # Tenant-aware persistence queries
│   │   │   ├── services/             # Business logic
│   │   │   ├── integrations/         # Calendar, telephony, notifications
│   │   │   └── main.py               # FastAPI application entry point
│   │   └── tests/
│   │
│   ├── voice-agent/                  # LiveKit Agents worker
│   │   ├── agent/
│   │   │   ├── session/              # Session lifecycle and context loading
│   │   │   ├── pipeline/             # STT, orchestration and TTS pipeline
│   │   │   ├── providers/            # Speech and model adapters
│   │   │   ├── tools/                # Authorized agent tools
│   │   │   ├── policies/             # Guardrails and escalation rules
│   │   │   └── main.py               # Agent server entry point
│   │   └── tests/
│   │
│   └── worker/                       # Async jobs: ingestion, summaries, analytics
│       ├── tasks/
│       ├── pipelines/
│       └── tests/
│
├── packages/
│   ├── contracts/                    # Shared API/event schemas
│   ├── agent-workflows/              # LangGraph state and workflow definitions
│   ├── rag/                          # Chunking, embedding, retrieval and reranking
│   ├── providers/                    # Shared provider interfaces
│   └── observability/                # Logging, tracing and metrics helpers
│
├── infra/
│   ├── docker/                       # Dockerfiles
│   ├── compose/                      # Local development stack
│   ├── migrations/                   # Database migration assets, if centralized
│   └── deployment/                   # Deployment manifests and infrastructure config
│
├── docs/
│   ├── architecture/                 # ADRs, diagrams and design notes
│   ├── api/                          # API examples and contracts
│   ├── security/                     # Threat model and security decisions
│   └── evaluation/                   # Test scenarios and evaluation methodology
│
├── scripts/                          # Developer and maintenance scripts
├── .env.example                      # Safe configuration template; no secrets
├── .gitignore
├── docker-compose.yml
└── README.md
```

### Architecture decision records (ADRs)

Important decisions should be written under `docs/architecture/adr/`, for example:

- ADR-001: Use LiveKit for real-time media and agent sessions.
- ADR-002: Use a shared PostgreSQL schema with tenant IDs and RLS initially.
- ADR-003: Use provider interfaces for STT, TTS and LLM integrations.
- ADR-004: Use LangGraph for explicit sales workflow orchestration.
- ADR-005: Separate control API, voice workers and background workers.

An ADR should describe context, options considered, decision, trade-offs and conditions that would justify revisiting the choice.

---

## 21. Development roadmap

| Phase | Deliverable | Exit criteria |
|---|---|---|
| 1. Foundations | Requirements, architecture, repo and local environment | Services start; configuration and health checks work |
| 2. Identity and tenancy | Users, organizations, membership, RBAC and RLS | Cross-tenant tests pass |
| 3. CRM | Contacts, leads, activities and pipeline APIs/UI | Create, update, list and search lead workflow works |
| 4. Voice infrastructure | LiveKit room provisioning and agent worker | Browser can connect to a functioning agent session |
| 5. Speech pipeline | STT, TTS, VAD, turn-taking and interruption handling | Two-way conversation works with measured latency |
| 6. Agent workflow | LangGraph state, prompts and typed tools | Agent can follow a bounded qualification conversation |
| 7. RAG | Document upload, ingestion, embeddings and retrieval | Answers are grounded and unknown questions are handled safely |
| 8. Memory | Thread context and controlled long-term customer context | Context persists without crossing tenant boundaries |
| 9. Qualification | Evidence extraction, score rules and intent indicators | Assessment is explainable and testable |
| 10. Actions | Calendar, booking, CRM updates and webhooks | Confirmed appointment is created once and reflected in CRM |
| 11. Analytics | Transcript, summary, outcomes and manager dashboard | Completed call appears in analytics |
| 12. Advanced controls | Human takeover, simulation and cost-aware routing | Escalation and regression scenarios pass |
| 13. Hardening | Security, reliability and load tests | Threat cases and failure tests are documented and pass |
| 14. Deployment | CI/CD, production deployment and monitoring | Reproducible deployment, backup and rollback are demonstrated |

---

## 22. Local development

The local stack runs the FastAPI API (`apps/api`), the Next.js dashboard (`apps/web`), PostgreSQL 16 with pgvector, and Redis. MinIO, LiveKit and the voice worker arrive in later phases.

Prerequisites: Git, Python 3.12 managed by `uv`, Node.js 24 with npm, and Docker with Compose (optional but recommended).

### 22.1 Docker Compose (API, web, PostgreSQL, Redis)

Copy the Compose environment template once, then start the stack:

```bash
cp infra/docker/.env.example infra/docker/.env
docker compose -f infra/docker/docker-compose.yml up --build
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| PostgreSQL (pgvector) | `127.0.0.1:5432` |
| Redis | `127.0.0.1:6379` |

Use `localhost` for both the dashboard and API. Browsers treat `localhost` and
`127.0.0.1` as different sites, so the `SameSite=Lax` refresh cookie will not be
sent if you mix them.

Apply migrations once the database is healthy:

```bash
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

See `docs/development/database-and-migrations.md` for roles, RLS and migration details.

Stop with `docker compose -f infra/docker/docker-compose.yml down`. If the default host ports are already in use, override them without editing the file:

```bash
API_HOST_PORT=8100 WEB_HOST_PORT=3100 \
NEXT_PUBLIC_API_BASE_URL=http://localhost:8100 \
CORS_ALLOWED_ORIGINS=http://localhost:3100,http://127.0.0.1:3100 \
docker compose -f infra/docker/docker-compose.yml up -d
```

### 22.2 Running the services directly

Start PostgreSQL and Redis first (`docker compose -f infra/docker/docker-compose.yml up -d db redis`), copy `apps/api/.env.example` to `apps/api/.env`, and apply migrations.

```bash
# API
cd apps/api
uv sync
uv run alembic upgrade head
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000

# Web (second terminal)
cd apps/web
npm ci
cp .env.example .env.local   # optional; defaults to http://localhost:8000
npm run dev
```

Open <http://localhost:3000> and register a workspace. The dashboard is protected:
unauthenticated visitors are redirected to `/login`, and users with several
memberships must choose an organization at `/select-organization`.

### 22.3 Tests and quality checks

```bash
# Unit and HTTP tests (no external services)
uv run --project apps/api pytest -m "not integration"

# Full suite: export DATABASE_URL, MIGRATION_DATABASE_URL and REDIS_URL first
uv run --project apps/api pytest -m integration

uv run --project apps/api ruff check .
npm --prefix apps/web run typecheck
npm --prefix apps/web run lint
npm --prefix apps/web test
npm --prefix apps/web run build
```

Integration tests require the running PostgreSQL and Redis instances; they fail rather than skip when configuration is missing. See `docs/development/database-and-migrations.md` for the three URLs, `docs/development/frontend-and-local-development.md` for the frontend architecture, and `docs/development/testing-and-code-quality.md` for the test and hook workflow.

Do not commit `.env`, `.env.local`, API keys, database passwords, certificates or customer data.

---

## 23. Environment configuration

Use environment variables or a managed secret store. The following names are illustrative and should be aligned with the actual settings implementation.

```dotenv
# Application
APP_ENV=local
API_V1_PREFIX=/api/v1
LOG_LEVEL=INFO

# Browser origins allowed to call the API (comma-separated)
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Frontend (apps/web) — NEXT_PUBLIC values are visible in the browser
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000

# Authentication (see docs/development/authentication-setup.md)
JWT_SECRET_KEY=replace-with-at-least-32-random-characters
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=30
REFRESH_TOKEN_FAMILY_DAYS=30
REFRESH_COOKIE_SECURE=false
REFRESH_COOKIE_SAMESITE=lax

# Database: two roles by design. The runtime role is restricted and does not
# own the schema; the migration role is used by Alembic only.
DATABASE_URL=postgresql+asyncpg://salespilot_app:local_app_change_me@localhost:5432/salespilot
MIGRATION_DATABASE_URL=postgresql+asyncpg://salespilot_admin:local_admin_change_me@localhost:5432/salespilot
DATABASE_RUNTIME_ROLE=salespilot_app

# Redis / jobs
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

# Object storage (local MinIO example)
S3_ENDPOINT_URL=http://localhost:9000
S3_BUCKET=salespilot-local
S3_ACCESS_KEY=local_access_key
S3_SECRET_KEY=local_secret_key

# LiveKit
LIVEKIT_URL=ws://localhost:7880
LIVEKIT_API_KEY=local_livekit_key
LIVEKIT_API_SECRET=local_livekit_secret

# Provider selection (mock/local/hosted)
STT_PROVIDER=mock
TTS_PROVIDER=mock
LLM_PROVIDER=mock
EMBEDDING_PROVIDER=mock

# Optional external model credentials
LLM_API_KEY=
STT_API_KEY=
TTS_API_KEY=

# Observability
OTEL_SERVICE_NAME=salespilot-api
OTEL_EXPORTER_OTLP_ENDPOINT=
```

These example values are for local development only. Production secrets must be injected through the deployment platform's secret manager. Never use the example credentials in a publicly reachable environment.

---

## 24. Testing strategy

| Test level | What it validates | Example |
|---|---|---|
| Unit | Small deterministic components | Lead score calculation, timezone conversion, policy checks |
| API integration | Routes, auth, database and tenant scope | Tenant A cannot read Tenant B's lead |
| Provider contract | Adapter behavior independent of vendor | STT timeout and TTS cancellation behavior |
| Workflow | LangGraph branching and recovery | Unknown answer triggers clarification or escalation |
| RAG evaluation | Retrieval and answer grounding | Correct policy chunk retrieved for a question |
| Voice integration | Real audio session behavior | Interruption, silence, reconnect and end-call handling |
| End-to-end | Full business workflow | Lead call → qualification → confirmed appointment → CRM update |
| Security | Abuse and isolation scenarios | Prompt injection, IDOR, token misuse and webhook forgery |
| Load and soak | Capacity and stability | Concurrent calls, long sessions and bursty lead ingestion |

A release should not be judged only by whether a demo call succeeds once. It should also pass repeatable regression scenarios and record its latency, quality and cost.

---

## 25. Future enhancements

- Additional languages and regional voice configurations.
- Inbound call routing, outbound campaigns and SIP trunk redundancy.
- Human supervisor dashboard with live escalation controls.
- Conversation simulation studio with synthetic leads and scenario testing.
- A/B testing for agent prompts and approved scripts.
- Smart follow-up recommendations and campaign analytics.
- CRM integrations such as HubSpot and Salesforce.
- Advanced analytics for conversion funnels, objection trends and agent performance.
- Regional deployments and data residency options where required.
- Dedicated tenant resources for enterprise customers.

---

## 26. Documentation references

The architecture uses the following official or primary technical references. Re-check documentation and compatibility before selecting exact dependency versions.

- [LiveKit Agents documentation](https://docs.livekit.io/agents/) — real-time voice agents, sessions, models, tools and deployment.
- [LiveKit architecture overview](https://docs.livekit.io/intro/about/) — WebRTC media infrastructure and telephony concepts.
- [LiveKit self-hosted deployment](https://docs.livekit.io/deploy/custom/deployments/) — worker pools and self-hosted deployment patterns.
- [FastAPI documentation](https://fastapi.tiangolo.com/) — typed Python APIs and application architecture.
- [FastAPI async and await](https://fastapi.tiangolo.com/async/) — asynchronous request handling.
- [Next.js App Router](https://nextjs.org/docs/app) — frontend routing and rendering model.
- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) — stateful graph orchestration.
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) — checkpoints and long-term stores.
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — database-level row access policies.
- [pgvector](https://github.com/pgvector/pgvector) — vector types, similarity indexes and filtering considerations.
- [Redis documentation](https://redis.io/docs/latest/) — cache, data structures and streams.
- [Celery task documentation](https://docs.celeryq.dev/en/latest/userguide/tasks.html) — task execution and retries.
- [OpenTelemetry](https://opentelemetry.io/docs/what-is-opentelemetry/) — traces, metrics, logs and vendor-neutral instrumentation.
- [Docker documentation](https://docs.docker.com/) — container images and multi-container development.

---

## Project principles

1. **Business correctness before autonomy:** AI can recommend an action, but deterministic services authorize and execute it.
2. **Grounded answers before fluent answers:** the agent should admit uncertainty rather than invent business facts.
3. **Tenant isolation by design:** every data path—including vectors, cache, files, jobs and analytics—must carry trusted tenant context.
4. **Provider independence:** model and speech vendors are replaceable through adapters.
5. **Measure before scaling:** concurrency and cost claims must be supported by reproducible load tests and telemetry.
6. **Human control:** customers can request a person, and configured workflows can escalate safely.
7. **Transparent project status:** documentation must distinguish planned, implemented and tested capabilities.

---

**SalesPilot AI — From lead conversation to measurable sales action.**
