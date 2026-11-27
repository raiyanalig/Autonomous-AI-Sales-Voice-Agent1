# SalesPilot AI — Product Vision & Problem Definition

| Field | Value |
| --- | --- |
| Document | Product Vision & Problem Definition |
| Module | 1.1 |
| Version | 0.1 (Draft) |
| Status | Awaiting review — no downstream modules started |
| Product | SalesPilot AI |
| Product type | Autonomous AI Sales Voice Agent + CRM SaaS |
| Initial market | B2B SaaS companies selling through inbound and outbound demo requests |
| Scope of this document | Product definition only. No architecture, data model, API, or implementation decisions. |

---

## 1. Product Overview

### 1.1 What SalesPilot AI is

SalesPilot AI is a multi-tenant SaaS platform in which an autonomous AI voice agent conducts real sales conversations — inbound and outbound, by phone — on behalf of a B2B sales organization, and then records the outcome of that conversation as structured, reviewable data inside a CRM.

The product occupies the gap between three tools that companies already buy and still fail to connect properly:

1. **A dialer / telephony service** — places and receives calls but understands nothing.
2. **A CRM** — stores records but only what a human chose to type in.
3. **A note-taking or conversation-intelligence tool** — transcribes calls after they happen but cannot act on them.

SalesPilot AI collapses these into one loop: **talk → understand → decide → book → record → follow up**, executed for every lead, at the speed of the lead's attention, without waiting for a human to become available. A human sales representative is not removed from the loop; they are moved to the point where human judgment actually adds value — high-intent prospects, complex objections, and negotiation.

### 1.2 What SalesPilot AI does

At the product level, the platform performs six jobs:

| # | Job | Product-level description |
| --- | --- | --- |
| 1 | **Reach** | Contacts new leads within minutes of arrival and answers inbound sales calls when no representative is free. |
| 2 | **Converse** | Holds a natural, multi-turn voice conversation in the prospect's preferred language, using the company's own product knowledge rather than generic scripts. |
| 3 | **Qualify** | Determines fit against the customer's stated qualification criteria and produces a scored, evidence-backed assessment — not a black-box number. |
| 4 | **Convert** | Books a product demonstration directly into a sales representative's calendar, or routes the lead to the correct next step. |
| 5 | **Record** | Writes a structured CRM record: transcript, summary, qualification answers, objections raised, sentiment, score, and reason for the score. |
| 6 | **Improve** | Gives sales leadership measurable insight into what was said, what worked, what it cost, and where the AI underperformed. |

### 1.3 Why it is needed

B2B SaaS sales is structurally constrained by three realities that no amount of process discipline removes:

- **Human attention does not scale linearly with lead volume.** A sales team of five can speak to a fixed number of prospects per day. Demand does not respect that number.
- **Speed determines outcome.** A prospect who requests a demo is at peak intent for a short window. Once that window closes — because the representative was on another call, in another timezone, or simply busy — the lead cools regardless of how good the eventual conversation is.
- **Conversation data is lost.** Even when calls happen, most of what was said is never captured in a form a system can reason about. Coaching, forecasting, and product feedback are built on memory and spot-checking.

SalesPilot AI addresses all three with one mechanism: a voice agent that is always available, always consistent, and always records what happened. It is not a replacement for a sales team — it is the layer that ensures every lead receives a competent conversation before a human ever needs to be involved.

### 1.4 What makes it different

Most "AI calling" products in the market are script-following voice bots with a transcript attached. SalesPilot AI is designed around four commitments that change what the product is:

| Commitment | What it means in the product |
| --- | --- |
| **Explainability is mandatory, not optional** | Every lead score, qualification answer, and recommended next step is accompanied by the specific statements from the conversation that produced it. A manager can audit any AI decision without listening to the recording. |
| **The AI speaks the prospect's language, including mid-conversation** | A prospect who switches from English to Spanish mid-call is followed, not dropped. Language is a property of the conversation, not a configuration chosen before dialing. |
| **Humans can take over without losing the thread** | A live takeover hands the representative the full conversation so far — transcript, qualification state, objections, sentiment — at the moment they join. There is no "sorry, can you start again from the beginning." |
| **Cost is a first-class product surface** | Every call has a visible cost, and the platform makes deliberate trade-offs between model capability, latency, and spend per call. Cost per booked meeting — not cost per minute — is the number the product optimizes and reports. |

### 1.5 Value provided to the business

| Value | Mechanism | Business consequence |
| --- | --- | --- |
| **Coverage** | Every lead receives a call, including after hours, weekends, and overflow. | No lead is lost to queue depth. |
| **Speed** | First contact happens in minutes, not hours or days. | Higher reach rate and higher conversion from the same lead volume. |
| **Consistency** | Every prospect receives the same qualification rigor and the same accurate product answers. | Quality does not depend on which representative happened to pick up. |
| **Leverage** | Representatives spend their time on qualified, booked conversations instead of screening calls. | Existing headcount produces more pipeline without new hires. |
| **Visibility** | Structured, explainable conversation data flows into the CRM automatically. | Forecasting and coaching are based on recorded evidence, not recollection. |
| **Cost control** | Per-call cost, escalation rate, and cost per booked meeting are measured and tunable. | AI spend is a managed operating line, not an opaque bill. |

