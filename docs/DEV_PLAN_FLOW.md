# Dev plan flow

Read the [MVP product guide](PRODUCT_GUIDE.md) for screen behavior, buyer-to-workshop enquiries, API contracts and acceptance cases.

Start with the [architecture](ARCHITECTURE.md), [schedule](DEVELOPMENT_PLAN.md), [role checklist](PHASE_TASKS.md) and [shared sample](../project/contracts/example.json).

## Before parallel work

1. Assign A, B and C. A opens the foundation PR on a short-lived branch. B and C review the sample fields and develop their acceptance cases while A wires the scaffold.
2. From the repository root on PowerShell, copy the environment examples once into the appropriate local files. Fill server values only on machines that need live services. Keep the Admin service-account file outside the checkout.
   
   ```powershell
   Copy-Item .env.example .env
   Copy-Item project/web/.env.example project/web/.env.local
   ```

3. A makes the API load the root .env and restricts CORS to the configured web origin. In Firebase enable Email/Password and create demo accounts. Seed their UIDs and roles in Neon. Use the PostgreSQL connection string from the Neon Connect dialog. Configure one API model the account can call. Smoke-test token verification, an owner-scoped database read and one structured model reply.
4. A implements and documents these **phase-one startup targets** from the repo root. Install Python dependencies with `python -m pip install -r project/requirements.txt` in a virtual environment. Start the API with `python -m uvicorn project.main:app --port 8000`. In a second shell run `npm --prefix project/web ci` and `npm --prefix project/web run dev` after the web manifest and lockfile merge. The local marketplace preview and sample assessment are ready for parallel integration.

## Ownership while coding

| Owner | Files they edit | Inputs they may stub |
| --- | --- | --- |
| A | project/web/, project/main.py, project/api/, project/contracts/, project/db/, shared manifests, env examples, README | Candidate and assessment results from the fixture |
| B | project/discovery/ including catalogue, provider adapter and its tests | A's brief and C's revision reason |
| C | project/feasibility/, project/evaluation/ including their tests | B's candidates and a synthetic catalogue snapshot |

Use one feature branch per role per phase. After the foundation merges, start from updated main, for example `git switch main`, `git pull --ff-only`, then `git switch -c p2/discovery`. Give each coding assistant the linked proposal, its assigned row, allowed paths, contract example and acceptance case. Review its diff before committing. Keep credentials and actual customer information out of prompts.

If a task needs a shared dependency, schema field, route or migration, send A the change and affected consumers. A owns that small shared PR. Prefer an optional field with a default and update the fixture plus consumer checks together. Continue role work against the agreed example while waiting. Keep migrations ordered under one owner.

## Merge and handoff

Open a small PR with the phase, files owned, sample input/output, tests run and any fixture or live-service limitations. Pull the latest main into the feature branch before final review. Resolve conflicts with the owner of the affected files. B and C can merge independently once their function contracts pass. A merges API wiring and reruns the three acceptance scenarios on main after both land.

The phase-one gate is a web build, an API fixture response and matching example IDs. Later gates add role unit tests, auth and persistence checks, and a browser run of the merged system. Record the last passing commit at hour 14. Use the final window for reproducible fixes, a clean-checkout run and the demo recording. If an integrated change breaks the demo, revert that PR with a new commit, then repair it on a feature branch.
