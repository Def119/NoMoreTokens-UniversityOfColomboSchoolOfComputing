# MakeWise MVP product guide

Start here when implementing a feature. The product is a two-sided web application. A buyer may already know the product they need or only have an idea. A maker is a local worker, craftsperson or small business. Every recommendation leads to a real catalogue profile and specific portfolio evidence. A buyer decides when to contact a maker.

## Screens and transitions

| Entry | What the user sees and does | Required outcome |
| --- | --- | --- |
| Buyer catalogue | Search workshops, crafts, products and completed projects. Filter by work type. Open the maker's public profile. | Show relevant work, including a helpful empty state. A product is something offered. A project demonstrates past work. |
| Custom requirement | Enter an idea, then clarify materials, quantity, budget or deadline when relevant. Keep the original brief while viewing suggestions. | Show candidates with supporting work IDs, uncertainty and feasibility. If evidence is weak, ask for detail. |
| Maker profile | Read the maker's skills, capabilities, products and project showcase. Choose reference work if relevant. | Start an enquiry addressed to this maker. Prefill the idea. Give the buyer a choice of information or quotation and an explicit send action. |
| My enquiries | See the recipient, request type, submitted idea, reference work, status and reply. | A buyer can revisit their own request after signing in again. A recommendation alone creates no enquiry. |
| Workshop profile | Signed-in maker edits workshop name, skills and services. | Saved public details appear in the buyer catalogue. |
| Products and projects | The maker publishes a titled product or completed project with a description of the work. | Published items have stable IDs usable by discovery and enquiry forms. Text samples suffice for the deadline. Image upload is a stretch goal. |
| Client requests | Maker opens their inbox, sees sender, brief, type, reference and submission time, then replies with information or an indicative quotation. | The reply appears in the buyer's sent view. A second workshop cannot read or reply to the request. |

## Current foundation and integration target

The hash routes are #browse, #maker/{makerId}, #sent, #worker/profile, #worker/showcase and #worker/inbox. The fixture assessment remains accessible at #sample. Today's starter uses a synthetic catalogue, server-side skill interpretation, a workshop selector and browser-local storage. The selector lets a developer rehearse both sides in one browser. Use synthetic input there. Production acceptance requires two Firebase sessions against Neon, with the API selecting the workshop from the verified UID. The browser's data and selector convey no authority. Preserve the screens while replacing the local data functions.

## Discovery contract

POST /api/v1/discovery/skills accepts the buyer idea and current preview catalogue. Interpret the idea into tasks first. Extract skills from workshop declarations and product/project descriptions, retaining source IDs and supporting text. Return workshops grouped by required skill, evidence, uncovered tasks and clarification questions. A steel, wood and epoxy sculpture should expose three skill needs. A portfolio-only resin caster can qualify for the casting task. Keep capacity, price and collaboration feasibility for the subsequent feasibility check. In the preview tags are derived on demand from current text. For the Neon-backed catalogue, B should index tags on publish/edit and invalidate stale evidence. A should source catalogue records on the server before deployment.

The default MODEL_PROVIDER=fixture uses a small deterministic vocabulary offline. For live natural-language interpretation set MODEL_PROVIDER=gemini, MODEL_ID and GEMINI_API_KEY in the server environment and restart FastAPI. Use synthetic briefs for the local preview.

## Shared data and planned API

A owns the /api/v1 namespace and additive migrations. Map existing portfolio_items to showcase records with id, maker_id, kind (product or project), title and description. Extend the maker's public fields with display name, craft, locality and services. Keep capabilities, evidence IDs and catalogue identity consistent across search, discovery and assessment. A buyer brief or recommendation run can yield several independently addressed enquiries.

| Endpoint to implement | Contract and access |
| --- | --- |
| GET /makers and GET /makers/{id} | Public catalogue and published work. Query by text and work type. Exclude private contact/request data. |
| POST /requests and POST /requests/{id}/refine | Authenticated buyer supplies idea and requirements. Return questions or candidates, evidence and assessment using the shared agent contracts. Scope refinements to the owner. |
| PATCH /makers/me and POST /makers/me/works | Authenticated maker edits their own public profile or creates a showcase item. Derive maker ID on the server. |
| POST /enquiries | Buyer sends makerId, kind, idea and optional workId/requestId. Server checks referenced work belongs to recipient and request belongs to sender. Store UID, recipient, original brief snapshot, stable ID and timestamp. |
| GET /me/enquiries | Buyer sees sent items. Maker sees items addressed to their mapped maker ID. Return status, role-appropriate sender/recipient identity and reply. |
| POST /enquiries/{id}/reply | Recipient submits reply text. For a quotation it may include indicative LKR price, terms and timing. Persist reply and move sent to replied in one transaction. |

Prefixes in this table are relative to /api/v1. Simulation ends at enquiry, reply or buyer decision. Pricing and capacity require confirmation. A seeded portfolio can support a collaboration or a batch split as specified in [Workflow.md](Workflow.md).

## Handoff tests for the integrated MVP

1. Maker publishes a new project. A separate buyer account finds it via search and opens its owner. Empty and no-match searches behave sensibly.
2. Buyer describes a café wall, refines the brief and sees the relevant woodwork and painting samples. Opening a profile preserves the idea. Viewing suggestions leaves both inboxes empty.
3. Buyer asks one workshop for information and another for a quotation. Each sees only its own enquiry, original brief and reference. A reply survives refresh and appears in the correct buyer's sent view.
4. Attempt a cross-maker reply and cross-buyer read by ID. The API rejects both. Provider failure leaves manual browsing and direct enquiries available.
5. Retain the bag split, infeasible deadline and missing-capacity cases for agent evaluation. Report simulated results and actual test coverage.