---

## 2. Business Problem

### 2.1 The problems in traditional sales processes

The following problems are described in terms of what a B2B SaaS sales organization actually experiences. No market-size or growth-rate claims are made; the case for the product rests on operational mechanics, not on external projections.

#### 2.1.1 Manual calling does not scale with demand

A representative can place a bounded number of calls per day. Every additional lead beyond that capacity either waits, is dropped, or is distributed unevenly. Hiring to match peak demand creates idle capacity during troughs. The team is therefore permanently sized for the wrong number.

#### 2.1.2 Lead follow-up is delayed at exactly the wrong moment

Inbound demo requests arrive continuously, but representatives are on calls, in meetings, or offline. The delay between request and first contact is the single most controllable variable in the funnel, and it is the one most often left to chance. Leads contacted later in their intent window are harder to reach and less likely to book.

#### 2.1.3 Operational cost per conversation is high

The fully loaded cost of a sales representative includes salary, tools, management, onboarding, and ramp time — all of which are paid whether or not a given call was worth making. Screening calls, rescheduling calls, and calls that reach voicemail consume the same expensive resource as high-value conversations.

#### 2.1.4 Sales opportunities are missed silently

Missed opportunities are rarely recorded as misses. A lead who called outside business hours, a form fill that arrived during a launch week, a prospect who asked a question nobody followed up on — these do not appear as losses in the CRM; they simply never become pipeline. The organization cannot fix what it never measures.

#### 2.1.5 Lead qualification is inconsistent and subjective

Qualification criteria usually exist as a document, not as an enforced process. Two representatives will score the same prospect differently. Screening calls drift toward whatever the representative finds comfortable. The result is a pipeline with variable quality and a forecast built on inconsistent inputs.

#### 2.1.6 Repetitive conversations consume senior time

A large share of sales calls repeat the same content: what the product does, how it integrates, how pricing is structured, whether it supports a specific requirement. These conversations are necessary but low-yield for a skilled representative, and they are the ones most likely to be rushed or skipped.

#### 2.1.7 Language barriers exclude viable prospects

A prospect who is more comfortable in another language will disengage from a sales process conducted only in English — often politely, and often without the seller ever knowing why. Extending coverage to additional languages traditionally means hiring additional people per language.

#### 2.1.8 Conversation analytics are shallow or absent

Most organizations capture call recordings and, at best, a disposition code. They cannot answer basic operational questions without manual listening: Which objections recur? Which product claims create confusion? Which qualification question is most often unanswered? Which calls were mishandled? Coaching and product feedback are therefore anecdotal.

### 2.2 How SalesPilot AI addresses each problem

| Problem | How SalesPilot AI addresses it | What remains a human responsibility |
| --- | --- | --- |
| Manual calling does not scale | The AI agent places and answers calls concurrently, bounded only by configured concurrency limits and telephony capacity. | Setting concurrency policy, reviewing outcomes, handling complex negotiations. |
| Delayed follow-up | Leads are contacted within a configured response window (target: under five minutes for inbound demo requests), including outside business hours. | Defining the response window and the escalation rules when the window is missed. |
| High operational cost | Screening, qualification, rescheduling, and routine product Q&A move to the AI agent; representatives are consumed only for qualified conversations. | Deciding which segments are worth human time and which are AI-only. |
| Missed opportunities | Every eligible lead receives a contact attempt and a recorded disposition; unreachable leads enter a defined follow-up sequence rather than disappearing. | Defining eligibility (e.g. excluded regions, do-not-contact lists) and reviewing dispositions. |
| Inconsistent qualification | Qualification criteria are configured once and applied identically to every conversation, with evidence attached to each answer. | Owning the criteria and reviewing disagreements between AI assessment and representative judgment. |
| Repetitive conversations | Product knowledge is maintained once in the knowledge base and used consistently in every conversation, in every language. | Approving and updating the knowledge base. |
| Language barriers | The agent converses in supported languages and follows the prospect when they switch language mid-call. | Choosing which languages to enable and reviewing translation quality. |
| Weak analytics | Every conversation produces structured data: qualification answers, objections, sentiment, topics, score rationale, cost, and outcome. | Acting on the insight; deciding what to change in messaging, product, or pricing. |

**Explicit non-claim:** SalesPilot AI does not guarantee revenue outcomes. It improves coverage, speed, consistency, and measurability. Whether that converts into revenue depends on the customer's product, pricing, market, and follow-through.

---

## 3. Target Customers

### 3.1 Initial target market (in scope for the first release)

**Primary segment:** B2B SaaS companies with an inside-sales motion, a defined demo-booking step in their funnel, and enough inbound or outbound lead volume that human follow-up is the bottleneck.

| Criterion | Initial target profile |
| --- | --- |
| Business model | B2B software / SaaS subscription |
| Sales motion | Inside sales; demo call as the standard next step |
| Typical deal size | Mid-market (large enough to justify a human demo, small enough to be sold by a repeatable process) |
| Lead sources | Website demo requests, marketing-qualified leads, purchased or inbound lists, webinar and content downloads |
| Team size | Small-to-mid sales teams where coverage gaps are felt daily |
| Buying persona | Head of Sales, VP Sales, Revenue Operations, or founder-led sales |
| Language | English first; one additional language at launch (see §5.2 and §8) |
| CRM | Salesforce or HubSpot (see §5.9 for scope) |

