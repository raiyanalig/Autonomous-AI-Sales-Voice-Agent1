# SalesPilot AI — Product Vision & Problem Definition

| Field | Value |
| --- | --- |
| Document | Product Vision & Problem Definition |
| Module | 1.1 |
| Version | 0.2 (Draft — revisions applied) |
| Status | Awaiting review — no downstream modules started |
| Product | SalesPilot AI |
| Product type | Autonomous AI Sales Voice Agent + CRM SaaS |
| Initial market | B2B SaaS companies selling through inbound and outbound demo requests |
| Scope of this document | Product definition only. No architecture, data model, API, or implementation decisions. |

**Changes in v0.2:** contact-timing rules reconciled with calling-hour policy (§5.1.1, §6); launch languages confirmed as a bounded decision (§5.2); administrator persona split into two roles (§4.5, §4.6); calendar integration scope defined (§5.8.1); non-functional product requirements added (§9); CRM scope reduced to one verified integration first (§5.9).

---

## 1. Product Overview

### 1.1 What SalesPilot AI is

SalesPilot AI is a multi-tenant SaaS platform in which an autonomous AI voice agent conducts real sales conversations — inbound and outbound, by phone — on behalf of a B2B sales organization, and then records the outcome of that conversation as structured, reviewable data inside a CRM.

The product occupies the gap between three tools that companies already buy and still fail to connect properly:

1. **A dialer / telephony service** — places and receives calls but understands nothing.
2. **A CRM** — stores records but only what a human chose to type in.
3. **A note-taking or conversation-intelligence tool** — transcribes calls after they happen but cannot act on them.

SalesPilot AI collapses these into one loop: **talk → understand → decide → book → record → follow up**, executed for every lead, at the speed of the lead's attention, without waiting for a human to become available. Availability is not unlimited: the agent operates within the customer's configured business hours, permitted calling windows, and compliance rules (§5.1.1). A human sales representative is not removed from the loop; they are moved to the point where human judgment actually adds value — high-intent prospects, complex objections, and negotiation.

### 1.2 What SalesPilot AI does

At the product level, the platform performs six jobs:

| # | Job | Product-level description |
| --- | --- | --- |
| 1 | **Reach** | Contacts new leads as soon as permitted — immediately when consent and calling-hour rules allow, otherwise at the first permitted contact window — and answers inbound sales calls when no representative is free. |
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

SalesPilot AI addresses all three with one mechanism: a voice agent that is available within the customer's configured operating policy, is consistent call to call, and records what happened. It is not a replacement for a sales team — it is the layer that ensures every eligible lead receives a competent conversation at the earliest permitted moment, before a human ever needs to be involved.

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
| **Coverage** | Every eligible lead receives a contact attempt, including overflow and periods when representatives are unavailable, within the permitted calling windows. | No lead is lost to queue depth or to a busy representative. |
| **Speed** | First contact happens at the earliest permitted moment — minutes, not hours or days, whenever policy allows. | Higher reach rate and higher conversion from the same lead volume. |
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

