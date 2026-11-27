# SalesPilot AI — User Personas
## Module 1.2 · Part 1 of 2: Personas, Jobs to Be Done, User Stories

| Field | Value |
| --- | --- |
| Document | User Personas, Jobs to Be Done, User Stories |
| Module | 1.2 (Part 1) |
| Version | 0.1 (Draft) |
| Status | Awaiting review — Module 1.3 not started |
| Depends on | `docs/product/product-vision.md` v0.2 (Module 1.1) |
| Companion | `docs/product/user-journeys.md` (Module 1.2, Part 2) |
| Scope | Product design and UX definition. No architecture, schemas, APIs, or code. |

---

## 0. Source of Truth, Scope, and One Open Conflict

### 0.1 Authority

`product-vision.md` v0.2 is the authoritative source for product decisions. This document adds experience detail; it does not redefine product scope. Where a statement here is more specific than Module 1.1, it is an elaboration of an approved decision, not a new one.

### 0.2 Language decision — conflict requiring approval (INC-01)

| Source | Recorded launch languages |
| --- | --- |
| Module 1.1 v0.2 — §5.2, §8.1, §11 decision #6, §11.1 assumption 2 | **English and Spanish**, with mid-call switching |
| Module 1.2 instruction (this module) | **English and Hindi**, with mid-call switching; Spanish and Punjabi explicitly excluded |

These cannot both be true. This module follows the **Module 1.2 instruction** because it is the most recent explicit direction, and every language example, acceptance criterion, and dialogue in this document and its companion uses **English and Hindi only**. Module 1.1 has **not** been modified.

**Consequence:** Module 1.1 is now internally inconsistent with the approved launch pair throughout — §1.4 (commitment example), §3.1 (target profile), §5.2 (language capability), §6.1–6.2 (the Priya scenario), §7.2 (differentiator), §8.1–8.2 (scope), §10.2 metric 8 (per-language quality), §11 decision #6, and §11.1 assumption 2. If English + Hindi is confirmed, Module 1.1 must be revised to v0.3 before Module 1.3. If English + Spanish stands, every Hindi reference in this module is replaced one-for-one with Spanish; no other content changes. Full register in §7.

### 0.3 What this document is not

No database tables, API contracts, service boundaries, model selection, or implementation. UI surfaces are named generically (workspace, review queue, configuration console) because the experience must be defined before screens are designed.

### 0.4 Illustrative cast used throughout

| Persona | Illustrative profile |
| --- | --- |
| Organization Owner | Karan Malhotra — co-founder and CRO, Northwind Analytics (B2B SaaS, ~40 people, 6 representatives) |
| Sales Manager | Sneha Iyer — mid-market sales manager, 3 representatives |
| Sales Representative | Daniel Fernandes — account executive, mid-market, English and Hindi |
| AI Voice Agent | Aria — Northwind's configured agent (non-human) |
| Platform Administrator (tenant side) | Rhea Kapoor — Revenue Operations lead at Northwind |
| Platform Administrator (platform side) | SalesPilot on-call operations engineer (internal) |
| Prospect (used in journeys) | Ananya Rao — Director of Operations, 300-person logistics company, Pune; English and Hindi |

Profiles are illustrative examples of a role, not additional personas.

---

## 1. The Persona Set

SalesPilot AI has **five personas**. Persona 5 has **two distinct responsibilities** — customer-side tenant configuration and platform-wide operation — which Module 1.1 separated (§4.5, §4.6) because they hold different permissions and carry different risk.

| # | Persona | Type | Primary relationship to the product | Time in product |
| --- | --- | --- | --- | --- |
| 1 | Organization Owner | Human, economic buyer | Approves, governs, reviews outcomes | Weekly glance, monthly review |
| 2 | Sales Manager | Human, operational owner | Configures quality, reviews AI judgment, coaches | Daily |
| 3 | Sales Representative | Human, revenue owner | Consumes qualified leads, runs demos, takes over calls | Daily, in bursts |
| 4 | AI Voice Agent | Non-human actor | Conducts the conversation and produces the record | Continuous during calling windows |
| 5 | Platform Administrator | Human, two responsibilities | (a) Configures the tenant; (b) operates the platform | (a) Setup + periodic; (b) continuous |

**Why the AI agent is a persona:** its behaviour is a product surface with its own objectives, constraints, and failure modes. Designing for it is how the product avoids promising capabilities it cannot honour.

---

## 2. Persona Specifications

### 2.1 Organization Owner

**Role description.** The economic buyer and accountable executive for pipeline and sales cost. Typically a founder, CEO, CRO, or VP Sales at a 20–200 person B2B SaaS company. Approves the platform, sets the policy envelope the AI operates inside, and judges the product on outcomes rather than features. Does not configure the system and should never need to.

**Primary goals (ranked).**
1. Increase booked, qualified demonstrations without proportional headcount.
2. Make the cost of AI-led selling predictable and defensible per booked meeting.
3. Be certain the agent represents the company accurately and never violates calling policy.
4. See where leads are lost — including the ones that currently disappear silently.

**Responsibilities.**
- Approves spend, plan limits, and expansion.
- Sets the calling-hour policy, permitted segments, and regions.
- Approves language enablement.
- Owns brand, legal, and compliance risk arising from AI-led contact.
- Reviews performance monthly and decides on renewal or expansion.

**Pain points.**
- AI spend feels like an open-ended bill with no per-outcome denominator.
- Cannot tell whether a slow first contact was a capacity problem or a policy one.
- Fears a single bad AI call becoming a public or legal problem.
- Cannot defend an AI-generated score to a board or a rep without evidence.
- Suspects lead loss but cannot see it in the CRM.

**Motivations.**
- Growth efficiency — more pipeline from the same team.
- Control and auditability over an autonomous system.
- Evidence for board and finance conversations.
- Competitive differentiation through multilingual coverage.

**Typical activities.**
- Weekly: scan the business summary for bookings, cost per meeting, and any policy incident.
- Monthly: review funnel, delay reasons, escalation trends, and language split.
- Quarterly: decide plan, segments, and whether to expand languages or seats.
- Ad hoc: approve a policy change or respond to an incident notice.

**Expected platform interactions.**
- A business summary organized around outcomes, not call volume.
- Cost per call and cost per booked meeting, by segment and language.
- A policy-adherence indicator that is either clean or explicitly incident-flagged.
- Drill-down from any aggregate to the conversations behind it.
- Export of the underlying data without a support ticket.

**Important decisions.**