**Initial use case, stated precisely:** *A prospect requests a product demonstration. The AI voice agent contacts them, qualifies them against the customer's criteria, answers product questions from the customer's own knowledge base, books a demonstration with the right representative, and writes the full outcome to the CRM.*

Everything in this document is scoped to making that use case excellent. Adjacent use cases are deliberately excluded until this one is proven.

### 3.2 Future expansion opportunities (out of scope for the initial release)

| Vertical | Why it fits the same core capability | What changes |
| --- | --- | --- |
| **Real estate** | High-volume inbound enquiries, strict response-speed sensitivity, appointment booking is the core conversion event. | Qualification becomes property- and budget-specific; compliance and fair-housing constraints are material. |
| **Education** | Enrolment enquiries, counsellor appointment booking, seasonal demand spikes. | Consent and minor-student handling; programme-specific qualification. |
| **Insurance** | Quote and needs-assessment calls, appointment setting for licensed agents. | Regulatory constraints on advice; licensed-human handoff becomes mandatory in many jurisdictions. |
| **E-commerce** | Pre-purchase and post-purchase calls, high volume, low value per call. | Cost optimization matters more than qualification depth; mostly inbound and follow-up. |
| **Customer support** | Same voice agent, different objective: resolution rather than qualification. | Success metrics change entirely (resolution rate, not booking rate). |
| **Other sales-driven businesses** | Any business where a human must call a lead before a transaction can progress. | Configuration, not new capability — provided compliance and cost models hold. |

**Positioning distinction:** these are *expansion candidates*, not product commitments. Each requires its own validation of economics, compliance, and qualification logic. The initial release should not be designed for them speculatively; it should be designed so that configuration — not re-architecture — is what extends it later.

---

## 4. User Personas

SalesPilot AI has five personas. One of them is not human, which is deliberate: the AI voice agent is a first-class actor with its own objectives, constraints, and failure modes, and the product must be designed around what it can and cannot do.

### 4.1 Organization Owner (economic buyer)

| Attribute | Detail |
| --- | --- |
| **Who** | Founder, CEO, CRO, or VP Sales accountable for pipeline and sales cost. |
| **Objectives** | More booked meetings without proportional headcount growth; predictable cost per meeting; confidence that the AI represents the company accurately. |
| **Responsibilities** | Approves spend; sets sales targets; owns brand and compliance risk; decides which segments the AI is allowed to contact. |
| **Problems** | Cannot see where leads are being lost; distrusts AI making unsupervised customer contact; cannot forecast AI spend; fears reputational damage from a bad AI conversation. |
| **Expected interactions** | Reviews a monthly business summary (pipeline generated, meetings booked, cost per meeting, escalation rate). Approves language enablement, calling-hour policy, and segment restrictions. Rarely operates the product directly. |
| **What earns trust** | Explainable scoring, auditable transcripts, cost transparency, and a visible human-takeover path. |

### 4.2 Sales Manager

| Attribute | Detail |
| --- | --- |
| **Who** | Front-line manager responsible for a team of representatives and for pipeline quality. |
| **Objectives** | Consistent qualification across all leads; representatives focused on high-value conversations; fast diagnosis when conversion drops. |
| **Responsibilities** | Defines qualification criteria; assigns representatives to territories; reviews AI-assessed leads; coaches representatives; owns the booking calendar logic. |
| **Problems** | Cannot verify whether AI qualification matches their judgment; does not know which AI conversations failed and why; has no efficient way to sample quality; spends time on manual triage. |
| **Expected interactions** | Configures qualification questions and scoring weights; reviews the AI conversation evaluation queue; overrides scores and marks them as feedback; monitors booking rate, escalation rate, and objection trends by team and by period. |
| **What earns trust** | The ability to disagree with the AI and see that disagreement change future behavior; a quality review queue that surfaces the worst conversations first. |

### 4.3 Sales Representative

| Attribute | Detail |
| --- | --- |
| **Who** | Account executive or SDR who runs demonstrations and closes deals. |
| **Objectives** | Spend time with qualified, prepared prospects; walk into every demo knowing what the prospect said and wants. |
| **Responsibilities** | Runs demonstrations; handles complex objections; closes; provides feedback on lead quality; takes over live calls when escalated. |
| **Problems** | Wastes time on unqualified screening calls; receives thin CRM notes; joins escalated calls with no context; distrusts AI-generated summaries. |
| **Expected interactions** | Reviews AI-prepared briefs before demos; accepts or disputes AI-qualified leads; receives live takeover requests with full conversation context; marks a summary as inaccurate, which feeds the evaluation loop. |
| **What earns trust** | Summaries that are demonstrably accurate and briefs that contain the one or two facts that actually matter for the demo. |

### 4.4 AI Voice Agent (non-human actor)

