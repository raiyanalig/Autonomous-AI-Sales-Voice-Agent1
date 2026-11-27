# SalesPilot AI — User Journeys
## Module 1.2 · Part 2 of 2: Journeys, Customer Experience, Diagrams, Acceptance Criteria

| Field | Value |
| --- | --- |
| Document | User Journeys and Customer Experience Specification |
| Module | 1.2 (Part 2) |
| Version | 0.1 (Draft) |
| Status | Awaiting review — Module 1.3 not started |
| Depends on | `docs/product/product-vision.md` v0.2 (Module 1.1) |
| Companion | `docs/product/user-personas.md` (Module 1.2, Part 1) |
| Scope | Product and UX design. No architecture, schemas, APIs, or code. |

---

## 0. Reading Guide

### 0.1 Language decision (INC-01)

Module 1.1 v0.2 records **English + Spanish**. This module's instruction specifies **English + Hindi** and excludes Spanish and Punjabi. This document therefore uses **English and Hindi only**, and Module 1.1 has **not** been edited. The conflict is registered as **INC-01** in `user-personas.md` §7 and must be resolved before Module 1.3. If English + Spanish is reaffirmed, substitute the language pair throughout; nothing else changes.

### 0.2 Journey template

Every journey below uses the same ten fields so that they can be compared and tested:

| Field | What it answers |
| --- | --- |
| Starting point | Where the user is when the journey begins |
| Trigger | What causes it to begin |
| Actor | Who drives it |
| User goal | What that actor is trying to achieve |
| Preconditions | What must already be true |
| Main interaction steps | What happens, in order, and what the user experiences |
| Expected outcome | What success looks like at the end |
| Alternate paths | Legitimate variations |
| Failure scenarios | What can go wrong |
| Recovery experience | What the user sees and can do afterwards |

### 0.3 Rules carried forward from Module 1.1

These are not re-decided here; they constrain every journey:

- **Contact timing is policy-first** (§5.1.1): contact immediately when permitted; otherwise queue to the next permitted window and record the reason.
- **The agent discloses it is an AI** and has **no commercial authority** — no pricing, discounts, terms, or commitments (§8.3).
- **Explainability is mandatory**: every score carries evidence (§5.6).
- **Language follows the prospect**, including mid-call switching, without losing qualification state (§5.2).
- **Booking is exactly once**, in the confirmed timezone, with the right representative (§5.8.1).
- **Opt-outs stop all outreach** (§5.11).
- **CRM outcome writes are complete or surfaced** — never silently dropped (§6.4).

### 0.4 Cast

Northwind Analytics (customer), Karan Malhotra (Owner), Sneha Iyer (Sales Manager), Daniel Fernandes (Representative), Rhea Kapoor (Tenant Administrator), Aria (AI Voice Agent), Ananya Rao (Prospect, Pune, English + Hindi).

---

# Part 1 — Core Product Journeys

## Journey A — Organization Onboarding

| Field | Detail |
| --- | --- |
| **Starting point** | The contract is signed. Karan (Owner) has received workspace access but no configuration exists. |
| **Trigger** | The organization decides to go live with SalesPilot AI. |
| **Actor** | Rhea (Tenant Administrator) executes; Karan approves; Sneha contributes qualification criteria. |
| **User goal** | Reach a working, policy-compliant workspace that can place its first live call without violating policy or misrepresenting the product. |
| **Preconditions** | Owner has approved spend and calling policy; at least one representative exists; Google Calendar and HubSpot accounts are available to connect; product knowledge documents exist. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Karan | Accepts workspace and confirms company profile | A setup checklist appears with every required step, status, and owner | 1.1 §4.5 |
| 2 | Rhea | Connects Google Calendar | A consent screen; on return, connected calendars and free/busy scopes are shown | 1.1 §5.8.1 |
| 3 | Rhea | Connects HubSpot | Field mapping preview; unmatched required fields are listed | 1.1 §5.9 |
| 4 | Rhea | Submits and approves knowledge sources | Each source shows coverage and last-updated date before approval | 1.1 §5.4 |
| 5 | Karan | Sets calling hours, permitted regions, and excluded segments | The window is shown in each operating timezone; conflicts are flagged | 1.1 §5.1.1 |
| 6 | Sneha | Defines qualification questions and weights | A validation warns if weights are unbalanced or a required question is unanswerable | 1.1 §5.5 |
| 7 | Sneha | Assigns representatives, languages, and capacity | Representatives without Hindi capability cannot be assigned Hindi leads | 1.1 §5.8 |
| 8 | Rhea | Enables English and requests Hindi | English is active; Hindi shows "pending quality validation" until the bar is met | 1.1 §5.2, §10.2 (8) |
| 9 | Rhea | Runs a preview call in test mode | A sandbox conversation using real configuration; no prospect is contacted | 1.1 §5.14 |
| 10 | Karan | Approves go-live | The approval is recorded with actor and time; the first live lead may now be called | 1.1 §4.1 |

**Expected outcome.** A validated workspace where every required step is complete, the agent answers from approved knowledge, calling policy is enforced, and exactly one language is live (or two, if Hindi has passed). The owner knows what will happen to the first lead.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| Hindi has not yet passed its quality bar | English-only go-live | Hindi is visibly "not offered to prospects"; no partial or experimental exposure |
| Knowledge is insufficient to answer core questions | Go-live blocked or narrowed | The checklist names the unanswered core topics as blockers |
| CRM connection must be deferred | Go-live blocked | Outcome synchronisation is required in scope; the platform explains why and offers a retry |
| A representative is added later | Incremental setup | Only that person's calendars and language capability need configuration |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Calendar authorisation fails or is revoked | Step marked failed with the specific reason; go-live blocked | Reconnect; queued leads are not called until booking is possible |
| HubSpot field mapping misses a required field | A named, actionable list of unmapped fields | Map or explicitly defer each; the checklist will not pass until resolved |
| Test call exposes a wrong or unsupported answer | The answer and its knowledge source are shown so the gap is identifiable | Add or correct knowledge; re-run preview; nothing reached a prospect |
| A configuration would breach calling policy | Save is rejected with the conflicting rule quoted | Adjust the window; the system will not accept a policy-violating setup |
| Teammate loses access mid-setup | Checklist retains progress; the step shows who owns it | Reassign the step; no partial live configuration exists |

### Acceptance criteria
XA-22 (setup completion), XA-23 (go-live gating), XA-24 (test-mode isolation).

---

## Journey B — Sales Manager Configures an AI Sales Agent

