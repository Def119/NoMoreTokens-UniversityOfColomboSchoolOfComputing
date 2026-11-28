# Start the foundation

Read the [MVP product guide](PRODUCT_GUIDE.md) for screen behavior, buyer-to-workshop enquiries, API contracts and acceptance cases.

Use Python 3.11 or later and Node 22.12 or later. Run these commands from the repository root in two PowerShell terminals. The sample works with built-in local defaults.

**API**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r project/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn project.main:app --port 8000
```

**Browser**

```powershell
npm.cmd --prefix project/web ci
npm.cmd --prefix project/web run dev
```

Open http://localhost:5173. Browse the catalogue, describe a custom idea, open a workshop and send an enquiry. Switch to Workshop workspace, select the recipient and open Client requests. Reply, then open My enquiries. The Example production assessment link still loads the synthetic bag split from GET /api/v1/example. Inspect the API and response schema at http://localhost:8000/docs. For macOS or Linux use python3, .venv/bin/python and npm.

## Parallel handoff

If port 5173 is busy, set WEB_ORIGIN=http://localhost:5193 in the root .env and restart the API. Start Vite with `npm.cmd --prefix project/web run dev -- --port 5193`. If port 8000 is busy, set VITE_API_BASE_URL=http://localhost:8193 in project/web/.env.local, restart Vite and pass `--port 8193` to Uvicorn.

For the later persistence check, A can run [001_foundation.sql](../project/db/001_foundation.sql) once in a new development database. After creating the two Firebase demo accounts, insert their actual UIDs into accounts with roles buyer and maker respectively. Keep real credentials outside Git. Cloud connectivity and seeded user ownership require a live check during integration.

The leader shares the foundation commit once ready. Each developer branches from that same commit. A owns the HTTP API, web client and integration. B implements the Discover signature in project/discovery. C implements Assess in project/feasibility. Both signatures and the input/output types live in [models.py](../project/contracts/models.py). Use the same [example](../project/contracts/example.json) in independent tests.

B can load the fixture with SamplePlan.model_validate_json, pass its brief and catalogue to discover, and return DiscoveryResult with questions or candidates. C can pass its brief, candidates and catalogue to assess and compare the result with its assessment. A connects the modules after their contract-compatible PRs merge. Coordinate field changes through A.

The foundation serves public synthetic data locally. The signed-in request journey, persistent decisions and live model calls are integration work. The leader can provision Firebase demo accounts, Neon credentials and a model key in parallel using [Dev plan flow](DEV_PLAN_FLOW.md). Use .env.example and project/web/.env.example for local configuration. Share credentials through your team's secret store.