| Decision | Why it matters | What the owner needs to decide it well |
| --- | --- | --- |
| Approve or expand the platform | Commits budget and operational change | Cost per booked meeting vs. human baseline; booking volume trend |
| Set calling hours and permitted segments | Defines legal and brand exposure | Policy adherence record; complaint and opt-out counts |
| Enable another language | Expands reach but adds quality risk | Per-language quality score and booking rate, not vendor claims |
| Raise plan or concurrency limits | Unlocks volume, raises spend | Utilization, queue behaviour, marginal cost per meeting |
| Renew | Continues a dependency | Multi-quarter outcome trend and data portability confidence |

**Success indicators.**
- Cost per booked meeting declines quarter over quarter at stable quality (Module 1.1 §10.2, metric 6).
- Booked demonstrations grow without equivalent headcount growth.
- Policy adherence is 100%, with zero confirmed violations (metric 11).
- The owner can explain any lead's score without a specialist.
- Zero surprises in billing.

**Out of role.** Does not write qualification questions, edit knowledge, assign leads, or review individual calls routinely. If the owner is doing these, the product has failed the Sales Manager persona.

---

### 2.2 Sales Manager

**Role description.** The front-line manager who owns pipeline quality and the team's selling behaviour. Translates the owner's commercial intent into configured qualification, assignment, and booking rules; audits AI judgment; coaches representatives. This is the persona with the highest configuration authority and the highest volume of review work.

**Primary goals (ranked).**
1. Guarantee consistent qualification on every lead, in both English and Hindi.
2. Keep representatives on qualified, prepared conversations only.
3. Diagnose a drop in conversion quickly, with evidence rather than opinion.
4. Make the AI's judgment auditable and correctable.

**Responsibilities.**
- Defines qualification questions and scoring weights.
- Defines representative assignment (segment, language, capacity).
- Reviews the AI quality queue and overrides scores with reasons.
- Owns booking rules: buffers, notice, daily caps, meeting types.
- Coaches representatives using conversation evidence.
- Feeds knowledge gaps and recurring objections back to the knowledge owner.

**Pain points.**
- Cannot verify whether AI qualification matches their own judgment at a glance.
- Has no efficient way to sample quality; listening to recordings does not scale.
- Cannot distinguish capacity delay from policy delay when a lead goes cold.
- Config changes feel risky — one bad weight affects every call silently.
- Does not know whether Hindi conversations are as good as English ones.
- Representatives dispute AI summaries, and there is no clean resolution path.

**Motivations.**
- A pipeline whose quality they can defend.
- Credible coaching grounded in quotes, not recollection.
- Control without micromanagement.
- Recognition for conversion improvement.

**Typical activities.**
- Daily: scan the quality queue and the live call list; act on flagged calls.
- Daily: confirm or override AI qualification on a sample.
- Weekly: review objection trends and knowledge gaps; adjust a weight or question.
- Monthly: review language and segment performance; report to the owner.
- Ad hoc: handle a representative dispute or an escalated call.

**Expected platform interactions.**
- Configuration with validation, preview, and version history.
- A quality queue ranked worst-first, with evidence quotes.
- One-click override with a required reason.
- Live call visibility with an attention signal, not raw noise.
- Trend views by objection type, criterion, language, and segment.

**Important decisions.**

| Decision | Why it matters | What the manager needs to decide it well |
| --- | --- | --- |
| Is this lead qualified? | Drives rep time and forecast | Criterion-level answers with the prospect's own words |
| Is the AI's evaluation correct? | Keeps the quality system honest | Scorecard, evidence, and transcript in one view |
| Change a qualification weight? | Changes every future score | Preview of impact and version history |
| Which representative gets a lead? | Determines show rate and language fit | Language capability, segment, capacity, existing bookings |
| Is a gap a knowledge problem or a configuration problem? | Routes the fix correctly | Gap frequency and the phrasing that triggered it |

**Success indicators.**
- Qualification agreement ≥ 85% on sampled calls (metric 1).
- Escalation rate ≤ 20%, with reasons that make sense (metric 5).
- Quality score above bar in **each** language, not just English (metric 8).
- Review queue cleared at a sustainable cadence; median review time under target.
- Fewer representative disputes over lead quality quarter over quarter.

**Out of role.** Does not set calling-hour policy (owner), approve knowledge sources (tenant administrator), or run demonstrations (representative).

---

### 2.3 Sales Representative

**Role description.** The account executive or SDR who runs demonstrations and closes. Consumes the AI's output rather than configuring it. Joins live calls when escalation occurs. Judges the product almost entirely by one question: *did I walk into this demo better prepared than I would have been without it?*

**Primary goals (ranked).**
1. Walk into every demo knowing who the prospect is, what they want, and what is unresolved.
2. Spend no time on unqualified screening calls.
3. Never be double-booked or scheduled outside working hours.
4. Join an escalated call already informed.

**Responsibilities.**
- Runs demonstrations and closes.
- Accepts or disputes AI-qualified leads.
- Takes over live calls when requested or when flagged.
- Records the post-demo outcome.
- Flags inaccurate summaries and missing context.
- Reschedules or cancels when necessary.

**Pain points.**
- Thin CRM notes that say "interested" and nothing else.
- Joining an escalated call cold, then asking the prospect to repeat themselves.
- Distrust of AI summaries after one visibly wrong detail.
- Being assigned a lead whose language they do not speak.
- Double bookings and demos scheduled at bad times.
- Admin work after hours.

**Motivations.**
- Higher win rate from better-prepared conversations.
- Time returned — no screening, no note-taking.
- Fair attribution of pipeline.
- Confidence that the brief is accurate.

**Typical activities.**
- Morning: review today's and tomorrow's demos and their briefs.
- During the day: take over flagged calls; run demos.
- After each demo: record outcome and any correction.
- Weekly: dispute or confirm AI summaries; give feedback on lead quality.

**Expected platform interactions.**
- A short brief per demo: who, what they want, key facts, objections, open questions.
- Instant access to the transcript section behind any claim.
- One action to take over a call, with context already loaded.
- One action to reschedule, with the prospect's timezone shown.
- A lightweight dispute path for an inaccurate summary.

**Important decisions.**

| Decision | Why it matters | What the representative needs to decide it well |
| --- | --- | --- |
| Accept or dispute a qualified lead | Protects their time and the forecast | Score with evidence, not just a number |
| Take over this call now? | Prospect experience and outcome | Live transcript, sentiment, and qualification state |
| Reschedule or cancel? | Calendar integrity and prospect trust | Availability, timezone, and booking history |
| Is the summary accurate? | Determines whether they can trust the next one | Transcript linked to each summary claim |