| Field | Detail |
| --- | --- |
| **Starting point** | The workspace is connected; Sneha has not yet tuned qualification for her mid-market team. |
| **Trigger** | Initial setup, a quality review finding, or a quarterly recalibration. |
| **Actor** | Sneha (Sales Manager). |
| **User goal** | Produce a configuration that qualifies consistently, books correctly, and can be changed safely. |
| **Preconditions** | Knowledge is approved; at least one representative is assigned; calling policy is set by the owner. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Sneha | Opens the agent configuration | Current published version and last-changed date are visible | 1.1 §5.14 |
| 2 | Sneha | Sets the conversation objective | Choose between demo booking, callback capture, or disqualification as the default objective | 1.1 §5.1 |
| 3 | Sneha | Defines qualification questions and weights | Each question has type, required/optional, weight, and expected evidence | 1.1 §5.5 |
| 4 | Sneha | Sets thresholds | Qualified / needs-human / disqualified boundaries are shown on a scale | 1.1 §5.6 |
| 5 | Sneha | Sets booking rules | Buffers, minimum notice, daily caps, meeting type, and language requirement | 1.1 §5.8.1 |
| 6 | Sneha | Sets escalation rules | What triggers a human: explicit request, low confidence, pricing, authority, frustration | 1.1 §5.12 |
| 7 | Sneha | Previews behaviour | She asks sample questions and sees the agent's intended answer and source | 1.1 §5.4 |
| 8 | Sneha | Reviews impact on recent calls | A before/after comparison shows how many recent leads would change classification | New in this module |
| 9 | Sneha | Publishes the version | Publishing is atomic, attributed to her, and leaves the previous version restorable | 1.1 §9.6 |
| 10 | Sneha | Notifies the team | Representatives see the change summary; nothing about their daily flow changes until a call uses the new version | — |

**Expected outcome.** A published, versioned configuration that applies identically to every call, with a preview and rollback path. Sneha can explain every scoring decision the agent will make.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| She wants to start from a known-good version | Clone and edit | A copy is created; the published version is untouched until she publishes |
| The preview reveals a knowledge gap | Leave configuration, fix knowledge | She is returned to the same draft state after the knowledge update |
| Impact preview shows unacceptable reclassification | Abandon draft | Nothing changes for live calls; the draft can be discarded |
| A representative gains Hindi capability | Update assignment | Only future bookings are affected; existing bookings keep their owner |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Weights are internally inconsistent | Inline validation naming the conflict | Adjust and re-save; the draft is preserved |
| A required question cannot be answered naturally in Hindi | A language-specific preview warning | Reword or mark optional; the configuration is not published |
| Publishing is interrupted | The previously published version remains live | Retry; the draft is intact, and no half-published state exists |
| A change causes a quality drop after publishing | Quality trend and per-criterion agreement fall | Restore the previous version in one action, then investigate |
| Two managers edit simultaneously | A conflict notice identifying the other editor | Review the other change; merge deliberately rather than silently overwriting |

### Acceptance criteria
XA-25 (configuration preview), XA-26 (atomic publish and rollback), XA-27 (impact preview), XA-06 (explainability).

---

## Journey C — New Lead Enters the Platform

| Field | Detail |
| --- | --- |
| **Starting point** | A prospect submits a demo request, calls the sales line, or is synced from the CRM. |
| **Trigger** | Lead arrival from any connected source. |
| **Actor** | The platform; Karan/Sneha observe; Aria acts next. |
| **User goal** | Every eligible lead is contacted at the earliest permitted moment; nothing is lost, duplicated, or contacted unlawfully. |
| **Preconditions** | Workspace is live; calling policy and do-not-contact rules are configured; CRM connection is healthy. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Ananya | Submits the website demo form at 21:40 IST | Standard form confirmation on the website | — |
| 2 | Platform | Creates the lead record | Lead appears with source, language signal, and status "queued" | 1.1 §5.1 |
| 3 | Platform | Checks eligibility: region, segment, consent, do-not-contact | If excluded, the lead is suppressed with the specific reason | 1.1 §5.1.1 |
| 4 | Platform | Checks for duplicates and open opportunities | A match routes to the owning representative instead of calling | 1.1 §5.9 |
| 5 | Platform | Evaluates contact timing | 21:40 is outside 08:00–20:00; status becomes "queued — outside permitted calling hours" | 1.1 §5.1.1 |
| 6 | Platform | Reserves representative capacity for the next window | Sneha sees the lead in tomorrow's queue with a scheduled attempt | 1.1 §5.8 |
| 7 | Aria | At 08:02, attempts contact | Lead status changes to "contacting"; the attempt is time-stamped | 1.1 §5.1.1 |
| 8 | Platform | Records the outcome | Status, attempt count, delay reason, and next action are all visible | 1.1 §5.13 |

**Expected outcome.** The lead is accounted for, the policy delay is honest and visible, and the first attempt occurs at the first permitted moment (08:02, not 21:45). Sneha can distinguish this policy delay from a capacity failure.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| Lead arrives at 14:10 inside the window | Immediate contact | Attempt begins within the response target; no delay reason is recorded |
| Lead is an inbound call at 21:50 | Agent answers the inbound call | Inbound contact is prospect-initiated; the agent discloses, helps, and offers a callback if needed |
| Duplicate of an active opportunity | Suppression and routing | Owning representative is notified; no second call |
| Lead lacks a phone number | Alternate path | The lead is flagged for a human task rather than silently dropped |
| Prospect previously opted out | Permanent suppression | Suppression reason is shown; no attempt is ever made |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Lead source stops delivering | Lead volume visibly drops; a source-health indicator degrades | Sneha is alerted; manual import or reconnect; no false "no leads today" conclusion |
| Duplicate detection is wrong (false positive) | The lead is routed, not called | The representative can release it and confirm it is new; the decision is recorded |
| Consent is unknown | The lead is held, not called | The reason is visible; the tenant resolves consent before any attempt |
| Platform capacity is exhausted | Leads queue with a bounded wait and a recorded reason | Aria resumes; no lead is marked attempted without a real call |
| Timezone or region data is wrong | The lead may be queued incorrectly | Sneha can correct the lead's region; the attempt is rescheduled, not force-dialled |

### Acceptance criteria
XA-01 (first attempt timing), XA-12 (policy enforcement), XA-13 (duplicate suppression), XA-14 (delay reason visibility).

---

## Journey D — AI Agent Contacts and Qualifies the Lead

| Field | Detail |
| --- | --- |
| **Starting point** | The lead is eligible and inside a permitted calling window. |
| **Trigger** | Scheduled contact attempt at 08:02. |
| **Actor** | Aria (AI Voice Agent); Ananya responds. |
| **User goal** | Aria: reach the prospect, confirm consent, qualify accurately, and reach a correct outcome. Ananya: get a useful answer without being pressured. |
| **Preconditions** | Knowledge approved; qualification criteria published; representative availability known. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Aria | Places the call and greets | "Hi, this is Aria from Northwind Analytics. I'm Northwind's AI assistant…" | 1.1 §5.1 |
| 2 | Aria | Discloses AI identity and confirms timing | Ananya hears who is calling and why, and can end the call immediately | 1.1 §8.3 |
| 3 | Ananya | Confirms it is a good time | Conversation continues; if not, Aria offers a callback | 1.1 §5.1.1 |
| 4 | Aria | Detects and confirms language | Opens in English (form language); follows a switch to Hindi without restarting | 1.1 §5.2 |
| 5 | Aria | Qualifies adaptively | Questions follow the conversation, not a rigid script; answers are captured verbatim where possible | 1.1 §5.5 |
| 6 | Ananya | Answers, asks questions, raises objections | Aria answers from approved knowledge and handles objections without inventing commitments | 1.1 §5.4, §5.7 |
| 7 | Aria | Scores with evidence | For each criterion: met, partially met, or unknown, with the supporting statement | 1.1 §5.6 |
| 8 | Aria | Chooses the outcome | Books, disqualifies with reason, schedules a callback, or escalates | 1.1 §5.12 |
| 9 | Aria | Closes and records | Ananya hears a clear "what happens next"; the record is complete before the call ends | 1.1 §5.10 |

