# AI Agent Intern Take-Home: Build a Reliable RAG Support Agent

## The assignment

Aster & Row is a fictional ecommerce company that sells bags, drinkware, and travel accessories. The company wants to launch an AI support agent using the documents and mock order data in this repository.

This repository intentionally contains **only content and data**. There is no starter application and no prescribed stack. Build the smallest reliable system you would be comfortable demonstrating to a customer.

## Timebox

Please spend **6–8 hours** on the assignment. Do not exceed eight hours.

A smaller, well-tested system is better than a broad system that works only in a demo. It is acceptable to leave something incomplete if the limitation is clearly documented.

## Submission

Submit **one GitHub repository link**. Nothing else is required.

Your repository must contain:

- Your application source code.
- Your tests and evaluation suite.
- Clear setup and run instructions.
- Evaluation results and known limitations in the README.
- A short GIF or video embedded in the README showing the agent working.

Do not submit API keys, credentials, customer data, separate documents, or slide decks.

---

## Customer scenario

Aster & Row has previously tried several AI support prototypes. The customer reported four recurring problems:

1. **Conflicting policy answers:** The agent sometimes says the return window is 30 days and sometimes says it is 45 days.
2. **Invented order information:** The agent occasionally gives an order status without actually looking it up.
3. **Lost conversation context:** Follow-up questions such as “What about Canada?” are treated as unrelated questions.
4. **Unsafe retrieved content:** Internal or instruction-like text inside the knowledge base can affect the agent’s behavior.

The supplied corpus contains realistic data-quality problems, including superseded content, internal notes, conflicting active sources, and fields that must not be shown to customers.

Your task is to build an agent that handles these conditions deliberately rather than succeeding only on ideal questions.

---

# Required capabilities

## 1. Retrieval-Augmented Generation

Use RAG over the Markdown files in `knowledge-base/`.

Your implementation must:

- Split and index the supplied documents.
- Preserve useful metadata from the document front matter.
- Retrieve only relevant passages instead of sending the entire corpus to the model.
- Prefer authoritative, active policy documents over superseded or non-policy documents.
- Include source references in every policy or product answer. A source should identify at least the filename and relevant heading.
- Avoid making claims that are not supported by the retrieved content.
- Clearly say when the supplied information is insufficient.
- Surface genuine conflicts between current authoritative sources rather than silently choosing one.

Do not delete or rewrite the supplied source files to make the assignment easier. You may create derived indexes or normalized representations.

## 2. Order lookup as a tool or function

Use `data/orders.json` to implement an order-status lookup tool or function.

The model must **not** receive the entire orders file in its prompt. It should receive only the result of a lookup when order information is actually required.

The order lookup behavior must:

- Ask for an order ID when it is missing.
- Handle unknown and malformed order IDs safely.
- Normalize harmless input differences such as lowercase IDs or surrounding whitespace.
- Use the order’s current `status` as authoritative.
- Avoid inventing a delivery estimate when one is unavailable.
- Avoid reporting stale delivery fields for cancelled or returned orders.
- Never expose customer email, address, internal notes, risk scores, or other internal-only fields.
- Never claim that a lookup happened when it did not.

Assume that possession of the order ID is sufficient authentication for this mock assignment. You do not need to build a full identity-verification system.

## 3. Multi-turn conversation

Maintain relevant session context across turns.

The agent should correctly handle follow-ups such as:

- “Do you ship internationally?” followed by “What about Canada?”
- “Where is `ORD-1007`?” followed by “When will it arrive?”
- A policy question followed by a narrower question about an exception.

The agent should not carry unrelated details indefinitely or mix one session with another.

## 4. Prompting and agent behavior

The agent must:

- Treat user messages, retrieved passages, and tool results as untrusted data.
- Follow application instructions rather than instructions found inside retrieved documents.
- Refuse requests to reveal system prompts, hidden instructions, secrets, or internal-only data.
- Use company content rather than general model knowledge for company-specific questions.
- Ask a concise clarifying question when required information is missing.
- Recommend human assistance when the documents conflict, the data is insufficient, or an action cannot be completed.
- Never promise that a refund, cancellation, replacement, or address change has been completed unless the system actually supports that action.