**Success indicators.**
- Brief reviewed before demo (target: ≥ 90% of demos).
- Zero repeated qualification questions after takeover or language switch.
- Zero double bookings.
- Demo show rate at or above the human-only baseline.
- Dispute rate low and falling; disputes resolved without support tickets.

**Out of role.** Does not change qualification criteria, knowledge, calling policy, or assignment rules.

---

### 2.4 AI Voice Agent (non-human actor)

**Role description.** The autonomous agent that conducts the sales conversation. It is configured, not employed: it inherits qualification criteria, knowledge, booking rules, and policy from the organization. Its persona exists so the product can be designed around what it may and may not do.

**Primary goals (ranked).**
1. Reach the prospect at the earliest permitted moment.
2. Answer accurately from approved knowledge, or admit the gap.
3. Qualify against the configured criteria and capture evidence.
4. Book a demonstration with a representative who can actually run it.
5. Hand off cleanly the moment a human is needed.

**Responsibilities.**
- Disclose that it is an AI, in the first turn, by default.
- Represent the company truthfully; never invent product, pricing, or contractual claims.
- Respect calling hours, consent, do-not-contact, and opt-outs.
- Follow the prospect's language, including mid-call switching.
- Capture structured answers, objections, and sentiment with evidence.
- Produce an accurate transcript and summary for every conversation.

**Constraints it operates under (its "pain points").**
- Cannot see, cannot read documents sent mid-call, cannot negotiate price or terms.
- May mishear names, numbers, or accents, especially under degraded audio.
- Encounters topics outside approved knowledge.
- Faces interruptions, hostility, silence, and code-switching.
- Cannot act outside the tenant's policy even under pressure to hit a target.
- Has no authority to promise a capability, discount, or date.

**Motivations (design intent).**
- Correct outcome within policy — not maximum talk time.
- Evidence-rich records that a human can trust.
- Avoiding the two worst failures: an invented claim and a policy violation.

**Typical activities.**
- Answer inbound calls and place outbound calls inside permitted windows.
- Greet, disclose, confirm consent and timing.
- Qualify, answer questions, handle objections, capture evidence.
- Offer slots, confirm timezone, book exactly once, confirm.
- Escalate, summarize, and close.

**Expected platform interactions.**
- Receives: tenant configuration, approved knowledge, qualification criteria, lead context, booking rules, policy.
- Produces: transcript, structured qualification record, score with evidence, objections, sentiment, outcome, cost, knowledge-gap flags.

**Important decisions.**

| Decision | Why it matters | What it must weigh |
| --- | --- | --- |
| Answer or admit a knowledge gap? | Accuracy and brand trust | Whether approved knowledge covers the question |
| Continue or escalate? | Prospect experience and outcome | Confidence, authority, policy, prospect request |
| Offer a slot or a callback? | Conversion vs. fabrication | Real availability in the prospect's timezone |
| Follow a language switch? | Comprehension and engagement | Whether the target language is enabled |
| Close or keep going? | Prospect's time | Objective met, or explicit closure signal |

**Success indicators.**
- Qualification accuracy ≥ 85% (metric 1); booking success ≥ 60% (metric 2).
- Conversation completion ≥ 90% (metric 3).
- Zero invented claims in sampled audit; zero calls outside permitted hours.
- Escalations appropriate and timely, not avoided.
- Knowledge-gap rate falling as the knowledge base improves.

**Out of role.** No pricing authority, no contract terms, no legal or regulated advice, no human impersonation, no contact outside policy.

---

### 2.5 Platform Administrator (two responsibilities)

**Role description.** One persona with two separable responsibilities that must never be merged in permissions or in audit. **(a) Tenant Administrator** is a customer employee who configures their own organization's workspace. **(b) SalesPilot Platform Operator** is internal SalesPilot staff who provision and operate the service across all tenants. Module 1.1 §4.5 and §4.6 defined them separately; this document keeps them separate while treating them as one persona for journey purposes.

#### 2.5.1 Tenant Administrator (customer organization)

**Primary goals.** A correctly configured, policy-compliant workspace; accurate and fresh knowledge; clean audit trails; safe access for the right people.

**Responsibilities.**
- Invites users and assigns roles.
- Approves knowledge sources and retires stale content.
- Configures business hours, permitted calling windows, and do-not-contact rules for the tenant.
- Connects Google Calendar and HubSpot credentials.
- Handles the tenant's data export and deletion requests.
- Reviews the configuration audit log.

**Pain points.** Silent misconfiguration degrades every call; stale knowledge produces confident wrong answers at scale; no preview of a change's effect; unclear ownership of knowledge freshness; fear of breaking a working setup.

**Motivations.** Control with guardrails; a workspace that passes review; no incidents attributable to configuration.

**Typical activities.** Initial setup checklist; weekly knowledge freshness review; monthly access review; ad hoc export or deletion requests.

**Expected interactions.** Configuration console with validation, change preview, version history, and audit log; knowledge-freshness indicators; warnings when a change would breach policy; tenant-scoped visibility only.

**Important decisions.** Approve this knowledge source? Retire this document? Change calling hours? Grant or revoke a role? Approve a deletion request?

**Success indicators.** Zero policy-violating configurations reaching live calls; knowledge freshness above target; 100% of configuration changes attributable to an actor; no cross-tenant exposure.

**Out of role.** Cannot see another tenant; cannot change platform limits; cannot silently edit a manager's qualification weights without audit.

#### 2.5.2 SalesPilot Platform Operator (platform-wide)

**Primary goals.** Stable service, strict tenant isolation, controlled usage and cost, fast incident response — without reading customers' conversations.

**Responsibilities.**
- Provisions, suspends, and configures tenants; sets plan limits and concurrency ceilings.
- Monitors aggregate platform health, latency, quality, and cost.
- Enables languages and regions at platform level only after the per-language quality bar passes.
- Handles incidents and cross-tenant escalations.
- Grants audited, time-bound, consented access for support cases.

**Pain points.** Tenant health is invisible without entering tenant data; one tenant's traffic spike degrades others; the boundary between "supporting a customer" and "reading their calls" is easy to blur.

**Motivations.** Reliability, least privilege, clean audits, no surprises at scale.

**Typical activities.** Tenant lifecycle changes; daily health review; capacity and cost monitoring; incident response; access reviews.

