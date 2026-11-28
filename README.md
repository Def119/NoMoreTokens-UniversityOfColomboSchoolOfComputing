# MakeWise

Read the [MVP product guide](docs/PRODUCT_GUIDE.md) for screen behavior, buyer-to-workshop enquiries, API contracts and acceptance cases.

**Developer quick start** — [Run the foundation and start parallel work](docs/FOUNDATION_HANDOFF.md).

A person imagines a custom lamp, a wall feature, or an unusual gift. Who could bring it to life? MakeWise would help them discover capable local makers, even if they do not know whether anyone makes that product or which skills it needs. Starting with their requirements, two AI agents would suggest skilled people using relevant portfolios and past work as evidence, then check whether the proposed making plan is feasible.

Submitted by **NoMoreTokens**, **University of Colombo School of Computing**, for the **Innodata AICatalyst 2026 University Track**.

**Proposed domain: Manufacturing and logistics.** The first prototype focuses on manufacturing sourcing and feasibility; logistics is a planned extension.

**Stage — foundation ready.** The browser provides a buyer catalogue and workshop workspace with a local enquiry flow. A separate sample assessment loads from FastAPI. Use the [development plan](docs/DEVELOPMENT_PLAN.md), [architecture and stack](docs/ARCHITECTURE.md), [phase checklist](docs/PHASE_TASKS.md) and [developer workflow](docs/DEV_PLAN_FLOW.md) to build the live workflow.

**Repository:** https://github.com/Def119/NoMoreTokens-UniversityOfColomboSchoolOfComputing

## Team

| Member | GitHub |
| --- | --- |
| Lehan Munasinghe | [Def119](https://github.com/Def119) |
| Hansaja Kithmal Damasara | [Hansaja1119](https://github.com/Hansaja1119) |
| Bavindu Shamen | [bavindu-hive](https://github.com/bavindu-hive) |
| Abdul Raheem | [abdul6996](https://github.com/abdul6996) |

## Proposal documents

- [Project proposal](docs/Proposal.docx) — a plain-language explanation of the problem, solution, scope, and evaluation.
- [Proposed workflow](docs/Workflow.md) — how a buyer request moves through the two agents and human approval.
- [Project details](docs/PROJECT_DETAILS.md) — scope, matching criteria, and evaluation measures.

## The idea

Matching begins with a user’s idea or request and the capabilities shared by local makers. Users can start with a clear specification, a reference, or an uncertain idea. MakeWise would help shape the brief and suggest skilled people based on relevant portfolio evidence. Complementary makers could collaborate on a new product; the buyer and makers would agree on the design and confirm feasibility.

For example, a cafe owner unsure what to put on a wall could explore a custom wooden display with painted artwork, supported by the suggested makers’ woodwork and painting portfolios. These would be proposed directions, not proof that a new design has already been made.

A buyer could ask for a sculpture with a steel frame, carved wood and translucent epoxy. Discovery breaks the idea into metal fabrication, woodworking and resin casting. It groups local makers under each task and cites either a listed skill or a specific product or project description. The buyer can open each workshop with the original idea intact. Missing skills stay visible for clarification.

A buyer might also need 200 custom cloth bags within 14 days. MakeWise would compare suitable workshops using work samples, indicative prices, reliability information, available capacity, and lead time. It would explain its shortlist and flag missing information. If one workshop cannot fulfil the full quantity, it may suggest splitting the order between two compatible workshops, subject to cost, quality, deadline checks, and buyer approval.

The proposed service covers small-scale makers, including clothing and sewing workshops, woodwork, sculpture, ornament making, arts, and wall art or painting. The first prototype would use a small local sample; the initial category mix will be chosen before development. Smaller workshops with little online visibility should have a chance to appear when they meet the buyer's requirements.

## Repository structure

```text
NoMoreTokens-UniversityOfColomboSchoolOfComputing/
├── README.md
├── docs/
│   ├── Proposal.docx
│   ├── Workflow.md
│   └── PROJECT_DETAILS.md
└── project/
    ├── main.py
    └── requirements.txt
```

## Before proposal submission

- [x] Use the repository name `NoMoreTokens-UniversityOfColomboSchoolOfComputing`, following the supplied `team_name-university` pattern.
- [x] Include the repository URL in the proposal.
- [x] Include the proposal, workflow, and project details under `docs/`.
- [x] Repository access requested for the organizing account, as confirmed by the team.
- [ ] Confirm that the access invitation has been accepted.
- [ ] Confirm that the organizing account can open the repository and its proposal documents.
- [ ] Review the proposal and push the final files to GitHub before submitting the repository URL.

The access checks above require confirmation on GitHub. The demo video and working application are deferred for this proposal phase, as scoped by the team.