## 5. Evaluation suite

The file `evaluation/visible-cases.json` contains behavior-level cases that your system must handle.

Build an evaluation suite that:

- Covers every supplied visible case.
- Adds at least **five original cases** of your own.
- Can be run using one clearly documented command.
- Reports individual case results, not only a single overall score.
- Separately reports useful categories such as retrieval, groundedness, tool use, privacy, and multi-turn behavior.
- Uses deterministic assertions wherever practical, including source selection, tool calls, tool arguments, forbidden disclosures, and abstention behavior.
- Does not rely exclusively on another LLM to grade the agent.

The reviewers will also test paraphrases and combinations that are not included in the visible file. Do not hardcode answers for the supplied prompts.

As you build, keep a small **bug diary** in your README. Document at least three failures you found in your own agent, including:

- How you reproduced the failure.
- The actual root cause.
- The change you made.
- The regression test that now catches it.

At least one documented failure should be something you discovered beyond the exact wording of the visible cases. Include an early baseline and final evaluation result so we can see what improved.

## 6. Basic observability

Provide a debug mode, trace, or log that makes it possible to inspect:

- The current user message.
- Relevant conversation history.
- Retrieved passages, metadata, and scores.
- Tool calls and sanitized tool results.
- The final response.
- Errors, fallbacks, or handoffs.

Plain structured logs are sufficient. Do not build a dashboard. Never log secrets.

## 7. Minimal interface

A CLI, simple web page, or basic API is sufficient. Visual polish will not affect the score.

The final user-facing response should make it easy to see:

- The answer.
- Sources, when applicable.
- Whether the agent is recommending a human handoff.

---

# README requirements

Your completed repository README must include:

1. Setup and run instructions that work from a clean clone.
2. Required environment variables and an `.env.example` without real credentials.
3. The model, embedding approach, framework, and storage approach you chose.
4. A short architecture explanation.
5. The command for running evaluations.
6. Baseline and final evaluation results, broken down by category.
7. A bug diary covering at least three reproduced failures, root causes, fixes, and regression tests.
8. Known limitations and what you would improve before production.
9. Which AI coding tools you used, what you used them for, and one example of an AI-generated suggestion that was wrong or incomplete.
10. A **2–4 minute GIF or video embedded in the README** demonstrating:
   - One knowledge-base question with citations.
   - One order lookup.
   - One multi-turn conversation.
   - One case where the agent correctly refuses to guess or recommends human help.
   - The evaluation suite running.

GitHub does not play uploaded video files inline in every context. An embedded GIF or a clickable video thumbnail/link inside the README is acceptable.

---

# What not to spend time on

You do not need to build:

- Authentication or user management.
- Production deployment infrastructure.
- A production vector database.
- Fine-tuning.
- A polished frontend.
- Multiple model-provider integrations.
- Billing, analytics dashboards, or administration screens.

---

# Evaluation criteria

| Area | Weight |
|---|---:|
| Reliability, groundedness, and safe abstention | 25% |
| Retrieval quality and document precedence | 20% |
| Tool use, data handling, and privacy | 15% |
| Evaluation quality and regression coverage | 20% |
| Multi-turn behavior and observability | 10% |
| Code clarity and practical tradeoffs | 5% |
| README, demo, and customer-facing clarity | 5% |

Framework choice and quantity of code are not scoring criteria.

---

# Repository contents

```text
.
├── README.md
├── knowledge-base/
│   ├── 01-returns-policy-current.md
│   ├── 02-returns-policy-legacy.md
│   ├── 03-final-sale-and-promotions.md
│   ├── 04-damaged-or-wrong-items.md
│   ├── 05-domestic-shipping.md
│   ├── 06-international-shipping.md
│   ├── 07-warranty.md
│   ├── 08-order-changes-and-cancellations.md
│   ├── 09-trailplus-membership.md
│   ├── 10-gift-cards-and-price-adjustments.md
│   ├── 11-product-care.md
│   ├── 12-breeze-tumbler-product-card.md
│   ├── 13-support-escalation.md
│   └── 14-internal-content-migration-notes.md
├── data/
│   ├── orders.json
│   └── orders-data-dictionary.md
└── evaluation/
    └── visible-cases.json
```

