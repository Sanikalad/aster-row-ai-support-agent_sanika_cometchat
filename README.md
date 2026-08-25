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


