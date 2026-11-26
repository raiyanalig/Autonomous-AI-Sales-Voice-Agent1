# Module 4: LLM Integration & Conversational AI — Complete Guide

This guide explains how **SalesPilot AI** integrates a real Large Language Model (**Google Gemini** via the official `google-genai` SDK), persists conversations in PostgreSQL, enforces structured output, handles provider failures safely, and connects to the React chat interface.

---

## Part 1: Core AI Concepts (Beginner-Friendly)

### 1. What Is an LLM?
A **Large Language Model (LLM)** is a neural network trained on massive amounts of text to understand language patterns, reason over instructions, and generate coherent responses. In SalesPilot AI, the LLM acts as our conversational sales representative.

### 2. What Is Generative AI?
**Generative AI** refers to AI models that create new content—such as text replies, summaries, or structured JSON—rather than only classifying or scoring existing rows.

### 3. What Is Prompt Engineering?
**Prompt engineering** is the practice of crafting clear instructions, constraints, and examples so an LLM behaves reliably. In `backend/app/ai/prompts.py`, our prompt instructs SalesPilot AI to ask thoughtful discovery questions (team size, business problem) while strictly forbidding invented prices or fake bookings.

### 4. System Prompts vs. User Prompts
- **System Prompt**: Hidden developer-controlled instructions (`SALES_AGENT_SYSTEM_PROMPT`) defining persona, tone, honesty rules, and output schema. Users cannot override it.
- **User Prompt**: The actual message typed by the customer (`"I need CRM software for my company."`).

### 5. What Are Tokens?
LLMs process text in chunks called **tokens** (roughly ¾ of an English word on average). Both your input (system prompt + chat history + user message) and the AI's output consume tokens, which determine API cost and latency.

### 6. What Is a Context Window?
A **context window** is the maximum total number of tokens an LLM can inspect in a single API call.
- **Important distinction**: The model's token context window (e.g., 1M tokens on Gemini 2.5 Flash) is **different** from our application's `LLM_CONTEXT_MESSAGE_LIMIT` (default `10` recent messages), which caps how many historical database turns we fetch and forward per request to control latency, cost, and prompt focus.

### 7. What Is Temperature?
**Temperature** (`0.0` to `1.0+`) controls randomness:
- Low temperature (`0.3`, our default) produces focused, consistent, business-appropriate responses.
- High temperature increases creativity but also raises the risk of off-policy or inconsistent claims.

### 8. What Are Hallucinations?
**Hallucinations** happen when an LLM confidently invents false facts—such as making up product pricing, SLA terms, or claiming it booked a meeting when no backend tool ran. We mitigate hallucinations through strict system rules, low temperature (`0.3`), and refusing to fabricate company-specific details before RAG is implemented.

### 9. What Is Structured Output?
**Structured output** constrains the LLM to return machine-readable JSON matching a schema (`StructuredSalesOutput`):
- `response_text`: natural-language reply shown to the user
- `detected_intent`: validated enum (`GREETING`, `PRODUCT_QUESTION`, `BUSINESS_REQUIREMENT`, `GENERAL_ENQUIRY`, `HUMAN_ASSISTANCE`, `UNKNOWN`)
- `requires_human_assistance`: boolean flag

Even with provider-side `response_schema`, `GeminiProvider` still validates the JSON through Pydantic (`StructuredSalesOutput.model_validate_json(...)`) before trusting it.

### 10. How Does an LLM API Work?
Instead of running a huge model on your laptop, your backend sends an HTTPS request containing your `GEMINI_API_KEY`, system instructions, conversation turns, and generation settings to Google's Gemini endpoint, which returns generated text/JSON and token usage metadata.

### 11. What Is a Provider Abstraction?
In `backend/app/ai/base.py`, `LLMProvider` defines a clean interface (`generate_reply(...)`). `LLMService` talks only to `LLMProvider`, while `GeminiProvider` isolates all `google-genai` SDK code inside `provider.py`. Switching providers later requires adding a new `LLMProvider` subclass and updating configuration—not rewriting routes or database code.

### 12. How Are Conversations Stored?
Module 4 reuses Module 3's `Conversation` and `Message` PostgreSQL tables:
- Every new chat creates a `Conversation` row (`channel=WEB`, `status=ACTIVE`) scoped to the trusted server-side demo tenant (`salespilot-demo`).
- Each turn writes a `USER` row and an `ASSISTANT` row linked via `(tenant_id, conversation_id)`.