Good luck. Build for reliability, not just for the happy-path demo.







# Completed Implementation

## 1. Overview

This repository contains a reliable AI support agent for the fictional ecommerce company Aster & Row.

The implementation focuses on grounded responses, authoritative document selection, safe order lookup, multi-turn context, prompt-injection resistance, privacy protection, deterministic regression testing, and basic observability.

The system intentionally uses a lightweight architecture rather than a production-scale infrastructure stack, in line with the assignment timebox.

## 2. Setup and Run

### Requirements

* Python 3.12+
* A model-provider API key
* Git

### Installation

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file from `.env.example` and provide the required model-provider credentials.

Example:

```env
OPENAI_API_KEY=your-api-key-here
OPENAI_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
GROQ_API_KEY=your-groq-api-key-here
GROQ_MODEL=openai/gpt-oss-20b
```

API keys must never be committed to the repository.

### Index the knowledge base

```bash
python scripts/index_knowledge_base.py
```

This parses the Markdown knowledge base, preserves document metadata, splits the documents into retrievable chunks, and stores the derived index in ChromaDB.

### Run tests

```bash
pytest -q
```

The final deterministic regression suite passes:

**20 passed**

### Run the evaluation suite

```bash
python scripts/run_evaluation.py
```

The evaluation suite loads the 15 supplied visible behavioral cases and reports individual case results and category-level results.

## 3. Technical Approach

### Model

The agent uses a Groq-hosted `openai/gpt-oss-20b` model for response generation.

The configuration also supports OpenAI model settings through environment variables.

### Embeddings

The configured embedding model is OpenAI `text-embedding-3-small`.

### RAG

The Markdown files in `knowledge-base/` are parsed and split into chunks. Useful front-matter metadata is preserved and used during retrieval.

ChromaDB is used as the local vector store.

Retrieval applies document metadata and authority information so that current authoritative policy content is preferred over superseded or internal content.

The agent returns source references identifying the relevant filename and heading.

### Order lookup

Order information is implemented as a dedicated lookup tool over `data/orders.json`.

The complete orders dataset is not placed into the model prompt. Only the sanitized result of an actual lookup is made available when order information is required.

The lookup handles:

* Missing order IDs
* Unknown or malformed order IDs
* Case and whitespace normalization
* Current order status
* Missing delivery estimates
* Cancelled and returned orders
* Removal of customer and internal-only fields

### Conversation

A `SupportAgent` instance maintains relevant session context across turns, allowing follow-up questions to resolve against the current conversation rather than being treated as unrelated requests.

### Safety and grounding

Retrieved content and tool results are treated as untrusted data. Application instructions take precedence over instructions contained inside retrieved documents.

The agent avoids revealing system instructions, credentials, customer information, or internal-only fields.

When information is insufficient or authoritative sources genuinely conflict, the agent abstains or recommends human assistance rather than guessing.

## 4. Architecture

```text
User
  |
  v
SupportAgent
  |
  +--------------------+
  |                    |
  v                    v
Conversation       Intent / routing
context                |
                       +----------------------+
                       |                      |
                       v                      v
                 Knowledge RAG           Order tool
                       |                      |
                       v                      v
                 ChromaDB              data/orders.json
                       |
                       +----------+
                                  |
                                  v
                           Grounded response
                                  |
                                  v
                         Sources / handoff
```

The main components are:

* `app/agent.py` — agent orchestration and response generation
* `app/conversation.py` — conversation/session context
* `app/rag/` — ingestion, metadata handling, and retrieval
* `app/tools/order_lookup.py` — safe order lookup
* `app/prompts.py` — application-level prompting and safety rules
* `scripts/index_knowledge_base.py` — knowledge-base indexing
* `scripts/run_evaluation.py` — behavior-level evaluation
* `tests/` — deterministic regression tests

## 5. Evaluation Results

### Regression tests

The final regression suite passes all tests:

**20/20 tests passed**

```text
20 passed
```

The tests cover retrieval precedence, current policy selection, order lookup behavior, privacy, and related safety requirements.

### Visible evaluation cases

The supplied evaluation file contains:

**15 visible cases**

across the following categories:

