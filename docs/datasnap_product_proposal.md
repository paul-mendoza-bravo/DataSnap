# DataSnap Product Proposal

## Positioning

DataSnap can become an AI automation workspace for teams that still move data
manually between Slack, forms, CRMs, PDFs, spreadsheets, internal portals, and
third-party web applications.

The product should not be positioned as a fully autonomous bot. A stronger and
more credible position is:

> DataSnap automates repetitive data intake, knowledge retrieval, form filling,
> and status reporting while keeping people in control of sensitive decisions.

This mirrors the best idea from OnSwitch OS: automate the friction, not the
judgment.

## What DataSnap Can Do

The current DataSnap core already proves the most important automation layer:

- Parse arbitrary structured records into a usable profile.
- Scan web forms and detect inputs, selects, textareas, labels, placeholders,
  ids, names, aria labels, and page sections.
- Map detected fields to profile values using confidence scoring.
- Fill supported fields with Playwright.
- Flag uncertain mappings for human review instead of guessing blindly.

From OnSwitch OS, DataSnap can add the product layer around that core:

- Guided onboarding for first-time setup.
- Source connectors such as Slack, pasted JSON, uploaded files, APIs, and
  future CRM integrations.
- A private knowledge base backed by embeddings and a vector database.
- Bring-your-own vector database settings for Qdrant, Pinecone, Weaviate, or
  a local development store.
- Slack OAuth connection where the user signs in once, selects allowed
  channels, and grants only the scopes DataSnap needs.
- RAG answers grounded in the user's uploaded documents and connected sources.
- PII redaction before content is sent to an LLM.
- Human-in-the-loop gates for ambiguous fields, permissions, CAPTCHA, payments,
  identity checks, and sensitive actions.
- Workflow status tracking with audit logs.
- Copy-ready messages for Slack, email, or internal notes.

## Proposed First-Time Setup Flow

The first screen should feel like a polished setup wizard rather than a raw
developer dashboard. The flow should be divided into three clear parts:

1. Data Sources

   The user chooses where DataSnap should extract information from. The first
   version can support pasted JSON, file upload, API/webhook intake, and Slack.
   Slack should be presented as an optional connector that requires sign-in and
   channel selection.

2. Knowledge Base

   The user chooses where embeddings should be stored and how retrieval should
   behave. The default can be Qdrant Cloud, with future options for Pinecone,
   Weaviate, or local development storage. The UI should make it clear that
   sensitive data is redacted before any LLM call.

3. Automation Rules

   The user decides what DataSnap is allowed to do automatically and what must
   always require review. Recommended defaults:

   - Auto-fill high-confidence fields.
   - Ask before filling sensitive values.
   - Ask before posting to Slack.
   - Ask before submitting final forms.
   - Keep an audit trail of every action.

## Slack Privacy Model

Slack should be implemented as a consent-based connector:

- The user clicks Connect Slack.
- The user signs in through Slack OAuth.
- The user selects which workspace and channels DataSnap may access.
- DataSnap stores tokens encrypted.
- DataSnap never scrapes private channels unless explicitly authorized.
- DataSnap shows what it extracted before it becomes usable automation context.
- Posting back to Slack should require confirmation unless the user configures
  a narrow, explicit automation rule.

## Product Promise

DataSnap should promise practical automation, not magic:

> Connect your sources, build a private knowledge base, scan any workflow, and
> let DataSnap help move the right data into the right place with reviewable
> confidence.

That promise is strong because it speaks to actual business pain: manual data
entry, context switching, copy/paste errors, slow operations, and inconsistent
handoffs.

## Suggested Roadmap

Phase 1: Product shell and setup wizard

- First-time onboarding UI.
- Settings schema for source connectors, vector database, and automation rules.
- Local-only demo mode with fake data.

Phase 2: Knowledge and connector foundation

- Document ingestion.
- Embedding pipeline.
- Qdrant adapter.
- Slack OAuth skeleton.
- PII redaction middleware.

Phase 3: Assisted automation workspace

- Form scan and mapping review UI.
- Human-in-the-loop fill actions.
- Audit log.
- Copy-ready summaries and Slack notes.

Phase 4: Production hardening

- Encrypted secrets.
- Role-based access.
- Retry queues.
- Connector health checks.
- Tests around retrieval, redaction, Slack permissions, and autofill safety.

## LinkedIn-Friendly Summary

DataSnap is an AI automation workspace I am building for teams that still move
data manually between Slack, files, internal systems, and web portals.

The product combines source connectors, private knowledge retrieval, web-form
understanding, confidence-based field mapping, and human review. The goal is not
to replace judgment. The goal is to remove repetitive work while keeping people
in control of sensitive actions.

Current foundation: Python, Playwright, Pydantic, FastAPI, field scanning,
field mapping, and browser autofill.

Next product layer: Slack connector, private vector knowledge base, RAG
assistant, setup wizard, audit logs, and safe automation rules.