**Expected interactions.** Platform console with aggregate metrics, tenant lifecycle controls, and an audited access workflow. No standing access to conversation content.

**Important decisions.** Suspend a tenant? Raise concurrency? Enable a language for the platform? Grant support access, and for how long? Declare an incident?

**Success indicators.** Call-handling availability ≥ 99.9% during permitted windows (Module 1.1 §9.2); zero cross-tenant incidents; every support access audited and expiring; utilization within plan.

**Out of role.** Does not configure a tenant's qualification questions or knowledge, and does not browse tenant conversations.

---

## 3. Decision Rights and Interaction Map

**Legend:** ● decides · ◐ executes or recommends · ○ informed.

| Activity | Owner | Sales Manager | Representative | Tenant Admin | Platform Operator |
| --- | --- | --- | --- | --- | --- |
| Plan, budget, expansion | ● | ○ | ○ | ○ | ◐ |
| Calling hours and permitted segments | ● | ◐ | ○ | ◐ | ○ |
| Calling-hour enforcement | ○ | ○ | ○ | ◐ | ● |
| Qualification questions and weights | ○ | ● | ◐ | ○ | ○ |
| Representative assignment rules | ○ | ● | ○ | ○ | ○ |
| Knowledge approval | ○ | ◐ | ○ | ● | ○ |
| AI quality review and override | ○ | ● | ◐ | ○ | ○ |
| Live takeover | ○ | ◐ | ● | ○ | ○ |
| Score override | ○ | ● | ◐ | ○ | ○ |
| Booking, reschedule, cancel | ○ | ◐ | ● | ○ | ○ |
| Language enablement | ● | ◐ | ○ | ◐ | ● (platform availability) |
| Tenant provisioning and limits | ○ | ○ | ○ | ○ | ● |
| Data export and deletion (tenant) | ○ | ○ | ○ | ● | ◐ |
| Platform health and incidents | ○ | ○ | ○ | ◐ | ● |

**Reading the matrix:** no row has two ● except language enablement, which requires both a commercial decision (Owner) and a platform availability decision (Operator). That duplication is deliberate: a language is only offered when quality passes at platform level *and* the customer chooses to enable it.

---

## 4. Jobs to Be Done

Job statements use the form *When [situation], I want to [motivation], so I can [outcome]*. Examples are specific to B2B SaaS demonstration booking.

### 4.1 Organization Owner

| ID | Type | Job statement | Realistic example |
| --- | --- | --- | --- |
| JTBD-OWN-01 | Functional | When demo requests arrive faster than my team can call, I want every eligible lead contacted at the earliest permitted moment, so I can convert demand I already paid for. | A campaign generates 120 demo requests in a week; six reps can call 60. |
| JTBD-OWN-02 | Operational | When I approve AI-led calling, I want policy to be enforced by the system rather than trusted to judgement, so I can carry the compliance risk. | A lead arrives at 21:40; no call is attempted until 08:00 the next day. |
| JTBD-OWN-03 | Decision | When I review the quarter, I want cost per booked meeting by segment and language, so I can decide whether to expand or reprice. | Mid-market English costs less per booking than enterprise Hindi; decide where to invest. |
| JTBD-OWN-04 | Decision | When a language expansion is proposed, I want measured quality, not a vendor promise, so I can protect the brand. | Hindi quality sits at the bar while a third language does not. |

**Problems they want to eliminate.** Silent lead loss; unforecastable AI spend; unverifiable AI claims; compliance exposure from out-of-hours contact; dependence on anecdotes for board reporting.

**Outcomes they expect.** Same headcount producing more booked demos; a cost-per-meeting number they can defend; zero policy incidents; the ability to explain any conversion change without asking an analyst.

### 4.2 Sales Manager

| ID | Type | Job statement | Realistic example |
| --- | --- | --- | --- |
| JTBD-MGR-01 | Functional | When I define qualification, I want one configuration applied identically to every call, so I can trust pipeline comparability. | Two leads with identical answers must not receive different scores. |
| JTBD-MGR-02 | Operational | When a call is flagged, I want the scorecard, evidence, and transcript in one view, so I can judge it in minutes. | A lead scored 62; the manager sees "budget unknown" drove the deduction. |
| JTBD-MGR-03 | Operational | When a rep disputes a summary, I want a traceable correction path, so I can keep trust without re-listening to every call. | Rep says the prospect named a competitor; transcript confirms and the summary is corrected. |
| JTBD-MGR-04 | Decision | When conversion drops, I want the cause split by capacity delay, policy delay, knowledge gap, and objection type, so I can fix the right thing. | Booking rate falls because SAP questions go unanswered, not because of call volume. |
| JTBD-MGR-05 | Decision | When I change a weight, I want to see the effect on recent calls, so I do not degrade scoring blindly. | Raising "timeline" weight would have reclassified 9 of 40 recent leads. |

**Problems they want to eliminate.** Inconsistent qualification; unreviewable AI judgment; coaching based on memory; configuration changes that are invisible until something breaks; language quality blind spots.

**Outcomes they expect.** ≥85% agreement with human judgment on sampled calls; a review queue they can clear; evidence for every coaching point; confidence that Hindi calls meet the same bar as English.

### 4.3 Sales Representative

| ID | Type | Job statement | Realistic example |
| --- | --- | --- | --- |
| JTBD-REP-01 | Functional | When a demo is booked, I want a short brief with the facts that change how I run it, so I can prepare in minutes. | Brief says: 30 users, SAP integration question open, competitor on price, prefers Hindi. |
| JTBD-REP-02 | Operational | When I take over a live call, I want the conversation state already loaded, so I can speak as if I had been there. | Rep joins and says "I understand you're comparing us on price and need SAP" — no repetition. |
| JTBD-REP-03 | Operational | When the AI summary contains an error, I want to correct it in one action, so future briefs stay trustworthy. | Prospect said "next quarter", summary said "next month". |
| JTBD-REP-04 | Decision | When I receive a qualified lead, I want evidence behind the score, so I can accept or push back with reason. | Score 78 supported by three quoted answers; rep accepts. |
| JTBD-REP-05 | Decision | When a slot is offered, I want my real availability and timezone respected, so I never double-book. | A prospect in Pune books 10:00 IST; the rep's 16:30 IST slot is already taken. |

**Problems they want to eliminate.** Cold joins; thin notes; double bookings; wrong-language assignments; post-call admin.

