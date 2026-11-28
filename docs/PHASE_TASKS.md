# Phase checklist for three developers

Read the [MVP product guide](PRODUCT_GUIDE.md) for screen behavior, buyer-to-workshop enquiries, API contracts and acceptance cases.

Times are elapsed hours from kickoff. Check a task when its result is available to the next person. Folder ownership and PR instructions are in [Dev plan flow](DEV_PLAN_FLOW.md).

| Phase | A · Web and integration | B · Discovery and evidence | C · Feasibility and evaluation |
| --- | --- | --- | --- |
| 0–2 | [ ] Scaffold React/Vite and FastAPI. Own manifests, lockfiles, schemas and local startup. Create Firebase test accounts, Neon schema and server-side roles. Serve the fixture. | [ ] Review the candidate and evidence fields. Draft the cafe and textile catalogue entries with stable IDs. Check model access. | [ ] Review the brief and assessment fields. Specify expected split, collaboration and unknown outcomes. |
| 2–7 | [ ] Wire the catalogue, brief and result screens, editable workshop profile, showcases and inbox to the planned API. Verify Firebase token and roles. Smoke-test a Neon read/write. | [ ] Implement discovery, mandatory filters, weighted scoring and evidence lookup. Return clarification questions for a vague brief. Add synthetic profiles and unit tests. | [ ] Implement deterministic checks, total cost and allocations. Test 120 + 80, incompatible materials, impossible deadline, missing price and missing capacity. Build comparison runner. |
| 7–11 | [ ] Connect discovery and assessment. Bound revisions to one retry. Save trace, decision, recipient-specific enquiries and replies. Enforce ownership. Test buyer and maker accounts. | [ ] Connect one chosen provider behind the adapter, validate output and evidence IDs. Recheck quality and cost when a split is proposed. | [ ] Return revision reasons and final statuses. Add complementary craft tasks and timing checks. Supply rule baseline and expected results. |
| 11–14 | [ ] Verify catalogue → custom brief → maker → enquiry → inbox → reply with two accounts. Show simulated approval and outcome counts. Run three browser journeys. Freeze the demo commit. | [ ] Reach 12–15 labelled profiles if time permits. Check every visible portfolio citation and mark missing facts. | [ ] Exercise both compatible and rejected plans on the merged build. Freeze catalogue and evaluation inputs. |
| 14–18 | [ ] Verify fresh checkout and startup, record demo and update submission README. Own release fixes. | [ ] Run single-agent baseline on the same inputs, manually review portfolio relevance, report model usage. | [ ] Run all three approaches on the common set, target 20–30 requests. Report metrics and actual coverage. Verify figures against recorded runs. |

### Role A implementation status

- **Phase 0–2 (code ready; live cloud credentials pending):** React/Vite, FastAPI, manifests, lockfiles, additive SQL migrations ([002_marketplace.sql](../project/db/002_marketplace.sql)), seed SQL ([seed_catalogue.sql](../project/db/seed_catalogue.sql)), server-side role resolution, and fixture serving are implemented and verified locally. Live Firebase test account creation and Neon schema execution via `project/db/migrate.py` await `.env` and `project/web/.env.local` credentials.
- **Phase 2–7 (code ready; live Neon/Firebase check pending):** Catalogue, brief/result screens, editable workshop profile, showcase publishing, buyer enquiries, and maker inbox/reply are wired to `/api/v1/*` and verified with `pytest` (`MemoryStore`) and `vite build`. Live Firebase token verification and Neon read/write smoke test await credentials.
- **Phase 7–11 (orchestration & ownership ready):** `project/api/agent_runner.py` bridges `project.discovery` and `project.feasibility` (with contract-compatible local fallback until B/C merge their functions), bounds revisions to one retry, saves traces, decisions, enquiries, and replies, and passes cross-buyer/cross-maker/role-boundary tests.

## Acceptance scenarios

- **Custom commission.** A cafe owner has an idea for a wall. Ask about dimensions, budget and style. Show the relevant woodwork and painting samples and both makers' contributions. Keep the plan pending until required details are known.
- **Divisible order.** For 200 compatible cloth bags due in 14 days, show why the first workshop can make 120, why a second can make 80, and how total price and timing fit. The buyer decides whether to request a quote.
- **Unavailable answer.** An impossible deadline yields infeasible. Missing critical capacity yields needs confirmation. A missing review stays unknown. None of these cases should create a fabricated quote, certification or commitment.
- **Access.** A buyer can reopen their own decision after refresh. A different buyer cannot read or approve it. A maker cannot approve buyer requests.