**Expected outcome.** A complete conversation ending in one of five interpretable outcomes: booked, disqualified with reason, callback scheduled, escalated, or opted out. Every qualification answer has evidence; nothing is inferred silently.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| No answer | Voicemail or retry | A brief, compliant message where permitted; follow-up scheduled inside permitted windows |
| Wrong person answers | Correction | Aria asks for the right contact or offers to call back; no qualification attempt on the wrong person |
| Prospect switches to Hindi at turn 4 | Language continuation | Qualification state carries over; no question is repeated |
| Prospect is hostile | De-escalation and exit | Aria stays polite, offers a human or callback, and ends the call respectfully |
| Confidence is below threshold | Honest uncertainty | Answer recorded as unknown; the lead routes to human review rather than a false score |
| Prospect asks to be called later | Callback capture | A specific window inside policy is agreed and recorded |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Audio degrades | Aria asks once for repetition, then offers a callback | Call marked quality-degraded; a human follows up |
| A name or number is misheard | Aria confirms critical details back | Ananya corrects; the corrected value is what is recorded |
| Knowledge does not cover a question | Aria says it cannot confirm and will not guess | Question captured as a knowledge gap; follow-up committed |
| Prospect opts out mid-call | Immediate stop | Opt-out recorded and enforced across all future outreach |
| Platform fails mid-call | Call cannot continue | Prospect receives a callback commitment if possible; the failure is attributed to the platform, not the lead |

### Acceptance criteria
XA-02 (disclosure), XA-03 (language continuity), XA-04 (evidence completeness), XA-15 (opt-out), XA-16 (quality-degraded handling).

---

## Journey E — Customer Asks Product Questions

| Field | Detail |
| --- | --- |
| **Starting point** | Mid-qualification, Ananya asks about a product capability. |
| **Trigger** | A product, integration, security, or comparison question. |
| **Actor** | Ananya asks; Aria answers. |
| **User goal** | Ananya: a straight, trustworthy answer. Aria: answer from approved knowledge or admit the gap. |
| **Preconditions** | Approved knowledge exists and is current; competitive positioning is approved where relevant. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Ananya | Asks a question | A natural question, potentially mid-sentence or interrupting | 1.1 §5.1 |
| 2 | Aria | Classifies the question | It answers directly or states that it cannot confirm | 1.1 §5.4 |
| 3 | Aria | Answers from approved knowledge | The answer is specific and scoped to what is documented | 1.1 §5.4 |
| 4 | Aria | Handles comparison questions carefully | Approved positioning only; no disparagement; no invented superiority claims | 1.1 §5.7 |
| 5 | Ananya | Follows up or challenges | Aria clarifies without repeating the whole answer | 1.1 §5.1 |
| 6 | Aria | Captures gaps | If unsupported, it records the exact question for human follow-up | 1.1 §5.14 |
| 7 | Aria | Returns to the objective | It resumes qualification from where it paused | 1.1 §5.5 |

**Expected outcome.** Ananya's question is answered accurately or honestly declined, and the conversation continues without losing state. Any gap becomes a recorded, actionable item rather than a silent failure.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| Question is about pricing | No quote | "I can't quote or negotiate pricing — I'll make sure it's covered in your demo" |
| Question requires a security certification claim | No overpromise | Aria states only what is documented and routes the rest to a specialist |
| Question is comparative | Approved positioning | Competitor is not disparaged; no unverified claim is made |
| Question is ambiguous | Clarification | Aria asks one clarifying question rather than guessing |
| Question is outside the product domain entirely | Bounded answer | Aria says it cannot help with that and returns to the purpose of the call |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Two approved documents conflict | Aria answers from the more recent approved source and flags the conflict | Conflict is surfaced in the knowledge review queue |
| Knowledge is stale | The answer may be outdated | Staleness indicators trigger re-approval; affected calls are reviewable |
| Question needs a human specialist | Aria says so plainly | Escalation or explicit follow-up window; the question is recorded |
| Answer is accurate but confusing | Ananya asks again | Aria rephrases briefly rather than repeating verbatim |

### Acceptance criteria
XA-05 (no invented claims), XA-17 (gap capture), XA-18 (answer traceability).

---

## Journey F — Customer Requests a Human Representative

| Field | Detail |
| --- | --- |
| **Starting point** | A live call in progress. |
| **Trigger** | Explicit request ("let me talk to a person"), detected frustration, repeated confusion, pricing negotiation, or a policy rule. |
| **Actor** | Ananya triggers; Aria transfers; Daniel receives. |
| **User goal** | Ananya: speak to someone who can actually help. Daniel: join already informed. |
| **Preconditions** | Daniel is available, or a callback policy exists; context handoff is available. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Ananya | Asks for a human | Immediate acknowledgement; no attempt to talk her out of it | 1.1 §5.12 |
| 2 | Aria | Stops qualifying | The conversation stops moving toward booking until the human decides | 1.1 §5.12 |
| 3 | Aria | Finds a matching representative | Checks language (Hindi), segment (mid-market), and availability | 1.1 §5.8 |
| 4 | Aria | Prepares the handoff | Transcript, qualification state, objections, and sentiment are attached | 1.1 §5.12 |
| 5 | Aria | Announces the transfer | "Daniel will join — he already has our conversation, so you won't repeat anything" | 1.1 §5.12 |
| 6 | Daniel | Joins and continues | He opens with context, not with "how can I help you today?" | 1.1 §5.12 |
| 7 | Platform | Marks the takeover | The transcript shows the handoff point and who took over | 1.1 §5.10 |
| 8 | Daniel | Concludes and records | Outcome and any human-only commitments are recorded | 1.1 §5.9 |

**Expected outcome.** A warm transfer in which Ananya never repeats herself and Daniel speaks as if he had been on the call. If no human is available, she receives specific callback windows inside permitted hours.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| No representative available | Callback commitment | Two specific windows are offered; one is recorded with an owner |
| Representative is available but not Hindi-capable | Skill-matched transfer | Aria does not offer a Hindi speaker who cannot speak Hindi; it escalates to the right person or a callback |
| Manager initiates takeover proactively | Manager joins | Same context handoff; reason is recorded |
| Ananya declines the callback | Graceful close | Reason recorded; follow-up respects her preference |
| The transfer takes time | Holding experience | Aria explains the wait and offers to call back instead of leaving silence |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Transfer drops | The prospect is reconnected or called back | Incident flagged; a human owns the follow-up |
| Representative joins without context | The rep asks a question already answered | Context handoff is a product requirement, tested by XA-06; recurring cases are defects |
| No one is reachable at all | Fallback message and specific windows | Callback is scheduled and assigned; escalation reason recorded |
| Prospect hangs up during transfer | Call ends | The record shows an incomplete transfer; a callback is attempted inside policy |