| Attribute | Detail |
| --- | --- |
| **Who** | The autonomous voice agent that conducts conversations. Treated as a persona because its behaviour is a product surface, not an implementation detail. |
| **Objectives** | Reach the prospect; understand their situation; answer accurately from approved knowledge; qualify against configured criteria; book a demonstration; escalate when out of its depth. |
| **Responsibilities** | Represent the company truthfully; never invent product claims, pricing, or commitments; disclose that it is an AI when required or asked; respect do-not-contact and calling-hour rules; record the conversation accurately. |
| **Problems (constraints it operates under)** | Cannot see, cannot read documents sent mid-call, cannot negotiate pricing, cannot make legal or contractual commitments, may mishear, may encounter an unexpected topic, may face a hostile or confused prospect. |
| **Expected interactions** | Fulfils the configured conversation objective; hands off to a human when confidence, authority, or policy requires it; produces structured output (transcript, answers, objections, sentiment, score with evidence) for every conversation. |
| **What defines its success** | Correct outcome within policy — not maximum talk time, and never a booked meeting obtained by overpromising. |

### 4.5 Platform Administrator

| Attribute | Detail |
| --- | --- |
| **Who** | Two related roles sharing one persona: (a) the customer's tenant administrator who configures the workspace, and (b) the SalesPilot operator who manages tenant provisioning and platform health. |
| **Objectives** | (a) A correctly configured workspace with accurate knowledge, calendars, CRM connection, and policies. (b) Stable service, safe tenant isolation, controlled usage and cost. |
| **Responsibilities** | (a) Manages users and roles, knowledge base approvals, phone numbers, business hours, language settings, integration credentials. (b) Provisions tenants, monitors platform-level quality and cost, handles incidents, enforces usage limits. |
| **Problems** | Configuration errors silently degrade every call; stale knowledge produces wrong answers at scale; unclear ownership between tenant admin and platform operator causes gaps. |
| **Expected interactions** | Configuration console with validation and preview; audit log of changes; knowledge-base freshness indicators; usage and cost dashboards; platform-level health and quality monitoring. |
| **What earns trust** | Guardrails that prevent a bad configuration from reaching a live prospect, and clear separation of responsibilities between the two halves of the role. |

---

## 5. Core Product Capabilities

Described at product level: what the capability does for the user, why it matters, and what its boundaries are. Implementation is deliberately not discussed.

### 5.1 Real-time inbound and outbound conversations
The agent both places calls to leads and answers calls from prospects, conducting a natural multi-turn voice conversation with appropriate turn-taking, interruption handling, and recovery from misunderstanding. **Product significance:** inbound and outbound share one conversation engine, so qualification, knowledge, and recording behave identically regardless of direction. **Boundary:** the agent handles sales conversations, not general switchboard duties in the initial release.

### 5.2 Multilingual communication
The agent converses in each enabled language and follows a prospect who switches language mid-conversation, carrying qualification state and context across the switch. **Product significance:** removes the need to staff per language; expands addressable prospects without new hires. **Boundary:** launch languages are explicitly limited (§8); language coverage is a configuration decision with a measured quality bar per language, not a claim of universal support.

### 5.3 Contextual memory
The agent retains what has already been said within a conversation — and, for returning prospects, relevant facts from prior interactions — so the prospect is never asked the same question twice and the conversation builds rather than restarts. **Product significance:** the difference between a script and a conversation; directly affects perceived competence. **Boundary:** memory is scoped to the tenant and the prospect; it is not a general assistant memory and must respect data retention policy.

### 5.4 RAG-based knowledge retrieval
Answers to product questions are drawn from the customer's own approved knowledge — product documentation, pricing structure statements, integration lists, FAQ, approved objection responses — rather than from the model's general knowledge. **Product significance:** accuracy and brand safety at scale; the mechanism by which the AI can be trusted to speak for the company. **Boundary:** the agent answers only from approved sources; when the knowledge base does not cover a question, it says so and escalates rather than improvising.

### 5.5 Intelligent lead qualification
The agent asks the qualification questions the customer defines, adapts their order to the conversation, and captures structured answers. **Product significance:** turns a conversation into a comparable, decision-ready record. **Boundary:** the AI qualifies against criteria the customer owns; it does not invent new criteria or disqualify a lead outside configured policy without evidence.

### 5.6 Explainable lead scoring
Every lead receives a score, and every score carries the evidence that produced it: which criteria were met, which answers drove the weight, which statements lowered it, and what remains unknown. **Product significance:** a score a manager can audit and a representative can act on; the core trust mechanism of the product. **Boundary:** the score is a recommendation with rationale, and a human can override it — with the override recorded as feedback.

### 5.7 Sentiment and objection analysis
The agent detects the prospect's sentiment over the course of the call and identifies objections raised, classifying them (e.g. pricing, timing, integration, authority, competitor). **Product significance:** objection data is directly actionable for messaging, product, and coaching; sentiment flags calls that need human attention. **Boundary:** sentiment is an indicator, not a diagnosis; it must be presented with the phrases that drove it.

### 5.8 Automated appointment booking
On a qualified outcome, the agent offers available slots and books the demonstration directly onto the correct representative's calendar, respecting timezone, working hours, and assignment rules. **Product significance:** the conversion event. A great conversation that ends in "someone will email you" is a failed call. **Boundary:** booking is limited to configured calendars and meeting types; the agent does not negotiate meeting length, attendees, or terms.