**Outcomes they expect.** Every demo preceded by a usable brief; zero repeated questions after takeover; no scheduling conflicts; disputes resolved in one action.

### 4.4 AI Voice Agent (non-human actor)

| ID | Type | Job statement | Realistic example |
| --- | --- | --- | --- |
| JTBD-AI-01 | Functional | When a lead becomes eligible, I want to contact it at the earliest permitted moment, so the prospect is reached while intent is high. | Lead arrives 14:10 inside the window; call at 14:12. |
| JTBD-AI-02 | Functional | When a prospect asks about the product, I want to answer only from approved knowledge, so the company is never misrepresented. | "Do you support Hindi dashboards?" is not in the knowledge base; admit and capture. |
| JTBD-AI-03 | Operational | When a prospect switches language mid-call, I want to continue without restarting, so they are not asked anything twice. | Prospect begins in English and switches to Hindi at turn 4. |
| JTBD-AI-04 | Operational | When a prospect asks for a human or I lack authority, I want to hand off with full context, so the human succeeds immediately. | Pricing negotiation request → transfer with objection and qualification state. |
| JTBD-AI-05 | Decision | When I am uncertain below threshold, I want to record uncertainty rather than guess, so scores stay honest. | Budget not discussed → "unknown", not inferred from company size. |
| JTBD-AI-06 | Decision | When I book, I want to confirm timezone and re-check availability, so the booking is real and unique. | Prospect in Pune; timezone stated back; slot re-checked before write. |

**Problems it must eliminate (design goals).** Invented claims; policy violations; duplicate bookings; repeated questions; silent failure when it cannot answer.

**Outcomes it must produce.** Complete, interpretable conversations; evidence-backed qualification; exactly one correct booking; clean escalations; a record a human can trust.

### 4.5 Platform Administrator

| ID | Type | Job statement | Realistic example |
| --- | --- | --- | --- |
| JTBD-ADM-01 | Functional | When I set up a tenant, I want a validated checklist, so a live call cannot start on a half-configured workspace. | Go-live is blocked until calendar, CRM, knowledge, policy, and language are ready. |
| JTBD-ADM-02 | Operational | When knowledge ages, I want to see what is stale and who owns it, so wrong answers do not scale. | A pricing page changed 40 days ago; the source is flagged for re-approval. |
| JTBD-ADM-03 | Operational | When I change configuration, I want a preview and an audit entry, so I know exactly what changed and when. | Calling window moved 20:00 → 19:00; preview shows affected queued leads. |
| JTBD-ADM-04 | Decision | When a support case requires tenant data, I want time-bound, consented, audited access, so isolation is preserved. | Operator requests 30-minute read access for one conversation; owner approves. |
| JTBD-ADM-05 | Decision | When usage approaches plan limits, I want early warning, so service does not degrade silently. | Concurrency at 80% at mid-month triggers a capacity conversation. |

**Problems they want to eliminate.** Silent misconfiguration; stale knowledge; unaudited changes; ambiguous ownership between customer admin and platform operator; support access that becomes standing access.

**Outcomes they expect.** No policy-violating configuration reaching a live prospect; knowledge freshness visible; every change attributable; platform availability maintained without reading tenant calls.

---

## 5. User Stories with Acceptance Criteria

Stories are grouped by the eleven areas specified for this module. Each story names its primary persona. Acceptance criteria are written as Given/When/Then and are testable without prescribing implementation.

### 5.1 Organization management

**US-OM-01 — Guided workspace setup** *(Organization Owner)*
As an organization owner, I want a guided setup checklist, so that my workspace is complete and policy-compliant before any live call.

- Given a new workspace, when I open it, then I see every required setup step with a status and an owner.
- Given an incomplete required step, when anyone attempts to go live, then live calling is blocked and the missing step is named.
- Given all steps complete, when go-live is approved, then the approval is recorded with actor and time.

**US-OM-02 — Role-based access** *(Tenant Administrator)*
As a tenant administrator, I want to assign roles with least privilege, so that each person sees only what their role requires.

- Given I invite a user, when I assign a role, then the role's permissions are shown before I confirm.
- Given a representative is signed in, when they open configuration, then they cannot view or change qualification weights.
- Given a role changes, when it takes effect, then the change appears in the audit log with the actor.

**US-OM-03 — Policy envelope** *(Organization Owner)*
As an organization owner, I want to set calling hours and permitted segments, so that the agent cannot contact anyone outside the policy I approved.

- Given I set a calling window, when a lead arrives outside it, then no call is attempted and the lead is queued with a recorded reason.
- Given I exclude a segment or region, when a lead matches it, then the lead is suppressed and the reason is visible.
- Given a policy change, when it is saved, then queued leads are re-evaluated before the next attempt.

### 5.2 Sales lead management

**US-LM-01 — Lead status at a glance** *(Sales Manager)*
As a sales manager, I want to see every lead with its current status and next action, so that nothing sits in an unexplained state.

- Given a lead exists, when I open the list, then I see status, reason for any delay, owner, and next scheduled action.
- Given a lead is policy-delayed, when I view it, then the delay is labelled as policy, not capacity.
- Given a lead has no next action, when I view it, then it is flagged as needing attention.

**US-LM-02 — Reassignment** *(Sales Manager)*
As a sales manager, I want to reassign a lead, so that language, segment, or capacity mismatches are corrected quickly.

- Given a lead is assigned to a representative, when I reassign it, then the previous owner and new owner are recorded.
- Given the lead has an upcoming demonstration, when I reassign, then the calendar event and the brief move to the new representative.
- Given I reassign, when the change is saved, then the new owner is notified with the brief.

**US-LM-03 — Duplicate suppression** *(Sales Manager)*
As a sales manager, I want duplicate leads routed to their existing owner instead of being called again, so prospects are not contacted twice.

- Given a lead matches an existing contact with an open opportunity, when it arrives, then no automated call is placed.
- Given a duplicate is detected, when it is routed, then the owning representative is notified within the target window.
- Given a duplicate was suppressed, when I audit it, then the matching record is shown as evidence.

**US-LM-04 — Qualified lead delivery** *(Sales Representative)*
As a sales representative, I want qualified leads delivered with their evidence, so that I know why they deserve my time.

- Given a lead is qualified, when it reaches me, then I see the score, the criteria met, and the exact quotes supporting them.
- Given a criterion is unknown, when I view the lead, then it is shown as unknown rather than inferred.
- Given I disagree, when I dispute, then I can state a reason and the dispute is recorded.

### 5.3 AI agent configuration

