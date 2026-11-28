# Working on MakeWise

Read [the product guide](docs/PRODUCT_GUIDE.md) first. It defines the buyer and workshop journeys, shared terms, data visibility and acceptance cases. Use [the phase checklist](docs/PHASE_TASKS.md) to select the current role's work and [Dev plan flow](docs/DEV_PLAN_FLOW.md) for branch ownership. The submitted proposal is in docs/Proposal.docx.

Build each feature through its normal entry point. Start a buyer at the catalogue or idea prompt. A buyer reviews evidence and chooses a workshop before sending an information or quotation request. A maker receives only enquiries addressed to their workshop. Keep the buyer's sent view and maker's inbox consistent using the same enquiry ID.

A owns web, API, schemas and migrations. B owns discovery, catalogue seed content and evidence. C owns feasibility and evaluation. Agree field changes with A before editing shared files. Every feature PR should describe which journey it completes, its test case, and whether it uses local fixtures or authenticated persistence.

The current browser-local preview is a working interaction reference. The integrated MVP must pass the two-account handoff tests in the product guide. Use the sample production assessment to verify the two-agent contracts.