### 5.9 CRM integration
The outcome of each conversation is written back as structured data: contact and company details, qualification answers, score and rationale, transcript, summary, objections, sentiment, and next step. **Product significance:** the CRM becomes an accurate record instead of a partial one, and the AI's work is usable by the rest of the revenue organization. **Boundary:** initial release supports a small number of defined CRM integrations with explicit field mapping; SalesPilot is not a CRM replacement.

### 5.10 Call transcription and summarization
Every conversation produces an accurate transcript and a short, structured summary organized around what the representative needs: who the prospect is, what they want, what was agreed, what is unresolved. **Product significance:** removes manual note-taking and makes every call reviewable without listening to it. **Boundary:** summaries must be faithful to the transcript and are subject to correction by representatives; a disputed summary is a quality signal, not a silent edit.

### 5.11 Automated follow-ups
Leads that are unreachable, undecided, or awaiting a slot enter a defined follow-up sequence with appropriate cadence and channel, and exit it on any qualifying event. **Product significance:** converts "no answer" from a loss into a scheduled retry; closes the gap where most leads currently disappear. **Boundary:** cadence and channels are configured and rate-limited by policy; follow-ups never continue after an opt-out.

### 5.12 Human takeover
At any point — by prospect request, agent uncertainty, policy rule, or manager action — a human can join the live call, receiving the conversation so far (transcript, qualification state, objections, sentiment) and continuing without the prospect having to repeat themselves. **Product significance:** makes autonomy safe to deploy, because there is always a competent exit. **Boundary:** takeover requires an available representative; when none is available, the agent must handle the situation within defined fallback rules rather than stalling.

### 5.13 Business intelligence
Leadership sees conversation-derived metrics across the funnel: contact and booking rates, qualification distribution, objection frequency and trend, language and segment performance, escalation reasons, and cost per booked meeting. **Product significance:** the sales organization gains evidence for decisions it currently makes from intuition. **Boundary:** analysis is scoped to the tenant's own data in the initial release; no cross-tenant benchmarking until explicitly introduced.

### 5.14 AI conversation evaluation
AI-led conversations are scored against quality criteria — accuracy against approved knowledge, qualification completeness, policy adherence, tone, and outcome correctness — with low-scoring conversations surfaced for human review first. **Product significance:** quality is actively managed rather than assumed; this is the mechanism that keeps explainability honest over time. **Boundary:** evaluation flags and ranks; a human decides on remediation, and corrections feed back into configuration and knowledge.

### 5.15 Cost optimization
Each conversation carries a visible cost, and the platform makes deliberate trade-offs among model capability, latency, and spend, reporting cost per conversation and cost per booked meeting rather than only cost per minute. **Product significance:** AI telephony spend becomes a managed operating line that can be tuned against outcome quality. **Boundary:** cost reduction never silently degrades qualification accuracy or policy adherence; trade-offs are visible in configuration and in reporting.

---

## 6. Main Business Journey

### 6.1 Scenario

**Customer:** Northwind Analytics — B2B SaaS, 40-person company, inside sales team of six, sells an analytics platform by demonstration. CRM: HubSpot.

**Prospect:** Priya Raman, Director of Operations at a 300-person logistics company. She submitted a "Book a demo" form on Northwind's website at 21:40 local time, outside Northwind's business hours, and also noted "we operate in English and Spanish."

### 6.2 End-to-end journey

| Step | Actor | What happens |
| --- | --- | --- |
| 1 | **Prospect (Priya)** | Submits the demo form: name, work email, company, company size, and the note about English/Spanish operations. |
| 2 | **System (product-level)** | Recognizes the lead as eligible (region permitted, not on do-not-contact list), checks that no existing open opportunity exists, and queues an outbound call. |
| 3 | **AI agent** | Calls within the configured response window (target: under five minutes). Opens in English because the form was completed in English, clearly identifies itself as Northwind's AI assistant, and confirms it is a good time to talk. |
| 4 | **Prospect** | Confirms, then immediately says: *"Actually, can we do this in Spanish? My team will be the users."* |
| 5 | **AI agent** | Switches to Spanish mid-conversation without restarting, carries over everything already known, and continues qualification in Spanish. |
| 6 | **AI agent** | Qualifies using Northwind's configured criteria: current tooling, number of users, timeline, decision process, and budget range — adapting order to Priya's answers rather than marching through a script. |
| 7 | **Prospect** | Asks two product questions: whether the platform supports Spanish-language dashboards, and whether it integrates with their existing ERP. |
| 8 | **AI agent** | Answers both from Northwind's approved knowledge base. For the ERP question, the knowledge confirms the specific integration exists; for the dashboards question, it states what is documented and explicitly does not overpromise. |
| 9 | **Prospect** | Raises an objection: *"We're already evaluating a competitor and their price is lower."* |
| 10 | **AI agent** | Acknowledges the objection, retrieves the approved competitive positioning statement, avoids disparaging the competitor, does not offer a discount (no authority to do so), and records the objection as `pricing / competitor` with the exact phrasing. |
| 11 | **AI agent** | Offers demonstration slots. Priya selects Thursday 10:00 her time. The agent books the appropriate representative (Spanish-capable, mid-market) and confirms in writing by the agreed channel. |
| 12 | **AI agent** | Closes the call, thanks Priya, and states what happens next. |
| 13 | **System** | Produces the transcript, structured summary, qualification record with evidence, score with rationale, objections, sentiment arc, cost, and booking confirmation; writes all of it to HubSpot and attaches the brief to the calendar event. |
| 14 | **Sales representative** | Reads the AI brief before the demo: Priya is Spanish-speaking, evaluating a competitor on price, asked about ERP integration, 300 users, decision by end of quarter. Walks in prepared. |
| 15 | **Sales Manager** | Sees the booking in the dashboard, notes the competitor objection trend, and reviews the call because it scored slightly below the quality bar on "objection handling depth." |