### Acceptance criteria
XA-06 (context before human speaks), XA-07 (transfer time), XA-19 (callback specificity).

---

## Journey G — AI Agent Books a Demonstration

| Field | Detail |
| --- | --- |
| **Starting point** | Qualification has met the booking threshold. |
| **Trigger** | Qualified outcome and prospect agreement to see a demo. |
| **Actor** | Aria books; Ananya chooses a time; Daniel receives it. |
| **User goal** | A confirmed demonstration with the right representative, at a time that is real and unambiguous. |
| **Preconditions** | Representative availability exists; calendar connected; booking rules configured. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Aria | States that a demo is the next step | A clear explanation of what the demo covers and how long it takes | 1.1 §5.8 |
| 2 | Aria | Matches a representative | Language (Hindi), segment, and availability are resolved before slots are offered | 1.1 §5.8.1 |
| 3 | Aria | Offers real slots | Two or three options with day, date, and time | 1.1 §5.8.1 |
| 4 | Ananya | Selects a slot | She hears the time in her local timezone | 1.1 §5.8.1 |
| 5 | Aria | Confirms timezone explicitly | "Thursday 12 November, 10:00 a.m. your time — India Standard Time. Correct?" | 1.1 §5.8.1 |
| 6 | Aria | Re-checks availability at booking | If the slot was taken, the next valid option is offered, not a double booking | 1.1 §5.8.1 |
| 7 | Platform | Writes calendar and CRM together | Booking reference appears on both the event and the CRM record | 1.1 §5.9 |
| 8 | Aria | Delivers confirmation | Time, timezone, duration, and reschedule/cancel options | 1.1 §5.8.1 |
| 9 | Platform | Attaches the brief to the event | Daniel sees the brief with the calendar entry | 1.1 §5.10 |

**Expected outcome.** Exactly one event, on both systems, in the prospect's confirmed timezone, with the right representative and an attached brief. Ananya knows precisely when to attend.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| No acceptable slot exists | Callback capture | Preferred windows are recorded for a human; no fabricated availability |
| Prospect needs to check with a colleague | Deferred decision | Aria offers to hold the slot briefly or call back; it does not create a tentative booking silently |
| Slot disappears between offer and confirmation | Alternative offered | Aria apologizes and offers the next valid slot; no double booking |
| Prospect wants to reschedule later | Self-service link | Confirmation includes reschedule and cancel options |
| Timezone is ambiguous | Explicit confirmation | Aria states the city/timezone and reads the time back before booking |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| CRM write fails after booking | Booking exists; the CRM record does not | The booking is surfaced in a human queue and retried idempotently; no duplicate event |
| Calendar write fails | No confirmed slot | Aria does not tell the prospect it is booked; it offers a callback and alerts the tenant |
| Confirmation message fails | Booking exists; no confirmation received | The platform retries and surfaces the failure; the rep sees the booking and can confirm manually |
| Two bookings attempt the same slot | One succeeds | The second is rejected and offered an alternative |

### Acceptance criteria
XA-08 (timezone confirmation), XA-09 (single booking), XA-10 (confirmation content), XA-11 (brief availability).

---

## Journey H — Sales Representative Reviews the Lead Before the Demonstration

| Field | Detail |
| --- | --- |
| **Starting point** | A demonstration is booked for tomorrow at 10:00 IST. |
| **Trigger** | The rep begins preparation, typically the day before or the morning of. |
| **Actor** | Daniel (Representative). |
| **User goal** | Understand the prospect well enough to run a relevant demo in under a few minutes of reading. |
| **Preconditions** | Brief generated; transcript available; score with evidence present. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Daniel | Opens his day | Tomorrow's demo shows time in his timezone, prospect, score, and brief status | 1.1 §5.10 |
| 2 | Daniel | Opens the brief | Who they are, what they want, agreed points, objections, open questions | 1.1 §5.10 |
| 3 | Daniel | Checks the score | Criteria met and unknown, each with a supporting quote | 1.1 §5.6 |
| 4 | Daniel | Reviews the objection | "Competitor quoted less" with the exact phrasing and approved positioning | 1.1 §5.7 |
| 5 | Daniel | Opens a transcript moment | Only if a specific claim matters; he can jump directly to it | 1.1 §5.10 |
| 6 | Daniel | Accepts or disputes | Accepting is one action; disputing requires a reason | 1.1 §5.14 |
| 7 | Daniel | Adds a preparation note (optional) | His note is attached to the event for himself | — |
| 8 | Daniel | Runs the demo | He opens with the prospect's stated priorities, in Hindi | — |

**Expected outcome.** Daniel walks in prepared: he knows the three facts that change how he runs the demo, and he can defend the score if asked. No listening to a full recording required.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| Brief is flagged at risk (incomplete) | Early warning | Daniel sees the gap and can request context before the demo |
| Lead was reassigned | Updated brief | New owner sees the same brief and the assignment history |
| Daniel disagrees with the score | Dispute | Reason recorded; the manager sees the dispute in the queue |
| Ananya asked an unanswered question | Open question list | Daniel sees it and can prepare an answer or acknowledge it live |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Brief is missing or stale | Clear "not ready" state, not an empty page | Daniel can open the transcript directly; the gap is flagged to the admin |
| Wrong representative assigned by language | Impossible per assignment rules, or visible | Reassignment moves the event and the brief |
| Double booking | Prevented at booking time | If it occurs, it is a defect; one event is cancelled and communicated |
| Transcript unavailable | Brief may lack evidence links | Summary and score remain; the incident is surfaced |

### Acceptance criteria
XA-11 (brief availability), XA-20 (brief completeness), XA-21 (dispute resolution).

---

## Journey I — Sales Manager Evaluates Call Quality

| Field | Detail |
| --- | --- |
| **Starting point** | Sneha opens the quality queue after the morning call block. |
| **Trigger** | Daily review cadence or an alert on a low-quality call. |
| **Actor** | Sneha (Sales Manager). |
| **User goal** | Find the calls that need correction, understand why, and fix the cause rather than the symptom. |
| **Preconditions** | Evaluation scores exist per call, per language; evidence links are available. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Sneha | Opens the quality queue | Ranked worst-first, with language, segment, and score | 1.1 §5.14 |
| 2 | Sneha | Opens a conversation | Scorecard: accuracy, qualification completeness, policy adherence, tone | 1.1 §5.14 |
| 3 | Sneha | Reads the evidence | Each score component links to the quotes that drove it | 1.1 §5.6 |
| 4 | Sneha | Spot-checks a moment | She can review the relevant transcript segment | 1.1 §5.10 |
| 5 | Sneha | Agrees or overrides | Agreeing is one action; overriding requires a reason | 1.1 §5.14 |
| 6 | Sneha | Routes the fix | Knowledge gap → Rhea; configuration → her own draft; behaviour → coaching note | 1.1 §5.4 |
| 7 | Sneha | Marks reviewed | The item leaves the queue with an outcome | 1.1 §5.14 |
| 8 | Sneha | Reviews trends | Recurring objections and gaps by language and segment | 1.1 §5.13 |

