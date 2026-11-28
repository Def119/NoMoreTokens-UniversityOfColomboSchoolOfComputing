# MakeWise web prototype architecture

Read the [MVP product guide](PRODUCT_GUIDE.md) for screen behavior, buyer-to-workshop enquiries, API contracts and acceptance cases.

A buyer can describe an unfamiliar custom job in everyday language. MakeWise should show which local makers have done relevant work, what they could make together, and what the buyer still needs to confirm. The prototype serves one Sri Lankan locality. See the [submitted proposal](Proposal.docx), [matching criteria](PROJECT_DETAILS.md) and [buyer workflow](Workflow.md).

## Stack and responsibilities

| Component | Technology | Use in the prototype |
| --- | --- | --- |
| Web client | React, TypeScript, Vite | Buyer brief, clarification, portfolio shortlist, trace and simulated approval. Makers maintain profiles and showcases, receive client enquiries and reply. |
| HTTP API and orchestration | Python, FastAPI, Pydantic, Uvicorn | Validate inputs, enforce ownership, call the two agents and return one versioned result. Keep the existing project/main.py as the entry point. |
| Identity | Firebase Authentication, web SDK and Python Admin SDK | Email/password sign-in for two demo accounts. The API verifies the ID token and reads the role associated with its UID. [Firebase verification guide](https://firebase.google.com/docs/auth/admin/verify-id-tokens) |
| Persistence | Neon PostgreSQL and psycopg | Store accounts, maker capabilities, portfolio evidence, requests, decisions and traces. Use Neon's pooled connection URL with TLS on the server. [Connection guide](https://neon.com/docs/connect/connect-from-any-app) |
| Language model | One server-side Gemini API adapter initially | Interpret a brief and explain matches using supplied evidence IDs. Choose an available model using configuration. The same adapter interface can support OpenAI later. [Gemini models](https://ai.google.dev/gemini-api/docs/models) · [OpenAI Responses API](https://platform.openai.com/docs/api-reference/responses/create) |
| Development and evaluation | ChatGPT or Antigravity for coding, pytest for domain checks, npm for the web build | Developers may choose Carbon or Hydrogen in their coding tool where available. Each runtime deployment needs its own API configuration. Use labelled fixture responses for offline development. |

## Request path

1. The buyer signs in and submits an idea. The API derives the buyer UID from the verified token. The discovery agent requests missing details such as quantity, wall dimensions or deadline.
2. Developer B's discovery module reads the catalogue, filters known mandatory mismatches, ranks eligible makers using the proposal weights, and cites portfolio IDs for every candidate. Unknown facts stay explicit. A small exposure adjustment applies only to eligible makers.
3. Developer C's feasibility module checks quantity, unit, availability, timing and cost in code. A divisible batch may use at most two compatible workshops. A collaboration assigns distinct skills to a shared product, such as woodworking and painting. Check both makers' availability and the sequence of the work.
4. Developer A's orchestrator passes any rejection or evidence gap back to discovery for one revision, then runs the final checks. Persist the evidence, reason for revision and result. An unresolved critical fact yields `needs_confirmation`. Surface a provider timeout or malformed output as an unavailable result or a clearly labelled fixture replay in local demo mode.
5. The buyer can simulate a quote request or approve their own plan. Display this as a simulation. Buyers choose a recipient and explicitly send an enquiry. Makers update their profiles and showcases, receive those enquiries and reply.

## Contracts to freeze by hour 2

The [sample exchange](../project/contracts/example.json) is synthetic and runs without credentials. A owns the schema and HTTP surface. B and C implement independent Python functions. Pass data through these boundaries so neither agent imports the other.

| Boundary | Input | Output |
| --- | --- | --- |
| B · discover(brief, catalogue, feedback) | Requirements, maker records, optional revision note | Clarifying questions or candidates with maker ID, supporting evidence IDs, reason and missing facts |
| C · assess(brief, candidates, catalogue) | Same brief and maker snapshot plus B's candidates | Status, plan type, assignments, indicative total, reasons and gaps |
| A · POST /api/v1/requests | Authenticated buyer, idea and known requirements | Request ID, questions or result with candidates, assessment and ordered decision trace |
| A · POST /api/v1/requests/{id}/refine | Owner, answers to questions | Updated brief and rerun result |
| A · POST /api/v1/requests/{id}/decision | Owner, simulated quote or approval | Stored decision tied to that request |
| A · GET /api/v1/makers/me | Authenticated maker | Only the profile linked to the verified UID |

Use integer LKR for the pilot, explicit quantity units and days from request time. Missing values use JSON null. Status values are `feasible`, `infeasible`, `needs_confirmation`. Plan types are `single`, `split`, `collaboration`. Unknown data must never be invented to pass a check.

## Data and access

A owns SQL migrations and connection setup. Start with accounts (Firebase UID, role), makers (ID, optional owner UID, capability fields), portfolio_items (ID, maker ID, sample description), requests (ID, buyer UID, brief), and runs (request ID, result, trace, simulated decision). JSONB can hold the brief and result during the sprint. B owns synthetic seed content with stable IDs. C owns evaluation inputs and expected outcomes. Record indicative prices and capacity with their unit and time window.

Preassign buyer and maker roles on the server. Check role and ownership on each protected route. Include wrong-role, expired/missing-token and cross-buyer tests. Keep the Neon URL, model keys and Firebase Admin credentials on the server. Offline replay uses synthetic local data only. Shared or hosted environments require verified identity to read private requests or write decisions.