This delay has two distinct causes, and the product must handle them differently: **capacity delay** (nobody free to call) and **policy delay** (calling is not permitted at the time the lead arrived — outside business hours, outside the prospect's permitted window, or without consent). SalesPilot AI removes capacity delay; policy delay is unavoidable and must be handled transparently rather than by violating the rule.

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
| Delayed follow-up | Leads are contacted as soon as consent and permitted calling hours allow. When contact is not permitted at arrival, the lead is queued for the next permitted window, the delay reason is recorded, and the SLA clock is measured against permitted windows only (§5.1.1). | Defining permitted hours, response targets, and escalation rules when a target is missed. |
| High operational cost | Screening, qualification, rescheduling, and routine product Q&A move to the AI agent; representatives are consumed only for qualified conversations. | Deciding which segments are worth human time and which are AI-only. |
| Missed opportunities | Every eligible lead receives a contact attempt at the earliest permitted moment and a recorded disposition; unreachable leads enter a defined follow-up sequence rather than disappearing. | Defining eligibility (e.g. excluded regions, do-not-contact lists) and reviewing dispositions. |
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
| Language | English and Spanish, with mid-call switching between them (§5.2) |
| CRM | HubSpot first (one complete integration, verified end to end); Salesforce follows on the same integration contract (§5.9) |
| Calendar | Google Calendar first; Microsoft 365 follows on the same integration contract (§5.8.1) |

**Initial use case, stated precisely:** *A prospect requests a product demonstration. The AI voice agent contacts them at the earliest permitted moment, qualifies them against the customer's criteria, answers product questions from the customer's own knowledge base, books a demonstration with the right representative, and writes the full outcome to the CRM.*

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

SalesPilot AI has six personas. One of them is not human, which is deliberate: the AI voice agent is a first-class actor with its own objectives, constraints, and failure modes, and the product must be designed around what it can and cannot do. Two of them are administrative roles that share nothing but the word "administrator" — tenant configuration and platform operation have different permissions, different risks, and different owners, and are therefore defined separately.

### 4.1 Organization Owner (economic buyer)

| Attribute | Detail |
| --- | --- |
| **Who** | Founder, CEO, CRO, or VP Sales accountable for pipeline and sales cost. |
| **Objectives** | More booked meetings without proportional headcount growth; predictable cost per meeting; confidence that the AI represents the company accurately. |
| **Responsibilities** | Approves spend; sets sales targets; owns brand and compliance risk; decides which segments the AI is allowed to contact and during which hours. |
| **Problems** | Cannot see where leads are being lost; distrusts AI making unsupervised customer contact; cannot forecast AI spend; fears reputational or legal damage from a bad AI conversation or an out-of-hours call. |
| **Expected interactions** | Reviews a monthly business summary (pipeline generated, meetings booked, cost per meeting, escalation rate, delayed-contact reasons). Approves language enablement, calling-hour policy, and segment restrictions. Rarely operates the product directly. |
| **What earns trust** | Explainable scoring, auditable transcripts, cost transparency, a visible human-takeover path, and proof that calling policy is enforced rather than advisory. |

### 4.2 Sales Manager

| Attribute | Detail |
| --- | --- |
| **Who** | Front-line manager responsible for a team of representatives and for pipeline quality. |
| **Objectives** | Consistent qualification across all leads; representatives focused on high-value conversations; fast diagnosis when conversion drops. |
| **Responsibilities** | Defines qualification criteria; assigns representatives to territories; reviews AI-assessed leads; coaches representatives; owns the booking calendar logic and representative assignment rules. |
| **Problems** | Cannot verify whether AI qualification matches their judgment; does not know which AI conversations failed and why; has no efficient way to sample quality; spends time on manual triage; cannot tell whether a missed SLA was caused by capacity or by calling-hour policy. |
| **Expected interactions** | Configures qualification questions and scoring weights; reviews the AI conversation evaluation queue; overrides scores and marks them as feedback; monitors booking rate, escalation rate, response time (split by capacity vs. policy delay), and objection trends by team and period. |
| **What earns trust** | The ability to disagree with the AI and see that disagreement change future behavior; a quality review queue that surfaces the worst conversations first. |

### 4.3 Sales Representative

| Attribute | Detail |
| --- | --- |
| **Who** | Account executive or SDR who runs demonstrations and closes deals. |
| **Objectives** | Spend time with qualified, prepared prospects; walk into every demo knowing what the prospect said and wants. |
| **Responsibilities** | Runs demonstrations; handles complex objections; closes; provides feedback on lead quality; takes over live calls when escalated. |
| **Problems** | Wastes time on unqualified screening calls; receives thin CRM notes; joins escalated calls with no context; distrusts AI-generated summaries; gets double-booked or has demos scheduled outside working hours. |
| **Expected interactions** | Reviews AI-prepared briefs before demos; accepts or disputes AI-qualified leads; receives live takeover requests with full conversation context; marks a summary as inaccurate, which feeds the evaluation loop; manages reschedules from the calendar they already use. |
| **What earns trust** | Summaries that are demonstrably accurate and briefs that contain the one or two facts that actually matter for the demo. |

### 4.4 AI Voice Agent (non-human actor)

| Attribute | Detail |
| --- | --- |
| **Who** | The autonomous voice agent that conducts conversations. Treated as a persona because its behaviour is a product surface, not an implementation detail. |
| **Objectives** | Reach the prospect at the earliest permitted moment; understand their situation; answer accurately from approved knowledge; qualify against configured criteria; book a demonstration; escalate when out of its depth. |
| **Responsibilities** | Represent the company truthfully; never invent product claims, pricing, or commitments; disclose that it is an AI when required or asked; respect do-not-contact rules, calling-hour policy, and opt-outs; record the conversation accurately. |
| **Problems (constraints it operates under)** | Cannot see, cannot read documents sent mid-call, cannot negotiate pricing, cannot make legal or contractual commitments, may mishear, may encounter an unexpected topic, may face a hostile or confused prospect, and cannot contact anyone at a time the policy forbids. |
| **Expected interactions** | Fulfils the configured conversation objective; hands off to a human when confidence, authority, or policy requires it; produces structured output (transcript, answers, objections, sentiment, score with evidence) for every conversation. |
| **What defines its success** | Correct outcome within policy — not maximum talk time, and never a booked meeting obtained by overpromising or by calling outside permitted hours. |

### 4.5 Tenant Administrator (customer organization)

| Attribute | Detail |
| --- | --- |
| **Who** | The customer's own administrator — often Revenue Operations, Sales Operations, or an IT-adjacent role — responsible for the workspace their organization uses. |
| **Objectives** | A correctly configured workspace: accurate knowledge, connected calendar and CRM, correct calling policy, right users in the right roles. |
| **Responsibilities** | Manages tenant users and roles; approves knowledge sources and updates; configures business hours, permitted calling windows, and do-not-contact rules for their organization; connects calendars and CRM credentials; owns their organization's data-export and deletion requests. |
| **Problems** | Configuration mistakes silently degrade every call; stale knowledge produces wrong answers at scale; unclear who is allowed to change what; no way to see the effect of a change before it reaches a live prospect. |
| **Expected interactions** | Uses a configuration console with validation, change preview, and an audit log; sees knowledge-freshness indicators; receives warnings when a configuration would violate policy; controls only their own tenant. |
| **What earns trust** | Guardrails that prevent a bad configuration from reaching a live prospect, and visibility into who changed what and when. |

### 4.6 SalesPilot Platform Operator (platform-wide)

| Attribute | Detail |
| --- | --- |
| **Who** | Internal SalesPilot staff responsible for provisioning, operating, and safeguarding the platform across all tenants. Not a customer role, and never granted rights inside a tenant's sales data by default. |
| **Objectives** | Stable service, safe tenant isolation, controlled usage and cost, fast incident response. |
| **Responsibilities** | Provisions and suspends tenants; manages plan limits, concurrency ceilings, and usage quotas; monitors platform-level conversation quality, latency, and cost; handles incidents and escalations that cross tenant boundaries; maintains language and region enablement at platform level. |
| **Problems** | Cannot see tenant health without entering tenant data; one tenant's misconfiguration or traffic spike affecting others; unclear boundary between supporting a customer and accessing their conversations. |
| **Expected interactions** | Platform console with aggregate health and cost metrics, tenant lifecycle controls, and audited, time-bound, consented access for support cases. No standing access to tenant conversation content. |
| **What earns trust** | Strict separation of duties, audited access, and metrics that let it operate the platform without reading customers' calls. |

---

## 5. Core Product Capabilities

Described at product level: what the capability does for the user, why it matters, and what its boundaries are. Implementation is deliberately not discussed.

### 5.1 Real-time inbound and outbound conversations
The agent both places calls to leads and answers calls from prospects, conducting a natural multi-turn voice conversation with appropriate turn-taking, interruption handling, and recovery from misunderstanding. **Product significance:** inbound and outbound share one conversation engine, so qualification, knowledge, and recording behave identically regardless of direction. **Boundary:** the agent handles sales conversations, not general switchboard duties in the initial release. Contact timing is governed by the rules below.

#### 5.1.1 Contact timing and calling-hour policy

"Reach the lead fast" and "respect the prospect's permitted calling hours" are both requirements, and the product resolves them in a fixed order. Calling policy always wins; speed is optimized only within what policy permits.

| # | Rule |
| --- | --- |
| 1 | **Contact immediately when consent and permitted calling hours allow it.** For an inbound demo request arriving inside the permitted window, the target is first contact within minutes (§10.2). |
| 2 | **Otherwise queue the lead for the next permitted contact window.** No attempt is made outside permitted hours, regardless of SLA pressure, queue depth, or business urgency. |
| 3 | **Honour an explicitly requested callback.** If the prospect names a time, the agent books that callback, provided the requested time is itself within the permitted window; if it is not, the agent offers the nearest permitted alternatives rather than agreeing to an illegal or non-compliant call. |
| 4 | **Record the reason for delayed contact.** Every delayed lead carries an explicit reason (outside business hours, outside the prospect's permitted window, consent not yet established, do-not-contact, tenant policy exclusion) on the lead record and in reporting, so a delay is never mistaken for a capacity failure. |
| 5 | **Measure response time only against permitted windows.** The SLA clock starts at lead arrival or at the start of the next permitted window, whichever is later. A lead arriving at 21:40 is not "late" when contacted at 08:02. |
| 6 | **Never treat policy as a suggestion.** Calling-hour, consent, and do-not-contact rules are enforced by the platform before dialing, not left to agent judgment; an inbound call is the only case where the prospect has initiated contact, and even then the agent discloses and offers to continue at a better time. |

**Product consequence:** the marketing claim is *"available within your policy"* — not *"always available."* Availability is a configured property of the tenant, bounded by law, consent, and the prospect's stated preferences.

### 5.2 Multilingual communication

The agent converses in English and Spanish and follows a prospect who switches between them mid-conversation, carrying qualification state and context across the switch. **Product significance:** removes the need to staff per language; expands addressable prospects without new hires. **Boundary:** the initial release supports **exactly two languages — English and Spanish** — and this is a deliberate, bounded decision, not a starting point for an open-ended list.

| Aspect | Initial release decision |
| --- | --- |
| Enabled languages | English and Spanish |
| Mid-call switching | Required between the two, preserving qualification state and context |
| Language selection | Follows the prospect: their spoken language and any explicit switch, defaulting to the language of the lead's originating interaction |
| Quality bar | Each language must independently pass the conversation quality threshold (§10.2, metric 8) before it is offered to live prospects; one strong language is not evidence for the other |
| Additional languages | Explicitly out of scope for the initial release (§8.2); added only after per-language quality validation |

**Rationale for two rather than many:** two languages with reliable recognition, accurate knowledge retrieval, and natural responses produce trustworthy conversations. Ten languages with uneven quality produce silent failures that damage the customer's brand and the product's credibility. Language coverage is therefore grown deliberately, one validated language at a time, and never previewed as "experimental" to a live prospect.

### 5.3 Contextual memory
The agent retains what has already been said within a conversation — and, for returning prospects, relevant facts from prior interactions — so the prospect is never asked the same question twice and the conversation builds rather than restarts. **Product significance:** the difference between a script and a conversation; directly affects perceived competence. **Boundary:** memory is scoped to the tenant and the prospect; it is not a general assistant memory and must respect data retention policy (§9).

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

#### 5.8.1 Initial calendar integration scope

| Aspect | Initial release decision |
| --- | --- |
| First provider | **Google Calendar**, developed and verified end to end first |
| Second provider | **Microsoft 365 / Outlook Calendar**, added afterwards on the same integration contract (postponed, §8.2) |
| Availability checking | The agent reads real free/busy for the assigned representative (or a configured pool) before offering a slot; availability is re-checked at the moment of booking, not only when the slot list was built |
| Booking constraints | Representative working hours, configured buffers between meetings, minimum notice before a slot, maximum demonstrations per representative per day, and the tenant's business calendar |
| Timezone handling | Prospect timezone is inferred from context (phone country/area, form locale) and **explicitly confirmed verbally** before booking; slots are shown in the prospect's local time and stored with the representative's timezone; daylight-saving transitions are handled so a booked slot never shifts an hour |
| Duplicate booking prevention | One active demonstration per lead and per prospect-company contact by default; an existing open booking suppresses a second one; booking requests are idempotent so a retry after a failed write cannot create a second event; a conflicting calendar event blocks the slot |
| Rescheduling | The prospect can move an existing demonstration to another valid slot; the old slot is released and the new one written to the calendar and CRM together |
| Cancellation | A cancelled demonstration releases the slot, marks the opportunity appropriately, and triggers the configured follow-up path rather than silently disappearing |
| Confirmation | The prospect receives confirmation on the agreed channel containing time (in their timezone), duration, attendees, and reschedule/cancel options |
| Fallback | If no acceptable slot exists, the agent captures preferred windows for a human callback; it never invents availability or double-books to close the call |

**Boundary:** SalesPilot reads free/busy and writes demonstration events; it does not take over the representative's calendar, edit unrelated events, or become a general scheduling product.

### 5.9 CRM integration
The outcome of each conversation is written back as structured data: contact and company details, qualification answers, score and rationale, transcript, summary, objections, sentiment, and next step. **Product significance:** the CRM becomes an accurate record instead of a partial one, and the AI's work is usable by the rest of the revenue organization.

**Initial scope is one integration, delivered completely:** HubSpot, covering lead and contact creation, duplicate checking against existing contacts, companies, and open opportunities, opportunity/contact update, outcome synchronisation, and the booking reference. **Why one first:** a full integration — including duplicate handling, field mapping, failure recovery, and idempotent writes — is the hard part; a second integration is largely a mapping exercise once the contract is proven. Shipping two half-verified integrations is worse than shipping one that a customer can trust on their first day.

| Integration | Initial release | Notes |
| --- | --- | --- |
| HubSpot | **Included** — complete, verified end to end | Reference implementation of the integration contract |
| Salesforce | Postponed | Same contract, different field mapping and object model; scheduled after HubSpot is stable |

**Boundary:** SalesPilot is not a CRM replacement and does not become the system of record for the customer's pipeline; it writes outcomes and reads only what duplicate prevention and qualification context require (contacts, companies, open opportunities).

### 5.10 Call transcription and summarization
Every conversation produces an accurate transcript and a short, structured summary organized around what the representative needs: who the prospect is, what they want, what was agreed, what is unresolved. **Product significance:** removes manual note-taking and makes every call reviewable without listening to it. **Boundary:** summaries must be faithful to the transcript and are subject to correction by representatives; a disputed summary is a quality signal, not a silent edit.

### 5.11 Automated follow-ups
Leads that are unreachable, undecided, or awaiting a slot enter a defined follow-up sequence with appropriate cadence and channel, and exit it on any qualifying event. **Product significance:** converts "no answer" from a loss into a scheduled retry; closes the gap where most leads currently disappear. **Boundary:** cadence and channels are configured and rate-limited by policy; follow-up attempts obey the same calling-hour rules as first contact; follow-ups never continue after an opt-out.

### 5.12 Human takeover
At any point — by prospect request, agent uncertainty, policy rule, or manager action — a human can join the live call, receiving the conversation so far (transcript, qualification state, objections, sentiment) and continuing without the prospect having to repeat themselves. **Product significance:** makes autonomy safe to deploy, because there is always a competent exit. **Boundary:** takeover requires an available representative; when none is available, the agent must handle the situation within defined fallback rules (commit to a specific callback window, log the escalation reason) rather than stalling.

### 5.13 Business intelligence
Leadership sees conversation-derived metrics across the funnel: contact and booking rates, qualification distribution, objection frequency and trend, language and segment performance, escalation reasons, delayed-contact reasons, and cost per booked meeting. **Product significance:** the sales organization gains evidence for decisions it currently makes from intuition. **Boundary:** analysis is scoped to the tenant's own data in the initial release; no cross-tenant benchmarking until explicitly introduced.

### 5.14 AI conversation evaluation
AI-led conversations are scored against quality criteria — accuracy against approved knowledge, qualification completeness, policy adherence (including calling-hour and disclosure compliance), tone, and outcome correctness — with low-scoring conversations surfaced for human review first. **Product significance:** quality is actively managed rather than assumed; this is the mechanism that keeps explainability honest over time. **Boundary:** evaluation flags and ranks; a human decides on remediation, and corrections feed back into configuration and knowledge.

### 5.15 Cost optimization
Each conversation carries a visible cost, and the platform makes deliberate trade-offs among model capability, latency, and spend, reporting cost per conversation and cost per booked meeting rather than only cost per minute. **Product significance:** AI telephony spend becomes a managed operating line that can be tuned against outcome quality. **Boundary:** cost reduction never silently degrades qualification accuracy or policy adherence; trade-offs are visible in configuration and in reporting.

---

## 6. Main Business Journey

### 6.1 Scenario

**Customer:** Northwind Analytics — B2B SaaS, 40-person company, inside sales team of six, sells an analytics platform by demonstration. CRM: HubSpot. Calendar: Google Calendar. Configured calling window: 08:00–20:00 in the prospect's local time.

**Prospect:** Priya Raman, Director of Operations at a 300-person logistics company. She submitted a "Book a demo" form on Northwind's website at 21:40 her local time — outside Northwind's business hours and outside the configured calling window — and noted "we operate in English and Spanish."

### 6.2 End-to-end journey

| Step | Actor | What happens |
| --- | --- | --- |
| 1 | **Prospect (Priya)** | Submits the demo form: name, work email, company, company size, and the note about English/Spanish operations. |
| 2 | **System (product-level)** | Recognizes the lead as eligible (region permitted, not on do-not-contact list), checks that no existing open opportunity exists, and evaluates contact timing: 21:40 is outside the configured 08:00–20:00 window. The lead is queued for the next permitted window and the delay reason is recorded as *outside permitted calling hours*. |
| 3 | **AI agent** | Calls at 08:02 the next morning — the first permitted window. Opens in English because the form was completed in English, clearly identifies itself as Northwind's AI assistant, and confirms it is a good time to talk. *(Had the form arrived at 14:10, the same rules would have produced contact within minutes.)* |
| 4 | **Prospect** | Confirms, then immediately says: *"Actually, can we do this in Spanish? My team will be the users."* |
| 5 | **AI agent** | Switches to Spanish mid-conversation without restarting, carries over everything already known, and continues qualification in Spanish. |
| 6 | **AI agent** | Qualifies using Northwind's configured criteria: current tooling, number of users, timeline, decision process, and budget range — adapting order to Priya's answers rather than marching through a script. |
| 7 | **Prospect** | Asks two product questions: whether the platform supports Spanish-language dashboards, and whether it integrates with their existing ERP. |
| 8 | **AI agent** | Answers both from Northwind's approved knowledge base. For the ERP question, the knowledge confirms the specific integration exists; for the dashboards question, it states what is documented and explicitly does not overpromise. |
| 9 | **Prospect** | Raises an objection: *"We're already evaluating a competitor and their price is lower."* |
| 10 | **AI agent** | Acknowledges the objection, retrieves the approved competitive positioning statement, avoids disparaging the competitor, does not offer a discount (no authority to do so), and records the objection as `pricing / competitor` with the exact phrasing. |
| 11 | **AI agent** | Checks Priya's timezone explicitly, offers demonstration slots in her local time, and Priya selects Thursday 10:00 her time. The agent re-checks availability, books the appropriate representative (Spanish-capable, mid-market) without creating a duplicate, and confirms in writing by the agreed channel. |
| 12 | **AI agent** | Closes the call, thanks Priya, and states what happens next. |
| 13 | **System** | Produces the transcript, structured summary, qualification record with evidence, score with rationale, objections, sentiment arc, cost, booking confirmation, and the recorded delay reason for first contact; writes all of it to HubSpot and attaches the brief to the calendar event. |
| 14 | **Sales representative** | Reads the AI brief before the demo: Priya is Spanish-speaking, evaluating a competitor on price, asked about ERP integration, 300 users, decision by end of quarter. Walks in prepared. |
| 15 | **Sales Manager** | Sees the booking in the dashboard, notes the competitor objection trend, and reviews the call because it scored slightly below the quality bar on "objection handling depth." The response-time report shows first contact at 08:02 with reason *arrived outside permitted hours* — correctly counted as on time, not as a delay. |

### 6.3 Required product behaviours in this journey

- **Contact timing:** contact happens immediately when permitted; otherwise at the first permitted window, with the reason recorded and reported. No attempt is made outside the window, and the lead is never silently dropped in the interval.
- **Explicit callbacks:** if the prospect names a time, that callback is honored when it falls inside the permitted window; if it does not, the nearest permitted alternatives are offered.
- **Language switching** must preserve qualification state; the prospect must not be asked anything twice.
- **Answers** must trace to approved knowledge, and absence of knowledge must produce an admission, not improvisation.
- A pricing objection must not result in the AI inventing a discount or a commitment.
- **Booking** must land on a representative who can actually conduct the demo (language capability, segment, availability), in the prospect's confirmed timezone, exactly once.
- The CRM record must be complete enough that the representative does not need to listen to the recording.

### 6.4 Possible failure scenarios and required behaviour

| Failure | Required behaviour |
| --- | --- |
| Lead arrives outside permitted calling hours | Queue for the next permitted window; record the reason; make no attempt before it. Never treat the wait as a call failure. |
| Prospect does not answer | Leave a compliant, brief message where permitted; schedule follow-up per cadence within permitted windows; record disposition; never call repeatedly within a prohibited interval. |
| Prospect requests a callback outside permitted hours | Offer the nearest permitted alternatives; accept the requested time only if policy allows; record the constraint on the lead. |
| Call quality or recognition degrades | Ask the prospect to repeat once; if degradation persists, offer a callback, escalate or transfer, and mark the call as quality-degraded for review. |
| Prospect asks something not in the knowledge base | State plainly that it cannot confirm, capture the question, commit to a follow-up by a human, and flag the question as a knowledge gap. |
| Prospect becomes hostile or requests a human | Comply immediately — transfer if a representative is available; otherwise commit to a specific callback window and log the escalation reason. |
| No demonstration slots match the prospect's availability | Capture preferred windows, offer a human callback, and do not fabricate availability. |
| Slot taken between offer and confirmation | Re-check availability at booking time; offer the next valid slot instead of double-booking. |
| Booking succeeds but CRM write fails | Surface the booking to the human queue with the conversation record; retry idempotently so no duplicate event is created; never silently drop an outcome. |
| Duplicate lead already in an active opportunity | Suppress the automated call and route to the owning representative instead of contacting the prospect twice. |
| Prospect opts out mid-call | Stop the conversation immediately, record the opt-out, and enforce it across all future outreach. |
| AI confidence falls below threshold on qualification | Do not guess; mark the answer as unknown with evidence, make the score's uncertainty explicit, and route to human review rather than emitting a confident wrong score. |

---

## 7. Product Differentiation

Five differentiators, in priority order. Each is stated as a product commitment with its customer value and business impact.

### 7.1 Explainable AI (primary differentiator)

**Feature:** Every AI judgment — score, qualification answer, objection classification, recommended next step — is accompanied by the specific conversation evidence that produced it, and any human can override it, with the override recorded and fed back.

**Customer value:** Sales leaders can trust the system before they trust it blindly. Auditing a lead takes seconds instead of a recording listen. Disagreements become improvement input rather than frustration.

**Business impact:** Removes the primary adoption blocker for AI in revenue organizations — "I can't defend this to my board or my reps." Makes quality management possible at scale, and creates a defensible position against black-box competitors, because trust is accumulated, not asserted.

### 7.2 Multilingual conversations (including mid-call switching)

**Feature:** The agent converses in English and Spanish and follows the prospect when they change language mid-call, carrying qualification state across the switch.

**Customer value:** Sellers reach prospects in the language that prospect thinks in, without hiring per language. Prospects who would otherwise disengage politely stay engaged.

**Business impact:** Directly expands addressable pipeline without headcount, and is measurable (booking rate by language, language-switch frequency, drop-off after switch). A concrete, demonstrable capability rather than a roadmap promise — because the scope is two validated languages, not a list of ten.

### 7.3 Human takeover with full context

**Feature:** A human can join a live conversation at any moment and continue from where the AI was, with the transcript, qualification state, objections, and sentiment already in front of them.

**Customer value:** Autonomy becomes safe to deploy. The representative's first sentence is informed, not "sorry, can you start again."

**Business impact:** The enabling condition for selling an autonomous agent at all — commitment-averse buyers need a guaranteed exit. Also converts AI failure from a bad customer experience into a recoverable one, protecting brand and retention.

### 7.4 Automated sales intelligence

**Feature:** Structured, comparable conversation data — objections by type and frequency, qualification gaps, topics, sentiment, quality scores, contact-delay reasons — delivered as business reporting rather than raw transcripts.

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
| **Conversation** | Outbound calls to new leads; inbound calls to a dedicated sales number; English and Spanish with mid-call switching; interruption handling and clarification recovery; enforcement of calling-hour, consent, and do-not-contact policy before dialing. |
| **Contact timing** | Immediate contact when permitted; queued contact at the next permitted window otherwise; honoured prospect-requested callbacks within permitted windows; recorded delay reason on every delayed lead. |
| **Knowledge** | RAG over customer-approved knowledge sources; explicit "I cannot confirm" behaviour; knowledge-gap capture. |
| **Qualification** | Configurable qualification questions; structured answer capture; explainable scoring with evidence; human override recorded as feedback. |
| **Booking** | Google Calendar availability lookup and demonstration booking; explicit timezone confirmation; duplicate-booking prevention; rescheduling and cancellation; confirmation to prospect; event creation with brief attached. |
| **CRM** | HubSpot only, complete: lead/contact creation, duplicate checking, opportunity/contact update, outcome synchronisation, booking reference. Salesforce follows on the same integration contract (§8.2). |
| **Records** | Transcript, structured summary, qualification record, objections, sentiment, score rationale, per-call cost, contact-delay reason. |
| **Follow-up** | Configured cadence for unanswered and undecided leads within permitted windows; opt-out enforcement. |
| **Escalation** | Live human takeover with context handoff; fallback when no human is available. |
| **Insight** | Funnel and booking dashboards; objection and qualification reporting; contact-delay and response-time reporting split by capacity vs. policy; AI conversation quality evaluation queue. |
| **Administration** | Tenant workspace configuration, users and roles, knowledge approval, calling hours and permitted windows, do-not-contact enforcement, audit log, usage and cost visibility. Platform-level tenant provisioning and health are a separate role (§4.6). |

### 8.2 Postponed (planned, but not in the initial release)

| Area | Why postponed |
| --- | --- |
| **Salesforce integration** | One integration must be complete and verified before a second is built; Salesforce then follows the same contract with its own field mapping. |
| **Microsoft 365 / Outlook Calendar** | Google Calendar is verified first; Microsoft 365 follows on the same integration contract. |
| **Languages beyond English and Spanish** | Each language needs its own measured quality bar before it can be sold; two reliable languages beat ten unreliable ones. |
| **Outbound campaign sequencing at scale** (large list management, A/B scripts) | Valuable, but a workflow product of its own; the initial release proves the single-call loop first. |
| **Email and messaging channels** | Channel expansion, not conversation improvement. |
| **Cross-tenant benchmarking and industry comparison reporting** | Requires a privacy and consent posture that should not be designed hastily. |
| **Custom voice persona / voice cloning per brand** | Brand value is real but secondary to trust, coverage, and cost in the first release. |
| **Deep analytics export and warehouse sync** | The initial dashboards answer the first questions; deeper analytics follow proven demand. |
| **Automated coaching recommendations to representatives** | Depends on accumulated evaluation data that the initial release is still generating. |

### 8.3 Explicitly outside initial scope

| Excluded | Reason |
| --- | --- |
| **Operating as a full CRM** | SalesPilot writes to the customer's CRM; it does not replace it. |
| **Negotiating price, terms, discounts, or contracts** | The agent has no commercial authority; overpromising is an existential risk. |
| **Providing legal, financial, medical, or regulated advice** | Requires licensing and compliance frameworks not in scope. |
| **Regulated outbound telephony (e.g. debt collection, healthcare outreach) in v1** | Jurisdiction-specific consent and disclosure regimes require dedicated treatment. |
| **Calling outside configured permitted hours, for any reason** | Policy and law are preconditions, not trade-offs; SLA pressure never justifies a violation. |
| **Payment collection** | Not part of the sales-conversation loop. |
| **Video, screen sharing, or live product demonstration by the AI** | The AI books the demonstration; it does not perform it. |
| **Replacing human closing** | The product's objective is to deliver qualified, prepared, booked conversations to humans. |
| **Pretending to be human** | The agent discloses that it is an AI when required by law or when asked, without exception. |
| **Unsupervised contact without consent/DNC compliance** | Compliance is a precondition, not a feature flag. |
| **Cross-tenant data sharing or model training on customer conversations by default** | Data isolation is a product guarantee; any use beyond the tenant's own operation requires explicit opt-in. |

**Guardrail against feature expansion:** any proposed addition must be evaluated against one question — *does it improve trust, coverage, or economics of the demo-booking loop?* If not, it belongs in the postponed or excluded list until the initial loop meets its success criteria.

---

## 9. Non-Functional Product Requirements

These are product-level requirements and **initial targets** — not measured results, and not implementation decisions. They define what the product must achieve; how it is achieved belongs to later modules.

### 9.1 Voice and conversation performance

| Requirement | Initial target / expectation | Guardrail |
| --- | --- | --- |
| **Voice response latency** — measured from the end of the prospect's speech to the start of meaningful agent audio | Median ≤ 1.0 s; 95th percentile ≤ 2.0 s | Latency tuning must never degrade knowledge accuracy, qualification completeness, or policy adherence; when the agent needs more time, it uses a natural holding phrase rather than silence or a rushed answer |
| **Perceived responsiveness under load** | Latency targets hold at the configured concurrency ceiling, not only in isolation | Congestion must not be passed on to the prospect as long pauses or dropped turns |
| **Human takeover connection time** | Representative connected and speaking within 10 s of accepting a takeover, 95th percentile | If connection fails, the agent continues the call and commits to a callback rather than leaving silence |
| **Audio quality** | Intelligible speech for the prospect on a normal mobile connection; degradation detected and handled (§6.4) | A call that cannot be conducted intelligibly is ended politely with a callback commitment, not continued |

### 9.2 Availability and capacity

| Requirement | Initial target / expectation | Guardrail |
| --- | --- | --- |
| **Call-handling availability** | 99.9% monthly, measured during each tenant's permitted calling windows | Maintenance must be scheduled outside customer calling windows |
| **Configuration and analytics availability** | 99.5% monthly | Degraded analytics never blocks live call handling |
| **Inbound failure behaviour** | Inbound call routes to a human, or to a clear message with a callback commitment; never dead air or a silent drop | Failure must be visible in reporting and attributed to the platform, not to the lead |
| **Outbound failure behaviour** | Unreachable platform pauses outbound dialing and reschedules the affected leads within permitted windows; leads are never marked as attempted when no call occurred | No lead is silently consumed by a platform outage |
| **Concurrent call capacity (planning assumption, to be validated)** | 25 concurrent calls per tenant by default, configurable upward; platform designed for 1,000 concurrent calls per region | Demand beyond capacity queues with a bounded wait and a callback offer; calls are never dropped without a recorded reason |

### 9.3 Data retention and lifecycle

| Requirement | Initial target / expectation |
| --- | --- |
| **Audio recording retention** | 90 days by default, tenant-configurable within platform limits |
| **Transcript and structured record retention** | 24 months by default, tenant-configurable |
| **Consent, opt-out, and do-not-contact records** | Retained in minimal form for as long as required to honour them, independently of other retention settings |
| **Retention transparency** | The active retention policy is visible to tenant administrators and applied uniformly; no hidden copies exist outside the stated policy |
| **Deletion on request** | Tenant-initiated deletion of an individual prospect's data completed within 30 days, with confirmation; statutory hold exceptions disclosed in advance |

### 9.4 Backup, recovery, and continuity

| Requirement | Initial target / expectation |
| --- | --- |
| **Recovery point objective (RPO)** | ≤ 15 minutes for conversation records, qualification data, and booking state |
| **Recovery time objective (RTO)** | ≤ 4 hours for access to core conversation and booking records |
| **Booking integrity under recovery** | Recovery must not create duplicate calendar events or duplicate CRM records; idempotent booking and write behaviour is a prerequisite |
| **Configuration recoverability** | Tenant configuration (knowledge, qualification criteria, calling policy) is recoverable to a recent known-good state |

### 9.5 Data export and portability

| Requirement | Initial target / expectation |
| --- | --- |
| **Full tenant export** | On request, a machine-readable export of transcripts, structured records, qualification data, scores with rationale, booking references, and cost data, in a documented format |
| **Export scope** | Complete for the tenant's own data; never includes another tenant's data |
| **Exit support** | A customer leaving the platform can obtain their full data before termination; export is not used as a retention lever |

### 9.6 Security, privacy, and compliance

| Requirement | Initial target / expectation |
| --- | --- |
| **Tenant isolation** | Strict separation of data and configuration between tenants at every layer of the product, including search, memory, analytics, and logs |
| **Encryption** | Data encrypted in transit and at rest |
| **Access control** | Role-based access with least privilege; tenant administrators cannot see platform-wide data; platform operators have no standing access to tenant conversation content |
| **Auditability** | Every configuration change, data access by platform staff, and score override is logged with actor, time, and before/after state |
| **Consent and disclosure** | Consent status and calling permission are checked before dialing; AI identity is disclosed when required by law or when asked |
| **Data minimisation** | Only data needed for the sales conversation, qualification, and reporting is retained; sensitive data encountered incidentally is not repurposed |
| **No default cross-tenant use** | Customer conversations are not used to train shared models by default; any such use requires explicit opt-in and is revocable |
| **Deletion guarantees** | Deletion propagates to derived artefacts — summaries, indexes, analytics aggregates — within the stated window, except where a legal hold or opt-out record must persist |
| **Regulatory posture** | The platform supports the customer's own compliance obligations (calling hours, consent, recording notice); it does not substitute for the customer's legal assessment |

**Note:** all figures in §9 are targets to be validated by measurement. No figure here may be presented to a customer as a guarantee until it has been measured over a defined window and recorded as a measured result.

---

## 10. Success Criteria

### 10.1 How to read this section

All figures below are **targets** — hypotheses to be validated, not measured results and not claims. Each has a measurement definition and a guardrail. Numbers must be replaced with measured values after the first full quarter of customer operation; until then, no target may be presented to a customer as a guarantee.

### 10.2 Metric framework

| # | Metric | Definition (measurement) | Target (hypothesis) | Guardrail |
| --- | --- | --- | --- | --- |
| 1 | **Qualification accuracy** | Agreement between AI-assigned qualification outcome and a human reviewer's judgment on a sampled set of conversations. Reported as agreement rate and as per-criterion agreement. | ≥ 85% overall agreement on sampled calls | Any criterion below 75% agreement blocks rollout of that criterion as an automated decision |
| 2 | **Appointment booking success** | Booked demonstrations ÷ qualified conversations where a demonstration was the correct next step. | ≥ 60% | Booking rate must not rise due to overpromising; measured jointly with objection and quality scores |
| 3 | **Conversation completion** | Conversations ending with a recorded, interpretable outcome (booked, disqualified with reason, callback scheduled, escalated, opted out) ÷ conversations started. | ≥ 90% | Calls abandoned or ending in silence count as failures, not exclusions; leads blocked by calling policy are reported separately, not hidden |
| 4 | **Response latency (lead → first contact)** | Time from lead arrival — or the start of the next permitted calling window, whichever is later — to the start of the first contact attempt. Reported at median and 90th percentile, split by delay cause (capacity vs. policy). | Median ≤ 5 minutes; p90 ≤ 30 minutes inside permitted windows | Policy-blocked time is never counted as latency failure; every policy-delayed lead must still show a recorded reason and a scheduled next attempt |
| 5 | **Human escalation rate** | Conversations transferred to or requiring human follow-up ÷ total conversations, with reason breakdown (prospect request, low confidence, policy, technical). | ≤ 20% overall | Escalation below target must not come from the agent avoiding legitimate handoffs |
| 6 | **Cost per call / cost per booked meeting** | Fully allocated conversation cost (voice + model + platform) per completed conversation, and per booked demonstration, by segment and language. | Cost per booked meeting must decline quarter over quarter at stable quality | Cost reduction must not reduce qualification accuracy, booking rate, or policy adherence |
| 7 | **Customer satisfaction** | Two measures: prospect-reported post-call rating where collected, and the buying customer's quarterly satisfaction with the platform. | Prospect rating ≥ 4.0 / 5; customer satisfaction ≥ 8 / 10 | Satisfaction is measured against human-handled baselines, not in isolation |
| 8 | **Conversation quality score** (supporting) | Composite evaluation score across knowledge accuracy, qualification completeness, policy adherence, and tone — assessed **separately per language**. | ≥ 85% of conversations above the quality bar in each enabled language | A language below the bar is not offered to live prospects until corrected |
| 9 | **CRM write completeness** (supporting) | Conversations whose CRM record passes completeness validation (required fields, score rationale, summary present) ÷ conversations with a CRM record. | ≥ 98% | A missing record is a lost outcome, not a sync delay |
| 10 | **Explainability auditability** (supporting) | Sampled AI decisions in which a reviewer can identify the supporting evidence without listening to the recording. | ≥ 95% | Below 95% halts new-customer onboarding until corrected |
| 11 | **Policy adherence** (supporting) | Sampled and system-verified conversations with no attempt outside permitted calling hours, no contact after opt-out, and correct AI disclosure where required. | 100% — zero tolerance | Any confirmed violation is treated as an incident, not a KPI miss |

### 10.3 Targets versus measured results

The product specification intentionally separates these:

| Category | Meaning | Status in this document |
| --- | --- | --- |
| **Targets** | Hypotheses about acceptable performance, used to design and prioritize. | Stated above and in §9; unvalidated. |
| **Measured results** | Actual observed values from named customers over a defined period. | None available yet — the product has not been operated. |

**Rule:** no measured result may be reported until a definition, a data source, and a measurement window exist. When measured results become available, they are recorded in the product's reporting surfaces and in a later revision of this document — never inferred from targets.

---

## 11. Decisions Recorded in This Module

| # | Decision | Rationale |
| --- | --- | --- |
| 1 | SalesPilot AI is defined as an autonomous AI voice agent **plus** CRM write-back, not a dialer and not a CRM. | CRM write-back is what makes the conversation data useful; the dialer alone is a commodity. |
| 2 | The initial use case is **B2B SaaS demo booking**, exclusively. | Narrow loop with a clear conversion event, measurable economics, and a well-defined buyer. |
| 3 | Humans are not removed from the loop; they are moved to high-judgment moments via escalation and takeover. | Autonomy without an exit is unsellable and unsafe. |
| 4 | **Contact timing is policy-first:** immediate contact only when consent and permitted hours allow; otherwise queue to the next permitted window, honour requested callbacks within it, and always record the delay reason. | Speed and compliance are both requirements; policy wins. "Always available" is not a supportable claim. |
| 5 | Explainability is mandatory for every AI judgment, not an add-on. | Trust is the adoption blocker; it is also the strongest differentiator. |
| 6 | Launch languages are **exactly English and Spanish**, with mid-call switching required and a per-language quality bar. | Two reliable languages produce trustworthy conversations; a long language list produces silent failures. Expansion is deliberate and validated. |
| 7 | The administrator role is **split**: Tenant Administrator (customer organization) and SalesPilot Platform Operator (platform-wide). | Different permissions, different risks, different owners; combining them creates privilege and audit problems. |
| 8 | **Google Calendar is the first calendar integration**, with availability checking, confirmed timezones, duplicate prevention, and reschedule/cancel in scope; Microsoft 365 follows on the same contract. | Booking is the conversion event and cannot be approximate; one verified provider beats two half-built ones. |
| 9 | **HubSpot is the only CRM integration in the initial release**, delivered completely (creation, duplicate check, outcome sync, booking reference); Salesforce follows on the same contract. | Duplicate handling and failure recovery are the hard parts; the second integration is then a mapping exercise. |
| 10 | The AI has no commercial authority — no pricing, discounts, terms, or contractual commitments. | Prevents the highest-consequence failure mode in an autonomous sales agent. |
| 11 | Success is measured as cost per booked meeting, qualification accuracy, and policy adherence, alongside booking rate. | Prevents optimizing for volume or cost at the expense of pipeline quality or compliance. |
| 12 | Non-functional requirements are defined as product targets (§9), not implementation choices. | Sets the bar without pre-empting later modules' design decisions. |
| 13 | All metrics in §10 are targets, explicitly unvalidated; measured results require definitions and windows. | Prevents target figures from being repeated as performance claims. |
| 14 | Future verticals (real estate, education, insurance, e-commerce, support) are expansion candidates, not commitments. | Keeps the initial release focused; extension should be configuration, not redesign. |
| 15 | Regulated outbound telephony, payments, and advice-giving are explicitly excluded from v1. | Compliance and licensing burden would distort the product's shape. |
| 16 | No cross-tenant benchmarking or default training on customer conversations. | Data isolation is a product guarantee and a selling point. |

### 11.1 Assumptions and open questions carried forward

These are recorded as assumptions, not as decisions, and are not resolved in this module:

1. The target buyer will accept an AI agent contacting their prospects without a human listening in, provided takeover exists and disclosure rules are met.
2. English and Spanish are sufficient to demonstrate multilingual value to the initial segment; no third language is required to close the first customers.
3. Demo booking can be reliably completed inside a single call, including the timezone confirmation step, without a scheduling round-trip.
4. Qualification criteria can be expressed as configurable questions with weights rather than bespoke logic per customer.
5. HubSpot covers enough of the target segment to validate demand before Salesforce is built.
6. Google Calendar covers enough of the target segment to validate booking before Microsoft 365 is built.
7. The economics of voice plus model cost support a viable per-meeting price at the target call volume, including the cost of queued and retried attempts.
8. Prospects will accept an AI disclosure at the start of the call without materially reducing booking rate.

**Module 1.1 is complete and awaiting review. Module 1.2 has not been started.**