**Expected outcome.** The worst conversations are corrected first, each with a recorded cause and a routed fix. Quality scores stay honest because a human can disagree and be heard.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| She wants to sample good calls | Filter by high score | She can spot-check strengths, not only failures |
| The evaluation itself is wrong | Override | Reason recorded; recurring evaluator errors become a quality signal |
| Hindi calls score differently | Language filter | She sees the bar applied separately per language |
| A policy incident appears | Escalated path | It is surfaced as an incident, not a routine KPI miss |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Queue backlog grows | Aging indicator | Items are prioritized; backlog is visible to the owner |
| Transcript errors make evaluation unreliable | Evidence mismatch | The call is flagged; the evaluator is not trusted for that call |
| Sampling misses a bad call | Only sampled calls reviewed | Risk-based sampling; policy adherence is system-verified, not sample-only |
| Overrides pile up on one criterion | Concentration view | The criterion is flagged for recalibration |

### Acceptance criteria
XA-06 (explainability), XA-26 (evaluation override), XA-28 (review time), XA-29 (language-separated quality).

---

## Journey J — Organization Owner Reviews Business Performance

| Field | Detail |
| --- | --- |
| **Starting point** | Karan opens the monthly business summary. |
| **Trigger** | Monthly review, board preparation, or a cost anomaly alert. |
| **Actor** | Karan (Organization Owner). |
| **User goal** | Decide whether the platform is producing pipeline efficiently and safely, and what to change. |
| **Preconditions** | Calls and bookings attributed; quality and policy data available for the period. |

### Main interaction steps

| # | Actor | Action | What the user experiences | Rule applied |
| --- | --- | --- | --- | --- |
| 1 | Karan | Opens the summary | Bookings, cost per booked meeting, escalation rate, policy adherence | 1.1 §5.13 |
| 2 | Karan | Checks cost | Cost per call and per booked meeting, split by segment and language | 1.1 §10.2 (6) |
| 3 | Karan | Checks where leads went | Booked, disqualified, callback, escalated, opted out, policy-delayed | 1.1 §10.2 (3) |
| 4 | Karan | Compares periods | Current vs. previous, with sample sizes shown | — |
| 5 | Karan | Drills into an anomaly | He reaches the contributing conversations and their outcomes | 1.1 §1.4 |
| 6 | Karan | Checks policy | 100% adherence, or a named incident with its resolution | 1.1 §10.2 (11) |
| 7 | Karan | Checks language performance | Hindi quality and booking rate compared with English | 1.1 §10.2 (8) |
| 8 | Karan | Decides and shares | Expand, adjust hours, or hold; export matches on-screen figures | 1.1 §1.5 |

**Expected outcome.** Karan can answer "is this working, at what cost, and is it safe?" without asking an analyst, and can defend every number.

### Alternate paths

| Condition | Path | What the user experiences |
| --- | --- | --- |
| Hindi is below the bar | Language-level view | The shortfall is explicit; he can choose to keep it off until fixed |
| Cost spikes | Anomaly drill-down | The cause (longer calls, retries, language mix) is visible |
| Bookings cancelled later | Booked vs. held view | He sees both, not a flattering single number (DEC-08) |
| He needs the underlying data | Export | Machine-readable export of the same period |

### Failure scenarios and recovery

| Failure | What the user sees | Recovery |
| --- | --- | --- |
| Data lags behind live calls | Freshness timestamp | The period is marked incomplete rather than showing a wrong total |
| Cost is not fully attributed | Unattributed amount shown explicitly | The gap is visible; engineering follow-up is tracked |
| Small sample makes a comparison misleading | Sample size shown | Interpretation is guarded; a trend over more periods is required |
| A booking is attributed to the AI but closed by a human | Clear attribution rules | The rule is stated on the report; disputes are traceable |

### Acceptance criteria
XA-30 (cost attribution completeness), XA-31 (funnel completeness), XA-32 (export parity), XA-33 (data freshness).

---

# Part 2 — AI Voice Agent Customer Experience

## 5.1 Experience principles

1. **The prospect is always in control.** They can interrupt, change language, ask for a human, or end the call at any point.
2. **Honesty beats fluency.** The agent admits what it does not know. It never fills a gap with a plausible claim.
3. **No commercial authority.** It never quotes, discounts, negotiates, or promises terms. It routes those conversations to a human.
4. **One question at a time.** It does not stack questions or read a form aloud.
5. **The record is the product.** Everything said becomes structured, evidence-linked data a human can trust.

## 5.2 Moment-by-moment requirements

| Moment | Required behaviour | Prohibited behaviour |
| --- | --- | --- |
| Initial greeting | Company name, caller identity, reason for the call | Pretending to be a person; ambiguous opener |
| AI disclosure | States it is an AI in the first agent turn, by default | Deferring disclosure until asked |
| Language selection | Opens in the lead's language signal; follows explicit switches immediately | Forcing a language; restarting the conversation |
| English and Hindi | Both must meet the same quality bar before being offered | Offering an unvalidated language to live prospects |
| Code-switching | Carries qualification state across the switch; mirrors the prospect's mix | Re-asking answered questions; correcting the prospect's language |
| Natural questions | Answers the actual question first, then returns to the objective | Deflecting every question to "the demo" |
| Interruptions | Stops speaking promptly; addresses the interruption; resumes the topic | Talking over the prospect; losing the thread |
| Objections | Acknowledges, uses approved positioning, records the objection | Arguing, disparaging a competitor, inventing a discount |
| Uncertainty | Says it cannot confirm; captures the gap; commits to follow-up | Guessing; asserting an unapproved claim |
| Human escalation | Complies immediately; transfers with context or offers specific windows | Delaying, persuading, or transferring without context |
| Appointment confirmation | Reads back date, time, timezone; confirms before booking | Booking without timezone confirmation |
| Closure | States what happens next and when; thanks the prospect | Ending without a next step; overpromising a timeline |

## 5.3 Dialogue 1 — Full English outbound call

*(Lead submitted a form nine hours earlier, outside the permitted window; the call occurs at the first permitted moment.)*