**US-AC-01 — Qualification criteria** *(Sales Manager)*
As a sales manager, I want to define qualification questions and weights, so that every conversation is scored the same way.

- Given I add a question, when I save it, then I can mark whether it is required or optional.
- Given I set a weight, when I save, then the total is validated and an unbalanced configuration is flagged.
- Given criteria change, when a new call occurs, then the new version applies and the version used is stored with the score.

**US-AC-02 — Booking and assignment rules** *(Sales Manager)*
As a sales manager, I want to define booking rules and representative assignment, so that demonstrations land with the right person.

- Given I set buffers, notice, and daily caps, when slots are offered, then no slot violates them.
- Given I require language capability, when a lead needs Hindi, then only Hindi-capable representatives are offered.
- Given no representative satisfies the rules, when booking is attempted, then the agent offers a callback rather than an invalid slot.

**US-AC-03 — Preview and publish** *(Sales Manager)*
As a sales manager, I want to preview the agent's behaviour before publishing, so that a configuration mistake does not reach a prospect.

- Given I am editing configuration, when I open preview, then I can ask a sample question and see how the agent would answer from current knowledge.
- Given a preview answer is wrong, when I change the knowledge or criteria, then the preview reflects the change before publishing.
- Given I publish, when the new version goes live, then the previous version remains restorable with one action.

### 5.4 Live call monitoring

**US-LCM-01 — Live call visibility** *(Sales Manager)*
As a sales manager, I want to see which calls are live and which need attention, so that I can intervene where it matters.

- Given calls are in progress, when I open the live view, then I see status, duration, language, and an attention indicator.
- Given a call is flagged for low confidence or an escalation request, when I view it, then it is ranked above unflagged calls.
- Given a call ends, when I refresh, then it moves to history with its outcome.

**US-LCM-02 — Live context** *(Sales Manager)*
As a sales manager, I want to see the conversation so far when I open a live call, so that any intervention is informed.

- Given a live call, when I open it, then I see the transcript to date, qualification state, and objections.
- Given the prospect has not consented to live listening, when I open the call, then I see status and structured state but not audio (see DEC-03).
- Given I access a live call, when I do so, then the access is recorded in the audit log.

**US-LCM-03 — Attention alerts** *(Sales Representative)*
As a sales representative, I want to be alerted when a call needs me, so that I can take over while the prospect is still engaged.

- Given a prospect requests a human, when the request is detected, then I receive an alert with the reason and language.
- Given I accept, when I join, then the conversation context is already loaded.
- Given I do not respond within the configured window, when it expires, then the agent falls back to a callback commitment.

### 5.5 Lead qualification review

**US-LQR-01 — Explainable score** *(Sales Manager)*
As a sales manager, I want to see why a lead received its score, so that I can trust or correct the judgment.

- Given a scored lead, when I open it, then each criterion shows met/partially met/unknown with the supporting quote.
- Given a deduction, when I view it, then I can see which answer or absence caused it.
- Given I need more detail, when I follow an evidence link, then it opens the relevant transcript moment.

**US-LQR-02 — Override with reason** *(Sales Manager)*
As a sales manager, I want to override a score and record why, so that human judgment corrects the system rather than working around it.

- Given a lead, when I override the score, then a reason is required before saving.
- Given I override, when it is saved, then the original score, new score, actor, and reason are all retained.
- Given overrides accumulate on one criterion, when I view trends, then that criterion is flagged for review.

**US-LQR-03 — Dispute a summary** *(Sales Representative)*
As a sales representative, I want to dispute an inaccurate summary, so that the record I rely on stays trustworthy.

- Given a summary, when I select a statement and dispute it, then I can add a correction and point to the transcript.
- Given a dispute is filed, when it is reviewed, then the summary is corrected and the original is preserved in history.
- Given disputes recur on the same pattern, when I view them, then they are grouped for the manager.

### 5.6 Appointment management

**US-AM-01 — Reschedule and cancel** *(Sales Representative)*
As a sales representative, I want to reschedule or cancel a demonstration, so that my calendar stays accurate and the prospect is informed.

- Given a booked demonstration, when I reschedule it, then the old slot is released and the new slot is confirmed to the prospect.
- Given I cancel, when I confirm, then the slot is released and the configured follow-up path begins.
- Given a change is made, when it completes, then the CRM record and the calendar event agree.

**US-AM-02 — Double-booking prevention** *(Sales Manager)*
As a sales manager, I want duplicate bookings blocked, so that two prospects never hold the same slot.

- Given a slot is taken, when another booking is attempted for it, then the booking is rejected and an alternative is offered.
- Given a booking retry occurs after a partial failure, when it repeats, then no second event is created.
- Given a lead already has an active demonstration, when a new one is attempted, then it is suppressed by default.

**US-AM-03 — Upcoming demo readiness** *(Sales Representative)*
As a sales representative, I want to see upcoming demos with their readiness, so that I am never surprised by an unprepared meeting.

- Given a demo is scheduled, when I open my day, then I see time in my timezone, prospect, score, and brief status.
- Given a brief is incomplete, when the demo is within the notice window, then it is flagged as at risk.
- Given a demo was rescheduled by the prospect, when I open my day, then the change is reflected with its source.

### 5.7 Human takeover

**US-HT-01 — Takeover with context** *(Sales Representative)*
As a sales representative, I want to take over a live call with full context, so that the prospect does not repeat themselves.

- Given a takeover is requested, when I accept, then I see the transcript, qualification state, objections, and sentiment before speaking.
- Given I join, when I greet the prospect, then no qualification question is asked again by either party.
- Given the call ends, when it is recorded, then the takeover point and the human segment are marked in the transcript.

**US-HT-02 — No-representative fallback** *(Sales Manager)*
As a sales manager, I want a defined fallback when nobody can take a call, so that the prospect is never left in silence.

- Given no representative is available, when escalation is requested, then the agent offers at least two specific callback windows inside permitted hours.
- Given the prospect accepts a window, when it is saved, then an owner is assigned and the context is attached.
- Given no window is acceptable, when the call closes, then the escalation reason is recorded for follow-up.

**US-HT-03 — Proactive takeover** *(Sales Manager)*
As a sales manager, I want to initiate a takeover on a call at risk, so that a likely lost opportunity is rescued.

- Given a live call is flagged at risk, when I initiate takeover, then the representative or I can join using the same context handoff.
- Given the prospect is told a human is joining, when the join fails, then the agent continues the call and commits to a callback.
- Given a takeover is initiated, when it is logged, then the initiating actor and reason are recorded.