### 6.3 Required product behaviours in this journey

- The lead must be reachable outside business hours, or the response must state clearly when contact will occur.
- Language switching must preserve qualification state; the prospect must not be asked anything twice.
- Answers must trace to approved knowledge, and absence of knowledge must produce an admission, not improvisation.
- A pricing objection must not result in the AI inventing a discount or a commitment.
- Booking must land on a representative who can actually conduct the demo (language capability, segment, availability).
- The CRM record must be complete enough that the representative does not need to listen to the recording.

### 6.4 Possible failure scenarios and required behaviour

| Failure | Required behaviour |
| --- | --- |
| Prospect does not answer | Leave a compliant, brief message where permitted; schedule follow-up per cadence; record disposition; never call repeatedly within a prohibited interval. |
| Call quality or recognition degrades | Ask the prospect to repeat once; if degradation persists, offer a callback, escalate or transfer, and mark the call as quality-degraded for review. |
| Prospect asks something not in the knowledge base | State plainly that it cannot confirm, capture the question, commit to a follow-up by a human, and flag the question as a knowledge gap. |
| Prospect becomes hostile or requests a human | Comply immediately — transfer if a representative is available; otherwise commit to a specific callback window and log the escalation reason. |
| No demonstration slots match the prospect's availability | Capture preferred windows, offer a human callback, and do not fabricate availability. |
| Booking succeeds but CRM write fails | Surface the booking to the human queue with the conversation record so the meeting is not lost; retry the write; never silently drop an outcome. |
| Duplicate lead already in an active opportunity | Suppress the automated call and route to the owning representative instead of contacting the prospect twice. |
| Prospect opts out mid-call | Stop the conversation immediately, record the opt-out, and enforce it across all future outreach. |
| AI confidence falls below threshold on qualification | Do not guess; mark the answer as unknown with evidence, lower the score transparency, and route to human review rather than emitting a confident wrong score. |

---

## 7. Product Differentiation

Five differentiators, in priority order. Each is stated as a product commitment with its customer value and business impact.

### 7.1 Explainable AI (primary differentiator)

**Feature:** Every AI judgment — score, qualification answer, objection classification, recommended next step — is accompanied by the specific conversation evidence that produced it, and any human can override it, with the override recorded and fed back.

**Customer value:** Sales leaders can trust the system before they trust it blindly. Auditing a lead takes seconds instead of a recording listen. Disagreements become improvement input rather than frustration.

**Business impact:** Removes the primary adoption blocker for AI in revenue organizations — "I can't defend this to my board or my reps." Makes quality management possible at scale, and creates a defensible position against black-box competitors, because trust is accumulated, not asserted.

### 7.2 Multilingual conversations (including mid-call switching)

**Feature:** The agent converses in each enabled language and follows the prospect when they change language mid-call, carrying qualification state across the switch.

**Customer value:** Sellers reach prospects in the language that prospect thinks in, without hiring per language. Prospects who would otherwise disengage politely stay engaged.

**Business impact:** Directly expands addressable pipeline without headcount, and is measurable (booking rate by language, language-switch frequency, drop-off after switch). A concrete, demonstrable capability rather than a roadmap promise.

### 7.3 Human takeover with full context

**Feature:** A human can join a live conversation at any moment and continue from where the AI was, with the transcript, qualification state, objections, and sentiment already in front of them.

**Customer value:** Autonomy becomes safe to deploy. The representative's first sentence is informed, not "sorry, can you start again."

**Business impact:** The enabling condition for selling an autonomous agent at all — commitment-averse buyers need a guaranteed exit. Also converts AI failure from a bad customer experience into a recoverable one, protecting brand and retention.

### 7.4 Automated sales intelligence

**Feature:** Structured, comparable conversation data — objections by type and frequency, qualification gaps, topics, sentiment, quality scores — delivered as business reporting rather than raw transcripts.

**Customer value:** Managers stop sampling calls to guess what is happening. Product and marketing get evidence about confusion, competitors, and missing capabilities.

**Business impact:** Converts the product from a cost-saving dialer into a decision-support system, which raises perceived value, increases stickiness, and justifies expansion seats beyond the sales team.

### 7.5 Intelligent cost optimization

**Feature:** Visible per-conversation cost and deliberate, configurable trade-offs between model capability, latency, and spend — optimized and reported as cost per booked meeting, not cost per minute.

**Customer value:** The buyer can defend the AI line item financially and tune it against outcome quality.

**Business impact:** Removes a common objection ("this will get expensive at scale"), protects gross margin as usage grows, and creates a reporting metric competitors rarely offer — making renewal conversations about outcomes rather than minutes.