> **Aria:** "Hi, this is Aria calling from Northwind Analytics. I'm Northwind's AI assistant. You requested a demo on our website last night — is now still a good time for about two minutes?"
>
> **Ananya:** "Yes, go ahead."
>
> **Aria:** "Thanks. Just so you know, this call is recorded so your notes are accurate — you can ask me to stop at any time. May I ask a couple of quick questions to make sure the demo is useful?"
>
> **Ananya:** "Sure."
>
> **Aria:** "What are you using today for operations reporting?"
>
> **Ananya:** "A spreadsheet and an old ERP."
>
> **Aria:** "And how many people on your team would use the platform?"
>
> **Ananya:** "About thirty."
>
> **Aria:** "Thank you. Before we go further, how soon are you looking to decide?"
>
> **Ananya:** "— sorry, quick question first: does it work with SAP?"
>
> **Aria:** "Yes — we have a documented SAP integration. I'll come back to the timeline question in a moment; is that all right?"
>
> **Ananya:** "Sure. Probably next quarter."
>
> **Aria:** "Got it. One thing I should be straightforward about: a competitor's pricing came up with another team recently. I can't quote or negotiate pricing — I don't have that authority, and I won't guess. What I can do is note the comparison so the person running your demo comes prepared to cover it properly. Would that be useful?"
>
> **Ananya:** "Yes, that works."
>
> **Aria:** "Great. I have Thursday the twelfth at ten in the morning, or Friday the thirteenth at two in the afternoon. Which suits you better?"
>
> **Ananya:** "Thursday at ten."
>
> **Aria:** "Just to confirm — Thursday the twelfth of November at ten a.m. your time, India Standard Time. Is that correct?"
>
> **Ananya:** "Yes."
>
> **Aria:** "You're booked. Daniel Fernandes will run the demo and can continue in Hindi if you prefer. The confirmation is going to your email now, with a link to reschedule or cancel. Anything else before we finish?"
>
> **Ananya:** "No, that's all."
>
> **Aria:** "Thank you for your time, Ananya. You'll have the confirmation in a moment. Goodbye."

**Product behaviours demonstrated:** disclosure before qualification; recording notice; interruption handled and topic resumed; objection acknowledged without a pricing commitment; timezone read back; one booking; confirmation content; clear closure.

## 5.4 Dialogue 2 — Hindi conversation

*(The prospect asks to continue in Hindi at the start; the agent switches without restarting.)*