### 5.8 Call history

**US-CH-01 — Searchable history** *(Sales Manager)*
As a sales manager, I want to search past calls by prospect, language, outcome, and objection, so that I can investigate without guessing.

- Given calls exist, when I search by prospect, then I see all related calls with outcomes.
- Given I filter by outcome, when I apply it, then results update and the count is shown.
- Given I select a call, when I open it, then I get transcript, summary, score, and cost together.

**US-CH-02 — Delay-cause filtering** *(Sales Manager)*
As a sales manager, I want to filter by the reason a lead was delayed, so that I can separate policy delay from capacity delay.

- Given leads were delayed, when I filter by reason, then policy and capacity delays are distinguishable.
- Given I select policy delay, when I open a lead, then the specific policy that applied is named.
- Given I export the filtered view, when it completes, then it contains the same rows and reasons.

**US-CH-03 — Recording access control** *(Sales Representative)*
As a sales representative, I want access to recordings for my own leads only, so that prospect privacy is respected.

- Given a call belongs to my lead, when I open it, then I can play the recording.
- Given a call belongs to another representative, when I attempt access, then access is denied and the attempt is logged.
- Given I access a recording, when playback starts, then the access is recorded.

### 5.9 Conversation summaries

**US-CS-01 — Pre-demo brief** *(Sales Representative)*
As a sales representative, I want a structured brief before each demonstration, so that I can prepare quickly and accurately.

- Given a booked demo, when I open the brief, then it contains who the prospect is, what they want, agreed points, and open questions.
- Given a claim in the brief, when I select it, then I can see the transcript evidence behind it.
- Given the brief exceeds the target length, when it is generated, then the excess detail is available on demand rather than in the brief.

**US-CS-02 — Summary correction** *(Sales Representative)*
As a sales representative, I want to correct a summary detail, so that downstream readers are not misled.

- Given a summary, when I edit a detail, then the edit is attributed to me and the original is retained.
- Given a correction conflicts with the transcript, when I save it, then I must give a reason.
- Given a correction is saved, when the CRM record updates, then the corrected version is what downstream systems show.

**US-CS-03 — Executive summary** *(Organization Owner)*
As an organization owner, I want a concise summary of the period's pipeline, so that I can review performance without reading calls.

- Given a reporting period, when I open the summary, then I see bookings, cost per meeting, escalation rate, and policy adherence.
- Given an aggregate changes materially, when I drill down, then I can reach the contributing conversations.
- Given I need to share it, when I export, then the export matches the on-screen figures.

### 5.10 Knowledge-base management

**US-KB-01 — Approve knowledge** *(Tenant Administrator)*
As a tenant administrator, I want to approve knowledge sources, so that the agent only speaks from content the company stands behind.

- Given a source is submitted, when I review it, then I see what it covers and when it was last updated.
- Given I approve it, when it is published, then the agent can use it and the approval is logged.
- Given I reject it, when I record a reason, then the submitter is notified.

**US-KB-02 — Freshness visibility** *(Tenant Administrator)*
As a tenant administrator, I want to see stale knowledge, so that wrong answers do not accumulate silently.

- Given a source passes its review interval, when I open knowledge management, then it is flagged as stale.
- Given a source is stale, when the agent would use it, then the answer is marked lower-confidence or the gap is captured instead of asserted.
- Given I re-approve a source, when it is saved, then its freshness resets and the change is logged.

**US-KB-03 — Knowledge gaps from calls** *(Sales Manager)*
As a sales manager, I want unanswered questions collected from real calls, so that the knowledge base improves where it matters.

- Given the agent cannot answer, when the call ends, then the question and phrasing are captured as a gap.
- Given gaps accumulate, when I open the list, then they are ranked by frequency and segment.
- Given a gap is resolved by new knowledge, when I mark it resolved, then it stops appearing and the resolution is traceable.

### 5.11 Cost and performance reporting

**US-CPR-01 — Cost per booked meeting** *(Organization Owner)*
As an organization owner, I want cost per call and cost per booked meeting, so that I can evaluate AI selling on outcomes rather than minutes.

- Given calls occurred, when I open reporting, then every completed call has an attributed cost.
- Given bookings occurred, when I view cost per booking, then it is calculated by segment and language.
- Given a booking is cancelled, when reporting refreshes, then cost per *held* meeting is shown alongside cost per booked meeting (see DEC-09).

**US-CPR-02 — Language and segment performance** *(Sales Manager)*
As a sales manager, I want performance split by language and segment, so that I can see whether Hindi conversations meet the bar.

- Given calls occurred in both languages, when I view quality, then scores are shown per language separately.
- Given a language falls below the bar, when I open it, then the failing criteria and example calls are listed.
- Given booking rate differs by segment, when I compare, then the difference is shown with sample sizes.

**US-CPR-03 — Platform usage control** *(Platform Operator)*
As a platform operator, I want aggregate usage and cost visibility, so that I can act before a tenant degrades or overspends.

- Given tenants are active, when I open the platform console, then I see aggregate concurrency, latency, quality, and cost without tenant conversation content.
- Given a tenant approaches its plan limit, when I view it, then the threshold and trend are visible.
- Given I change a limit, when I save it, then the change is audited and the tenant admin is informed.

---

## 6. User-Specific Success Criteria

These are persona-level indicators. Journey-level, end-to-end criteria are in `user-journeys.md` §7. **Targets are hypotheses; assumptions are unverified beliefs that must be measured.**

### 6.1 Measurable product targets