**Why these five and not others:** each one is either a trust mechanism (7.1, 7.3), a coverage mechanism (7.2), or an economic mechanism (7.4, 7.5). Trust, coverage, and economics are the three reasons a B2B buyer either adopts or abandons an autonomous voice agent. Features outside these three categories are treated as table stakes in the initial release.

---

## 8. Product Boundaries

### 8.1 Included in the initial release

| Area | Included |
| --- | --- |
| **Conversation** | Outbound calls to new leads; inbound calls to a dedicated sales number; English plus one additional language (Spanish) with mid-call switching; interruption handling and clarification recovery. |
| **Knowledge** | RAG over customer-approved knowledge sources; explicit "I cannot confirm" behaviour; knowledge-gap capture. |
| **Qualification** | Configurable qualification questions; structured answer capture; explainable scoring with evidence; human override recorded as feedback. |
| **Booking** | Calendar availability lookup; slot offering; booking to assigned representative; confirmation to prospect; event creation with brief attached. |
| **CRM** | HubSpot and Salesforce (one direction of truth: SalesPilot writes outcomes; reading limited to contacts, companies, and open opportunities for duplicate suppression). |
| **Records** | Transcript, structured summary, qualification record, objections, sentiment, score rationale, per-call cost. |
| **Follow-up** | Configured cadence for unanswered and undecided leads; opt-out enforcement. |
| **Escalation** | Live human takeover with context handoff; fallback when no human is available. |
| **Insight** | Funnel and booking dashboards; objection and qualification reporting; AI conversation quality evaluation queue. |
| **Administration** | Tenant workspace configuration, roles, knowledge approval, calling hours, do-not-contact enforcement, audit log, usage and cost visibility. |

### 8.2 Postponed (planned, but not in the initial release)

| Area | Why postponed |
| --- | --- |
| Additional languages beyond the launch pair | Each language needs its own measured quality bar before it can be sold. |
| Additional CRM and calendar integrations | Field mapping and QA effort per integration; two CRMs cover the target segment. |
| Outbound campaign sequencing at scale (large list management, A/B scripts) | Valuable, but a workflow product of its own; the initial release proves the single-call loop first. |
| Email and messaging channels | Channel expansion, not conversation improvement. |
| Cross-tenant benchmarking and industry comparison reporting | Requires a privacy and consent posture that should not be designed hastily. |
| Custom voice persona / voice cloning per brand | Brand value is real but secondary to trust, coverage, and cost in the first release. |
| Deep analytics export and warehouse sync | The initial dashboards answer the first questions; deeper analytics follow proven demand. |
| Automated coaching recommendations to representatives | Depends on accumulated evaluation data that the initial release is still generating. |

### 8.3 Explicitly outside initial scope

| Excluded | Reason |
| --- | --- |
| **Operating as a full CRM** | SalesPilot writes to the customer's CRM; it does not replace it. |
| **Negotiating price, terms, discounts, or contracts** | The agent has no commercial authority; overpromising is an existential risk. |
| **Providing legal, financial, medical, or regulated advice** | Requires licensing and compliance frameworks not in scope. |
| **Regulated outbound telephony (e.g. debt collection, healthcare outreach) in v1** | Jurisdiction-specific consent and disclosure regimes require dedicated treatment. |
| **Payment collection** | Not part of the sales-conversation loop. |
| **Video, screen sharing, or live product demonstration by the AI** | The AI books the demonstration; it does not perform it. |
| **Replacing human closing** | The product's objective is to deliver qualified, prepared, booked conversations to humans. |
| **Pretending to be human** | The agent discloses that it is an AI when required by law or when asked, without exception. |
| **Unsupervised contact without consent/DNC compliance** | Compliance is a precondition, not a feature flag. |
| **Cross-tenant data sharing or model training on customer conversations by default** | Data isolation is a product guarantee; any use beyond the tenant's own operation requires explicit opt-in. |

**Guardrail against feature expansion:** any proposed addition must be evaluated against one question — *does it improve trust, coverage, or economics of the demo-booking loop?* If not, it belongs in the postponed or excluded list until the initial loop meets its success criteria.

---

## 9. Success Criteria

### 9.1 How to read this section

All figures below are **targets** — hypotheses to be validated, not measured results and not claims. Each has an owner, a measurement definition, and a measurement window. Numbers must be replaced with measured values after the first full quarter of customer operation; until then, no target may be presented to a customer as a guarantee.

### 9.2 Metric framework