> **Aria:** "नमस्ते, मैं नार्थविंड एनालिटिक्स से बात कर रही हूँ। मैं नार्थविंड की AI असिस्टेंट हूँ। क्या अभी दो मिनट बात करना ठीक रहेगा?"
> *(Hello, I'm calling from Northwind Analytics. I'm Northwind's AI assistant. Is now a good time for two minutes?)*
>
> **अनन्या:** "हाँ, बोलिए।"
> *(Yes, go ahead.)*
>
> **Aria:** "धन्यवाद। आपने हमारी वेबसाइट पर डेमो के लिए फ़ॉर्म भरा था। मैं समझना चाहूँगी — अभी आपकी टीम कौन-से टूल इस्तेमाल कर रही है?"
> *(Thank you. You filled in the demo form on our website. I'd like to understand — which tools does your team use today?)*
>
> **अनन्या:** "हम अभी स्प्रेडशीट और एक पुराना ERP इस्तेमाल करते हैं।"
> *(We currently use a spreadsheet and an old ERP.)*
>
> **Aria:** "समझ गई। इस प्लेटफ़ॉर्म का इस्तेमाल आपकी टीम के कितने लोग करेंगे?"
> *(Understood. How many people on your team will use the platform?)*
>
> **अनन्या:** "लगभग तीस लोग।"
> *(About thirty people.)*
>
> **Aria:** "और आप यह फ़ैसला किस टाइमलाइन में लेना चाहेंगे?"
> *(And what timeline are you working to for the decision?)*
>
> **अनन्या:** "अगले क्वार्टर तक।"
> *(By next quarter.)*
>
> **Aria:** "धन्यवाद। क्या गुरुवार सुबह दस बजे डेमो के लिए उपलब्ध होंगे?"
> *(Thank you. Would Thursday at ten in the morning work for the demo?)*
>
> **अनन्या:** "हाँ, ठीक है।"
> *(Yes, that's fine.)*
>
> **Aria:** "बुक हो गया — गुरुवार, दस बजे, आपके स्थानीय समय के अनुसार। कन्फ़र्मेशन ईमेल पर भेज रही हूँ। धन्यवाद, अनन्या जी।"
> *(Booked — Thursday at ten, your local time. I'm sending the confirmation by email. Thank you, Ananya.)*

**Product behaviours demonstrated:** Hindi greeting and disclosure; natural register rather than translated script; no mixed-language leakage; timezone stated as local; respectful address.

## 5.5 Dialogue 3 — English–Hindi code-switching

*(The call began in English. Qualification state already captured: ~30 users, spreadsheet + ERP, next quarter.)*

> **Ananya:** "Actually, हमारी टीम का काम ज़्यादातर operations side पर होता है — daily dispatch planning."
> *(Actually, our team's work is mostly on the operations side — daily dispatch planning.)*
>
> **Aria:** "समझ गई — तो डेमो में हम operations के workflows ज़्यादा दिखाएँगे, dispatch planning और daily reporting."
> *(Understood — then in the demo we'll focus more on operations workflows, dispatch planning and daily reporting.)*
>
> **Ananya:** "हाँ, और क्या इसमें role-based access है?"
> *(Yes, and does it have role-based access?)*
>
> **Aria:** "हाँ, role-based access documented है — आप अलग-अलग roles के लिए permissions सेट कर सकते हैं।"
> *(Yes, role-based access is documented — you can set permissions for different roles.)*
>
> **Ananya:** "Okay, that's helpful."
>
> **Aria:** "Great — so I have about thirty users, spreadsheet and ERP today, decision by next quarter, and we'll focus the demo on operations. Anything I've missed?"
> *(Note: the agent recaps in English but does not re-ask any answered question.)*

**Product behaviours demonstrated:** mid-call switch with state preserved; mirroring the prospect's mix rather than forcing one language; one recap instead of repeated questions; no manufactured fluency.

## 5.6 Dialogue 4 — Uncertainty and knowledge gap

> **Ananya:** "Do the dashboards work in Hindi?"
>
> **Aria:** "I can't confirm Hindi-language dashboards from our approved product documentation, so I won't guess. I'm recording it as an open question and a specialist will confirm before your demo — would that be acceptable?"
>
> **Ananya:** "Yes, please."
>
> **Aria:** "Done. It'll be in the brief for the demo, so it's answered on the day."

**Product behaviours demonstrated:** explicit non-claim; no invented capability; gap captured; concrete follow-up without an unauthorised date promise.

## 5.7 Dialogue 5 — Human escalation

**Variant A — a representative is available.**

> **Ananya:** "Can I just talk to a person?"
>
> **Aria:** "Of course. Let me check who's free… Daniel Fernandes from our mid-market team is available, and he speaks Hindi. I'll bring him in now — he'll already have our conversation, so you won't need to repeat anything. One moment, please."
>
> *(Daniel joins.)*
>
> **Daniel:** "Hi Ananya, Daniel here. I've got your notes — thirty users, spreadsheet and ERP today, and you're comparing us on price. Shall we pick up from there?"

**Variant B — no representative is available.**

> **Aria:** "Of course. No one's free this minute, and I don't want to leave you waiting. I can arrange a callback at four fifteen this afternoon or ten tomorrow morning — both within our calling hours. Which works better?"
>
> **Ananya:** "Ten tomorrow."
>
> **Aria:** "Booked as a callback for ten tomorrow morning, and I've attached our conversation so you won't repeat yourself. Thank you, Ananya."

**Product behaviours demonstrated:** immediate compliance; no persuasion attempt; skill-matched transfer; context handoff; specific windows inside policy when no human is available.

## 5.8 Dialogue 6 — Opt-out

> **Ananya:** "Please don't call me again."
>
> **Aria:** "Understood. I've recorded that you don't want further calls, and you won't receive any from us. Would you like me to cancel the demo as well, or keep the email confirmation?"
>
> **Ananya:** "Keep the demo."
>
> **Aria:** "Done — no more calls, and the demo stays booked. Goodbye."

**Product behaviours demonstrated:** immediate stop; no retention attempt; scope of the opt-out clarified; opt-out enforced across all future outreach.

## 5.9 What the agent must never say

| Prohibited | Reason | Approved alternative |
| --- | --- | --- |
| "I'm a real person" or an unqualified human name without AI disclosure | Deception; legal risk | "I'm Northwind's AI assistant." |
| "We can do X% off" or any price figure | No commercial authority (1.1 §8.3) | "Pricing is covered in your demo by the person who owns it." |
| "We're fully compliant with [regulation]" unless approved in knowledge | Unverifiable claim | "I can share what's documented; our specialist can confirm the rest." |
| "It integrates with everything" | Overpromise | "We have a documented integration with [named system]." |
| "I'll call you back at 3 p.m." outside permitted hours | Policy violation | Offer the nearest permitted window. |
| "You're booked" before timezone confirmation and availability re-check | Booking error | Confirm timezone and re-check, then confirm. |
| Any competitor disparagement | Brand and legal risk | Use approved comparative positioning only. |

---

# Part 3 — Journey Diagrams

These diagrams describe product experiences and decision points, not system components.

## 6.1 Organization onboarding

```mermaid
flowchart TD
    A1["Owner accepts workspace"] --> A2["Tenant admin opens setup checklist"]
    A2 --> A3["Connect Google Calendar"]
    A3 --> A4["Connect HubSpot and map fields"]
    A4 --> A5["Approve knowledge sources"]
    A5 --> A6["Owner sets calling hours and segments"]
    A6 --> A7["Manager defines qualification and weights"]
    A7 --> A8["Assign representatives and languages"]
    A8 --> A9{"Hindi quality bar met?"}
    A9 -->|"Yes"| A10["Enable English and Hindi"]
    A9 -->|"No"| A11["English only; Hindi pending"]
    A10 --> A12["Run preview call in test mode"]
    A11 --> A12
    A12 -->|"Answer or mapping is wrong"| A5
    A12 -->|"Looks right"| A13["Owner approves go-live"]
    A13 --> A14["First eligible lead may be called"]
    A3 -->|"Authorisation fails"| A3E["Blocked with actionable error"]
    A3E --> A3
    A6 -->|"Policy conflict"| A6E["Save rejected; conflicting rule shown"]
    A6E --> A6
```

## 6.2 Lead-to-demo journey

```mermaid
flowchart TD
    L1["Lead arrives: form, inbound call, or CRM sync"] --> L2{"Eligible and not opted out?"}
    L2 -->|"No"| L2X["Suppressed with recorded reason"]
    L2 -->|"Yes"| L3{"Duplicate or open opportunity?"}
    L3 -->|"Yes"| L3X["Routed to owning representative"]
    L3 -->|"No"| L4{"Inside permitted calling window?"}
    L4 -->|"No"| L4Q["Queued for next window; reason recorded"]
    L4 -->|"Yes"| L5["Aria places the call"]
    L4Q --> L5
    L5 --> L6{"Prospect reached?"}
    L6 -->|"No"| L6F["Compliant voicemail; follow-up inside windows"]
    L6 -->|"Yes"| L7["Disclose AI identity; confirm timing"]
    L7 --> L8["Qualify against configured criteria"]
    L8 --> L9["Answer questions from approved knowledge"]
    L9 --> L10{"Objection raised?"}
    L10 -->|"Yes"| L10H["Approved positioning; no pricing authority"]
    L10H --> L11
    L10 -->|"No"| L11{"Qualified?"}
    L11 -->|"No"| L11D["Disqualify with reason and evidence"]
    L11 -->|"Yes"| L12["Offer real slots; confirm timezone"]
    L12 --> L13{"Slot still available?"}
    L13 -->|"No"| L12
    L13 -->|"Yes"| L14["Book once; confirm to prospect"]
    L14 --> L15["Write summary, score, evidence, cost to HubSpot"]
    L15 --> L16["Representative receives the brief"]
    L7 -->|"Prospect asks for a human"| E1["Escalation journey"]
```

## 6.3 Human escalation journey

```mermaid
flowchart TD
    E1["Prospect requests a human, or escalation is triggered"] --> E2["Aria acknowledges and stops qualifying"]
    E2 --> E3{"Representative available with matching language and segment?"}
    E3 -->|"Yes"| E4["Attach transcript, qualification state, objections"]
    E4 --> E5["Warm transfer announced to prospect"]
    E5 --> E6{"Transfer connects?"}
    E6 -->|"Yes"| E7["Human continues without repetition"]
    E6 -->|"No"| E8["Aria resumes; commits to callback; incident flagged"]
    E3 -->|"No"| E9["Offer two specific windows inside permitted hours"]
    E9 --> E10["Record escalation reason and assign owner"]
    E10 --> E11["Callback performed with context attached"]
    E7 --> E12["Outcome and takeover point recorded"]
    E8 --> E10
    E11 --> E12
```

## 6.4 Sales manager review journey

```mermaid
flowchart TD
    M1["Manager opens quality queue"] --> M2["Queue ranked lowest score first, by language"]
    M2 --> M3["Open a conversation"]
    M3 --> M4["Scorecard: accuracy, completeness, policy, tone"]
    M4 --> M5["Evidence quotes and transcript moments"]
    M5 --> M6{"Manager agrees with evaluation?"}
    M6 -->|"Yes"| M7["Mark reviewed; optional coaching note"]
    M6 -->|"No"| M8["Override with required reason"]
    M8 --> M9{"Cause identified?"}
    M9 -->|"Knowledge gap"| M10["Route to knowledge owner"]
    M9 -->|"Configuration"| M11["Draft configuration change"]
    M9 -->|"Evaluator error"| M12["Flag evaluation pattern"]
    M10 --> M13["Trend view: objections, gaps, policy"]
    M11 --> M13
    M12 --> M13
    M7 --> M13
    M13 --> M14["Owner receives period summary"]
```

---

# Part 4 — Experience Acceptance Criteria

## 7.1 Measurable product targets

These are testable product requirements. They are **targets**, not measured results. Measurement definitions are deliberately behavioral so they can be verified in usability testing, pilot operation, or audit.

| ID | Criterion | Measure | Journey |
| --- | --- | --- | --- |
| XA-01 | First contact attempt timing | Attempt begins at the earliest permitted moment; median ≤ 5 min and p90 ≤ 30 min inside permitted windows | C, D |
| XA-02 | AI disclosure | 100% of calls state AI identity in the first agent turn, before any qualification question | D, 5.3 |
| XA-03 | Language continuity | After a mid-call switch, zero qualification questions are repeated by either party | D, 5.5 |
| XA-04 | Evidence completeness | 100% of scored criteria carry at least one supporting quote or an explicit "unknown" | D, H |
| XA-05 | No invented claims | Zero fabricated product, pricing, or compliance claims in sampled audits | E, 5.9 |
| XA-06 | Context before human speaks | 100% of takeovers show transcript, qualification state, and objections before the human's first turn | F, 5.7 |
| XA-07 | Takeover connection time | Connected and speaking within 10 s of acceptance, p95 | F |
| XA-08 | Timezone confirmation | 100% of bookings include an explicit read-back of date, time, and timezone before confirmation | G |
| XA-09 | Single booking | Zero duplicate events per lead; retries are idempotent | G |
| XA-10 | Confirmation content | Confirmation sent within 1 minute, containing date, time, timezone, and reschedule/cancel options | G |
| XA-11 | Brief availability | Brief available at least 15 minutes before the demo in ≥ 99% of bookings | G, H |
| XA-12 | Policy enforcement | Zero attempts outside permitted hours; zero contact after opt-out | C, D |
| XA-13 | Duplicate suppression | Duplicate leads routed instead of called in 100% of detected cases | C |
| XA-14 | Delay reason visibility | 100% of delayed leads show a reason distinguishable as policy vs. capacity | C |
| XA-15 | Opt-out immediacy | Opt-out recorded during the call and enforced across all channels immediately | D, 5.8 |
| XA-16 | Quality-degraded handling | Degraded calls are marked and followed up; never continued as if normal | D |
| XA-17 | Knowledge-gap capture | 100% of unsupported questions are captured with phrasing and segment | E |
| XA-18 | Answer traceability | Any answer can be traced to its approved source without leaving the call record | E, H |
| XA-19 | Callback specificity | 100% of no-human escalations offer at least two specific windows inside permitted hours | F |
| XA-20 | Brief completeness | Brief contains who, what they want, agreed points, objections, and open questions in 100% of generated briefs | H |
| XA-21 | Dispute resolution | Every dispute reaches a recorded resolution; none is silently discarded | H, I |
| XA-22 | Setup completion | 100% of required setup steps have status and owner until go-live | A |
| XA-23 | Go-live gating | Live calling is impossible while any required step is incomplete | A |
| XA-24 | Test-mode isolation | Preview and test calls never contact a real prospect | A, B |
| XA-25 | Configuration preview | Every configuration change can be previewed before publishing | B |
| XA-26 | Atomic publish and rollback | Publishing never leaves a partial state; previous version restorable in one action | B |
| XA-27 | Impact preview | A weight change shows affected recent leads before publishing | B |
| XA-28 | Review time | Manager completes a standard review in ≤ 3 minutes median | I |
| XA-29 | Language-separated quality | Quality is reported per language; one language cannot mask another | I, J |
| XA-30 | Cost attribution | 100% of completed calls have attributed cost; unattributed cost is shown explicitly | J |
| XA-31 | Funnel completeness | Every started lead appears in exactly one terminal or in-progress state | J |
| XA-32 | Export parity | Exported figures match on-screen figures for the same period | J |
| XA-33 | Data freshness | Reporting shows a freshness timestamp; incomplete periods are labelled | J |

## 7.2 Unverified assumptions

These are beliefs that shaped the design but cannot be guaranteed until measured. They must not be presented to customers as facts.

| ID | Assumption | What would invalidate it | Validation approach |
| --- | --- | --- | --- |
| XB-01 | Prospects accept an AI disclosure at the start without a material drop in booking rate | Booking rate materially lower than human baseline | Compare booking rate by disclosure variant during pilot |
| XB-02 | English–Hindi code-switching is handled well enough that prospects do not repeat themselves | Repeat-question rate above zero in sampled calls | Sample switch calls; count repeated questions |
| XB-03 | Hindi conversation quality can reach parity with English on the same knowledge base | Per-language quality diverges beyond the bar | Per-language quality measurement before enablement |
| XB-04 | Representatives will read a brief if it is attached to their existing calendar event | Brief-open rate below target before demos | Open-rate telemetry vs. demo start |
| XB-05 | Managers can judge a call from the scorecard in under three minutes | Median review time above target | Time-on-review measurement |
| XB-06 | Owners can interpret cost per booked meeting without finance help | Owners ask for clarification or misread the metric | Task-based comprehension testing |
| XB-07 | Recording notice at call start is acceptable in all target jurisdictions | Legal review requires different or region-specific wording | Legal review per launch region (DEC-06) |
| XB-08 | A three-minute demo is enough for prospects to judge value | Prospects ask for longer or decline after the demo | Post-demo feedback and show rate |
| XB-09 | Callback windows inside permitted hours are acceptable substitutes when no human is available | Prospects decline callbacks and disengage | Callback acceptance rate |
| XB-10 | Prospects will not perceive Hindi responses as translated English | Perceived-naturalness feedback falls below acceptable | Native-speaker review of sampled Hindi calls |

## 7.3 Criteria explicitly excluded from this module

- Numeric per-language quality bar — depends on DEC-02.
- Live audio monitoring consent mechanics — depends on DEC-03.
- Reminder cadence and no-show consequences — depends on DEC-05.
- Cost attribution rules for cancelled demos — depends on DEC-08.

---

# Part 5 — Inconsistencies and Missing Decisions

The full register is maintained in `user-personas.md` §7. Summary as it affects journeys:

| ID | Effect on journeys | Status |
| --- | --- | --- |
| INC-01 | Every Hindi dialogue and criterion assumes the language pair is English + Hindi; Module 1.1 still records Spanish | Applied with flag; approval required |
| INC-03 | Journey I and US-LCM-02 treat live *state* visibility as included and live *audio* as conditional | Open (DEC-03) |
| INC-04 | Journeys C, G, and H assume language + segment + capacity assignment; no model is approved | Open (DEC-04) |
| INC-05 | Journeys G and H contain no reminder cadence; no-shows are not modelled | Open (DEC-05) |
| INC-06 | Dialogues 1 and 2 include a recording notice that 1.1 does not specify | Open (DEC-06) |
| DEC-08 | Journey J shows booked and held meetings separately as a proposed resolution | Open |
| DEC-09 | Journey F offers two windows but sets no maximum callback delay | Open |

**Recommended order of resolution before Module 1.3:** INC-01 → DEC-03 → DEC-04 → DEC-02 → DEC-05/06/08/09.

---

**Module 1.2, Part 2 complete. Module 1.3 not started.**
