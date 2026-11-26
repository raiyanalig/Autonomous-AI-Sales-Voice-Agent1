# Project Overview — SalesPilot AI

## Vision

**SalesPilot AI** is an enterprise SaaS platform designed to automate inbound and outbound sales conversations, qualify leads against structured business criteria, schedule discovery appointments, and maintain an intelligent CRM powered by Generative AI and Agentic AI.

## Core Capabilities (Target Roadmap)

1. **Autonomous Voice & Chat Sales Conversations**: Natural-language conversations enabled by Speech-to-Text (STT), Text-to-Speech (TTS), and LLMs (Gemini / OpenAI).
2. **Retrieval-Augmented Generation (RAG)**: Grounded product, pricing, and objection-handling answers backed by vector embeddings in `pgvector`.
3. **Agentic Business Tools**: Autonomous lead scoring, BANT qualification, and calendar appointment booking.
4. **Intelligent CRM Dashboard**: Real-time visibility into call volume, lead qualification, scheduled appointments, and conversion performance.

## Module 1 Scope (Current Milestone)

Module 1 establishes the production-ready architectural foundation before adding database persistence or AI capabilities:

- Clean monorepo directory separation (`frontend/`, `backend/`, `architecture/`, `documentation/`).
- Responsive enterprise React dashboard with clearly labelled demo KPI metrics.
- Modular FastAPI backend with environment config, CORS, structured logging, exception handling, Pydantic schemas, Swagger UI, and `GET /api/v1/health`.
- End-to-end frontend-to-backend health verification with graceful error handling.