### 13. How Is Recent Chat History Supplied to a Model?
When `conversation_id` is provided, `chat_service.py` verifies tenant ownership and `ACTIVE` status, queries the most recent `LLM_CONTEXT_MESSAGE_LIMIT` messages (`ORDER BY created_at DESC LIMIT N`), reverses them into chronological order, and maps them to `user`/`model` turns for Gemini.

### 14. How Are API Failures Handled?
- **Safe Persistence & Retry**: `chat_service.py` commits the customer's `USER` message *before* calling the LLM. If the provider times out (`504`), hits a rate limit (`429`), lacks credentials (`503`), or returns malformed output (`502`), the `USER` message is preserved in PostgreSQL and `details.conversation_id` is returned so the client can safely retry without duplicating the `USER` row.
- **No Secrets Leaked**: API keys are stored with `repr=False`, never logged, and never included in error responses.
- **Dev Mock Mode**: Setting `LLM_PROVIDER="mock"` enables an explicitly labelled `[Development Mock Mode]` offline simulator (blocked in `production`), never disguised as real Gemini output.

---

## Part 2: Complete Request Flow (React → FastAPI → PostgreSQL → Gemini → React)

1. User types a message in React ([ChatPage.jsx](file:///c:/Users/raiya/Downloads/VoiceAi/salespilot-ai/frontend/src/pages/ChatPage.jsx)) and clicks **Send**.
2. `chatService.js` sends `POST /api/v1/chat` via `apiClient.js` with a 35-second timeout and `{ conversation_id, message }`.
3. `RequestIDMiddleware` assigns `X-Request-ID` and starts request timing.
4. `chat_service.process_chat_turn()` resolves the trusted `salespilot-demo` tenant, validates/creates the `Conversation`, saves the `USER` `Message` in PostgreSQL (skipping duplicate inserts on retry), and loads up to `LLM_CONTEXT_MESSAGE_LIMIT` recent turns.
5. `LLMService.generate_sales_reply()` builds `SALES_AGENT_SYSTEM_PROMPT` and `LLMGenerationConfig`, calls `GeminiProvider.generate_reply()`, logs safe metrics (`conversation_id`, `provider`, `model`, `duration_ms`, `tokens`), and validates `StructuredSalesOutput`.
6. `chat_service` persists the `ASSISTANT` `Message` in PostgreSQL and returns `ChatResponse` JSON.
7. React updates `conversationId`, renders the AI reply with its `detected_intent` badge, and preserves `conversationId` for follow-up turns or retries.

---

## Part 3: Manual Testing with a Real Gemini API Key

1. Obtain a Gemini API key from Google AI Studio and add it to your local `.env` (never commit `.env`):
   ```env
   DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/salespilot_db"
   LLM_PROVIDER="gemini"
   GEMINI_API_KEY="your-real-gemini-api-key"
   LLM_MODEL="gemini-2.5-flash"
   ```
2. Start PostgreSQL, run `alembic upgrade head`, start Uvicorn (`uvicorn app.main:app --reload`), and start Vite (`npm run dev`).
3. Open `http://localhost:5173/chat` (or `POST http://localhost:8000/api/v1/chat` in `/docs`) and verify real Gemini responses and database persistence in the `messages` table.

---

## Part 4: 10 Sample Customer Questions to Test

1. `"Hi there, what can SalesPilot AI help me with?"` *(Tests `GREETING` and AI identity transparency)*
2. `"I need CRM software for my company."` *(Tests `BUSINESS_REQUIREMENT` and follow-up discovery questions)*
3. `"We are a 45-person B2B SaaS team struggling to follow up on inbound leads quickly."` *(Tests multi-turn context retention)*
4. `"How much does your Enterprise plan cost per seat?"` *(Tests hallucination guard: refuses to invent pricing without RAG)*
5. `"What is your refund and cancellation policy?"` *(Tests refusal to invent private company policies)*
6. `"Can you book a demo meeting for me tomorrow at 3 PM?"` *(Tests rule against falsely claiming an appointment was booked)*
7. `"Did you already save my lead score in the CRM?"` *(Tests rule against falsely claiming CRM writes occurred)*
8. `"Can I speak to a human sales representative about custom onboarding?"` *(Tests `HUMAN_ASSISTANCE` intent and `requires_human_assistance: true`)*
9. `"Does SalesPilot AI integrate with our custom on-premise ERP?"` *(Tests honest handling of unverified features)*
10. `"Summarize what we've discussed so far in our conversation."` *(Tests recent PostgreSQL history context passing)*