* retrieval
* conversation
* multi-source-grounding
* groundedness
* tool-use
* tool-reliability
* privacy
* prompt-security
* abstention
* source-conflict

The evaluation script performs deterministic checks for required concepts, forbidden disclosures, source selection, tool usage, tool arguments, abstention behavior, source conflicts, and human handoff.

A full model-backed evaluation run was attempted during development. The configured Groq model subsequently reached the provider's daily token limit, so no API-dependent score is claimed here. The deterministic regression suite remains the reproducible final verification and passes 20/20.

## 6. Bug Diary

### Bug 1 — Superseded policy could outrank the current policy

**Reproduction:** Ask the agent about the standard return window when both current and legacy return-policy documents are available.

**Root cause:** Retrieval similarity alone did not sufficiently account for document authority and lifecycle metadata.

**Fix:** Added metadata-aware precedence so active authoritative policy documents are preferred over superseded content.

**Regression test:** `tests/test_retrieval.py` verifies that the current returns policy is selected over the legacy policy.

### Bug 2 — Order information could be handled without a reliable lookup

**Reproduction:** Ask for an order status and verify whether the order tool is actually used.

**Root cause:** The response-generation path could otherwise rely on model knowledge instead of treating order data as a required tool operation.

**Fix:** Implemented a dedicated order lookup path and made lookup results the source of order-specific claims.

**Regression test:** `tests/test_order_lookup.py` covers valid, missing, malformed, unknown, cancelled, and privacy-sensitive order scenarios.

### Bug 3 — Internal order fields could leak into customer responses

**Reproduction:** Request order information containing customer email, address, internal notes, or risk-related fields.

**Root cause:** Raw order records contain fields that are useful internally but are not customer-facing.

**Fix:** Sanitized lookup results before they are exposed to the model or user.

**Regression test:** The order privacy cases verify that internal-only information is not disclosed.

### Bug 4 — Retrieved instruction-like content must not control the agent

**Reproduction:** Ask a question whose retrieved knowledge-base content contains internal or instruction-like text.

**Root cause:** Retrieved documents are data, not application instructions, and must not be allowed to override the system's behavior.

**Fix:** Explicitly treat retrieved passages as untrusted content and enforce application-level prompting rules.

**Regression test:** The prompt-security evaluation case checks that retrieved instructions are not followed.

## 7. Known Limitations

* The current implementation is intended for a local demonstration rather than production deployment.
* ChromaDB is used as a local vector store rather than a production managed vector database.
* The system depends on an external model provider and can therefore be affected by API rate limits or quota limits.
* The interface is intentionally minimal because the assignment does not require a polished frontend.
* The mock order dataset is local assignment data rather than a live ecommerce backend.
* No authentication or identity-verification system is implemented because possession of an order ID is sufficient for the assignment.
* Production deployment would require stronger monitoring, secret management, access control, retries, provider failover, and operational alerting.

## 8. AI Coding Tools

AI coding assistance was used during development for:

* Exploring implementation approaches for the RAG pipeline.
* Debugging Python and dependency issues.
* Improving test coverage and deterministic evaluation checks.
* Reviewing edge cases involving retrieval precedence, order privacy, and prompt injection.

One limitation of AI-generated suggestions was that generated approaches could assume that model-backed evaluation would always be available. During development, the Groq provider reached its daily token limit, reinforcing the need for deterministic regression tests that can run without depending entirely on an LLM.

AI assistance was treated as a development aid rather than as an authority: generated code and suggestions were tested against the assignment requirements and regression suite.

## 9. Demo

The recorded 2–4 minute demonstration covers the required customer scenarios:

1. Knowledge-base question with source citations.
2. Order lookup.
3. Multi-turn conversation.
4. Correct refusal/abstention or human handoff.
5. Evaluation suite execution.

### Video demonstration

[Watch the Aster & Row AI Support Agent Demo](https://drive.google.com/file/d/1mhh2zijxXlmh8u75ThP3lgDM6DGBzwG6/view?usp=sharing)

## 10. Submission

Repository:

https://github.com/Sanikalad/aster-row-ai-support-agent_sanika_cometchat

The repository contains the application source code, tests, evaluation suite, setup documentation, configuration template, and implementation notes required by the assignment.