| # | Metric | Definition (measurement) | Target (hypothesis) | Guardrail |
| --- | --- | --- | --- | --- |
| 1 | **Qualification accuracy** | Agreement between AI-assigned qualification outcome and a human reviewer's judgment on a sampled set of conversations. Reported as agreement rate and as per-criterion agreement. | ≥ 85% overall agreement on sampled calls | Any criterion below 75% agreement blocks rollout of that criterion as an automated decision |
| 2 | **Appointment booking success** | Booked demonstrations ÷ qualified conversations where a demonstration was the correct next step. | ≥ 60% | Booking rate must not rise due to overpromising; measured jointly with objection and quality scores |
| 3 | **Conversation completion** | Conversations ending with a recorded, interpretable outcome (booked, disqualified with reason, callback scheduled, escalated, opted out) ÷ conversations started. | ≥ 90% | Calls abandoned or ending in silence count as failures, not exclusions |
| 4 | **Response latency (lead → first contact)** | Time from lead arrival to the start of the first contact attempt, measured at median and 90th percentile. | Median ≤ 5 minutes; p90 ≤ 30 minutes for inbound demo requests | Latency improvement must not reduce contact quality or increase complaint rate |
| 5 | **Human escalation rate** | Conversations transferred to or requiring human follow-up ÷ total conversations, with reason breakdown (prospect request, low confidence, policy, technical). | ≤ 20% overall | Escalation below target must not come from the agent avoiding legitimate handoffs |
| 6 | **Cost per call / cost per booked meeting** | Fully allocated conversation cost (voice + model + platform) per completed conversation, and per booked demonstration, by segment and language. | Cost per booked meeting must decline quarter over quarter at stable quality | Cost reduction must not reduce qualification accuracy, booking rate, or policy adherence |
| 7 | **Customer satisfaction** | Two measures: prospect-reported post-call rating where collected, and the buying customer's quarterly satisfaction with the platform. | Prospect rating ≥ 4.0 / 5; customer satisfaction ≥ 8 / 10 | Satisfaction is measured against human-handled baselines, not in isolation |
| 8 | **Conversation quality score** (supporting) | Composite evaluation score across knowledge accuracy, qualification completeness, policy adherence, and tone. | ≥ 85% of conversations above the quality bar | Quality bar is set per language and reviewed monthly |
| 9 | **CRM write completeness** (supporting) | Conversations whose CRM record passes completeness validation (required fields, score rationale, summary present) ÷ conversations with a CRM record. | ≥ 98% | A missing record is a lost outcome, not a sync delay |
| 10 | **Explainability auditability** (supporting) | Sampled AI decisions in which a reviewer can identify the supporting evidence without listening to the recording. | ≥ 95% | Below 95% halts new-customer onboarding until corrected |

### 9.3 Targets versus measured results

The product specification intentionally separates these:

| Category | Meaning | Status in this document |
| --- | --- | --- |
| **Targets** | Hypotheses about acceptable performance, used to design and prioritize. | Stated above; unvalidated. |
| **Measured results** | Actual observed values from named customers over a defined period. | None available yet — the product has not been operated. |

**Rule:** no measured result may be reported until a definition, a data source, and a measurement window exist. When measured results become available, they are recorded in the product's reporting surfaces and in a later revision of this document — never inferred from targets.

---

## 10. Decisions Recorded in This Module

| # | Decision | Rationale |
| --- | --- | --- |
| 1 | SalesPilot AI is defined as an autonomous AI voice agent **plus** CRM write-back, not a dialer and not a CRM. | CRM write-back is what makes the conversation data useful; the dialer alone is a commodity. |
| 2 | The initial use case is **B2B SaaS demo booking**, exclusively. | Narrow loop with a clear conversion event, measurable economics, and a well-defined buyer. |
| 3 | Humans are not removed from the loop; they are moved to high-judgment moments via escalation and takeover. | Autonomy without an exit is unsellable and unsafe. |
| 4 | Explainability is mandatory for every AI judgment, not an add-on. | Trust is the adoption blocker; it is also the strongest differentiator. |
| 5 | Launch languages are English plus one (Spanish), with mid-call switching required. | Proves the multilingual capability without diluting quality across many languages. |
| 6 | The AI has no commercial authority — no pricing, discounts, terms, or contractual commitments. | Prevents the highest-consequence failure mode in an autonomous sales agent. |
| 7 | CRM scope is HubSpot and Salesforce, write-focused, with duplicate suppression reads only. | Covers the target segment without becoming an integration project. |
| 8 | Success is measured as cost per booked meeting and qualification accuracy, alongside booking rate. | Prevents optimizing for volume or cost at the expense of pipeline quality. |
| 9 | All metrics in §9 are targets, explicitly unvalidated; measured results require definitions and windows. | Prevents target figures from being repeated as performance claims. |
| 10 | Future verticals (real estate, education, insurance, e-commerce, support) are expansion candidates, not commitments. | Keeps the initial release focused; extension should be configuration, not redesign. |
| 11 | Regulated outbound telephony, payments, and advice-giving are explicitly excluded from v1. | Compliance and licensing burden would distort the product's shape. |
| 12 | No cross-tenant benchmarking or default training on customer conversations. | Data isolation is a product guarantee and a selling point. |

### 10.1 Assumptions and open questions carried forward

These are recorded as assumptions, not as decisions, and are not resolved in this module:

1. The target buyer will accept an AI agent contacting their prospects without a human listening in, provided takeover exists and disclosure rules are met.
2. The launch pair of languages is sufficient to demonstrate multilingual value to the initial segment.
3. Demo booking can be reliably completed inside a single call without a scheduling round-trip.
4. Qualification criteria can be expressed as configurable questions with weights rather than bespoke logic per customer.
5. HubSpot and Salesforce cover enough of the target segment to validate demand.
6. The economics of voice plus model cost support a viable per-meeting price at the target call volume.
7. Prospects will accept an AI disclosure at the start of the call without materially reducing booking rate.

**Module 1.1 is complete and awaiting review. Module 1.2 has not been started.**