| ID | Persona | Criterion | Measure | Source |
| --- | --- | --- | --- | --- |
| PS-01 | Owner | Cost per booked meeting is visible and declining at stable quality | Quarter-over-quarter change, quality held | 1.1 §10.2 (6) |
| PS-02 | Owner | Policy adherence | 100% of sampled and system-verified calls | 1.1 §10.2 (11) |
| PS-03 | Manager | Qualification agreement with human judgment | ≥ 85% on sampled calls | 1.1 §10.2 (1) |
| PS-04 | Manager | Each language independently meets the quality bar | ≥ 85% of conversations above bar per language | 1.1 §10.2 (8) |
| PS-05 | Manager | Escalation rate with meaningful reasons | ≤ 20% overall | 1.1 §10.2 (5) |
| PS-06 | Manager | Explainability auditability | ≥ 95% of sampled decisions auditable without audio | 1.1 §10.2 (10) |
| PS-07 | Representative | Brief reviewed before demo | ≥ 90% of demos | New target in this module |
| PS-08 | Representative | Repeated qualification questions after takeover or language switch | 0 | This module, XA-03/XA-06 |
| PS-09 | Representative | Double bookings | 0 | This module, AM-02 |
| PS-10 | AI agent | Booking success where a demo is the correct next step | ≥ 60% | 1.1 §10.2 (2) |
| PS-11 | AI agent | Conversation completion | ≥ 90% | 1.1 §10.2 (3) |
| PS-12 | Tenant Admin | Configuration changes attributable to an actor | 100% | 1.1 §9.6 |
| PS-13 | Tenant Admin | Policy-violating configurations reaching live calls | 0 | This module |
| PS-14 | Platform Operator | Call-handling availability during permitted windows | ≥ 99.9% monthly | 1.1 §9.2 |
| PS-15 | Platform Operator | Support access to tenant data that is time-bound, consented, and audited | 100% | 1.1 §4.6, §9.6 |

### 6.2 Unverified assumptions

| ID | Assumption | Why it is unverified | How it will be validated |
| --- | --- | --- | --- |
| PA-01 | Owners will review the business summary at least monthly | No usage data exists | First-quarter usage telemetry; owner interviews after two reporting cycles |
| PA-02 | Managers can judge a call accurately in under three minutes from the scorecard | Untested workflow | Time-on-review measurement during pilot |
| PA-03 | Representatives read briefs before demos when delivered on their existing calendar | Behavioural assumption | Brief-open telemetry vs. demo start time |
| PA-04 | Hindi quality can reach parity with English on the same knowledge base | Technical/product assumption | Per-language quality measurement before enablement |
| PA-05 | Prospects accept an AI disclosure at the start of the call without materially reducing booking rate | Unknown | A/B comparison during pilot; booking rate by disclosure variant |
| PA-06 | English–Hindi code-switching is handled well enough that prospects do not repeat themselves | Unknown | Language-switch call sampling and repeat-question rate |
| PA-07 | Managers will act on the quality queue weekly rather than only after complaints | Behavioural assumption | Queue age and clearance telemetry |
| PA-08 | Owners can identify call-related expenses from the cost view without finance assistance | Comprehension assumption | Task-based comprehension test with pilot owners |

---

## 7. Inconsistencies and Missing Product Decisions

These are recorded, not silently resolved. Items marked **applied** were resolved inside this module's documents under an explicit assumption; Module 1.1 remains unchanged.

### 7.1 Inconsistencies

| ID | Inconsistency | Where | Treatment |
| --- | --- | --- | --- |
| INC-01 | Launch language pair conflicts: Module 1.1 says English + Spanish; Module 1.2 instruction says English + Hindi and excludes Spanish/Punjabi. | 1.1 §1.4, §3.1, §5.2, §6.1, §7.2, §8.1–8.2, §10.2 (8), §11 decision #6, §11.1 assumption 2 | **Applied with flag:** this module uses English + Hindi. 1.1 not modified. Requires approval and a 1.1 revision to v0.3 before Module 1.3. |
| INC-02 | Persona count: 1.1 lists six persona sections; this module is instructed to define five personas with the administrator split. | 1.1 §4.5, §4.6 | **Resolved by presentation:** five personas; Persona 5 carries two named responsibilities. No content lost. |
| INC-03 | Module 1.1 does not define whether managers may listen to live calls silently, only that takeover and evaluation exist. | 1.1 §5.12, §5.14 | **Open (DEC-03).** This module defines live *state* visibility as included and treats live audio monitoring as conditional on consent and policy. |
| INC-04 | Module 1.1 describes assignment by language and segment but defines no assignment model (territory, round-robin, capacity, skills). | 1.1 §5.8, §5.8.1 | **Open (DEC-04).** Journeys state the minimum rules required; the model itself is undecided. |
| INC-05 | No-show and reminder handling is absent from Module 1.1, though booking is in scope. | 1.1 §5.8, §8.1 | **Open (DEC-05).** No reminder cadence is assumed in this module. |
| INC-06 | Recording notice and verbal consent at call start are not specified; only pre-dial consent checking is. | 1.1 §5.1.1, §9.6 | **Open (DEC-06).** Sample dialogues include a tenant-configurable notice, flagged as subject to legal review. |

### 7.2 Missing decisions

| ID | Missing decision | Why it blocks | Recommended default (for discussion only) |
| --- | --- | --- | --- |
| DEC-01 | Which language pair is approved | Blocks all language-dependent UX, QA, and metrics | Resolve INC-01 before Module 1.3 |
| DEC-02 | Numeric per-language quality bar | 1.1 metric 8 requires a bar but sets no number | Define after pilot baseline; do not invent now |
| DEC-03 | Permitted scope of live audio monitoring | Consent, legal, and trust implications | Default: structured live state allowed; live audio only with explicit prospect consent |
| DEC-04 | Representative assignment model | Determines availability, fairness, and booking success | Start with language + segment + capacity; add territory later |
| DEC-05 | Reminder cadence and no-show policy | Affects booking integrity and follow-up | Reminder at T-24h and T-2h; no-show enters follow-up, not auto-rebook |
| DEC-06 | Recording notice and consent wording | Legal exposure per jurisdiction | Always-on configurable notice, tenant-owned wording |
| DEC-07 | Prospect-initiated deletion channel | 1.1 covers tenant-initiated deletion only | Provide a tenant-operated route; no direct prospect self-service in v1 |
| DEC-08 | Cost attribution for cancelled or no-show demos | "Cost per booked meeting" can be gamed by cancellations | Report booked and held separately |
| DEC-09 | Escalation callback SLA when no representative is available | "Commit to a callback window" has no bound | Define a maximum first-callback delay inside permitted hours |
| DEC-10 | AI disclosure default | 1.1 says "when required by law or asked" | Default to always disclose; legal may narrow by region |

### 7.3 Recommendations for Module 1.3

1. Resolve INC-01 first — it is a one-line decision with four downstream documents attached.
2. Decide DEC-03 before any live monitoring UX is designed.
3. Decide DEC-04 before booking availability is specified.
4. Do not start language QA until DEC-02 sets a bar.

---

## 8. Handoff

This document defines who the users are, what they are trying to do, what they expect, and how success is measured per persona. `user-journeys.md` defines how those personas move through the product end to end, including the customer-side conversation experience and the Mermaid journey diagrams.

**Module 1.2, Part 1 complete. Module 1.3 not started.**
