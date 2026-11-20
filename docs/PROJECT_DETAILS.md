# MakeWise project details

## Submission

- **Hackathon:** Innodata AICatalyst 2026, University Track.
- **Team:** NoMoreTokens.
- **University:** University of Colombo School of Computing.
- **Repository:** https://github.com/Def119/NoMoreTokens-UniversityOfColomboSchoolOfComputing
- **Stage:** Proposal. All features and evaluation below are planned.
- **Domain:** Manufacturing and logistics. The first prototype focuses on manufacturing sourcing and feasibility; logistics is a planned extension.

## Team members

| Member | GitHub |
| --- | --- |
| Lehan Munasinghe | [Def119](https://github.com/Def119) |
| Hansaja Kithmal Damasara | [Hansaja1119](https://github.com/Hansaja1119) |
| Bavindu Shamen | [bavindu-hive](https://github.com/bavindu-hive) |
| Abdul Raheem | [abdul6996](https://github.com/abdul6996) |

Repository access has been requested for the organizing account, according to the team. Acceptance and reviewer access still need to be confirmed.

## Problem and intended users

A custom idea can stall before anyone tries to make it. People may not know what is possible, where to start, or whether someone nearby has the skills to meet an unusual requirement. Searching for an existing product may miss makers whose skills could produce something new. Meanwhile, capable workshops and artists can remain hard to discover. Buyers need a way to connect their requirements with demonstrated skills, then confirm quality, price, capacity, and timing.

MakeWise would support people with clear specifications as well as those who are unsure how to describe or realise a custom idea. Small manufacturers, craftspeople, and artists would gain opportunities based on relevant evidence of their capabilities.

## Proposed solution

MakeWise would begin with a user’s idea or need and the capabilities shared by local makers. The user may have a complete product specification, want custom work, or be unsure what to ask for. The system would help clarify intended use, style, budget, quantity, materials, location, and timing.

Suggestions would draw on makers’ skills and relevant portfolio pieces. Each recommendation would explain which work supports the proposed style or capability and identify missing information. Portfolio evidence supports a recommendation; it does not certify quality or prove that an unmade design is feasible.

Where suitable, makers with complementary skills could help develop a new product. For example, a woodworker and a painter could explore a custom wall display for a cafe owner who is unsure what to commission. This collaboration differs from splitting a quantity across similar suppliers. Both require compatibility checks and agreement from the buyer and makers.

The two agents would propose an explained shortlist and a making plan, then check production feasibility. The buyer and makers would refine the design and confirm real terms before committing. The first prototype would simulate clarification, suggestions, quotation requests, and approval; no real product-development outcome is claimed.

## Why two agents

The **Discovery and Evidence Agent** interprets the request, searches supplier information, and proposes suitable manufacturers. It explains which evidence supports each recommendation and which information is missing.

The **Production Feasibility Agent** checks quantity, available capacity, lead time, and compatibility. Splits are considered only when the work can be divided without losing the required quality or consistency. It can reject a recommendation, ask the discovery agent to revise it, or suggest a split between up to two compatible manufacturers.

For example, a workshop may be a strong match for 200 cloth bags but have capacity for only 120 by the deadline. The feasibility agent could propose a second workshop for the remaining 80. The discovery agent must recheck quality and cost before showing the plan to the buyer. This is an illustrative scenario, not a completed order.

Agent messages, disagreements, revisions, evidence, and final constraint checks would be recorded. Language models would interpret requests and explain results; ordinary code would calculate scores and check numerical constraints.

## Matching rules

Check mandatory requirements before ranking: product and process compatibility, materials, quality specifications, minimum order quantity, location restrictions, and known deadline constraints. A known failure makes a supplier ineligible. Missing information stays marked as unknown and must not become a claim of confirmed feasibility.

Initial scoring weights from the proposal are listed below. They are design choices to test and adjust, not validated results.

| Criterion | Initial weight | Evidence or check |
| --- | ---: | --- |
| Workmanship and fit | 30% | Relevant work samples, processes, and buyer specifications |
| Affordability | 20% | Supplier-provided indicative quote against budget and quantity |
| Reputation and reliability | 15% | Confirmed order feedback and on-time history, with review count and recency |
| Capacity and lead time | 20% | Reported production quantity and time available before the deadline |
| Local accessibility | 10% | Proximity or pickup burden within buyer constraints |
| Opportunity balance | 5% | A bounded boost for qualified suppliers with fewer relevant exposures |

Missing reputation data is not automatically poor reputation. The opportunity adjustment must never override mandatory requirements. Portfolio samples do not certify quality, and the system must not invent prices, capacity, reviews, or certifications.

## Planned first prototype

The original proposal targets a two-week prototype with:

- A small local sample of makers from the categories below. The intended service covers multiple categories; the exact prototype mix will be selected before development.
- Around 12–15 clearly labelled pilot or synthetic supplier profiles and 20–30 test requests.
- Buyer request entry, a supplier catalogue with work samples, and an explained shortlist.
- Two agents with visible decision records and feasible, infeasible, or needs-confirmation outcomes.
- A simple suggestion to split an order between up to two compatible suppliers.
- A simulated quotation and approval flow, plus a basic dashboard for supplier exposure and matching results.

Live contracts, payments, certified quality inspections, real-time stock, courier booking, and live map integrations are outside this first prototype. Logistics planning may be explored later.

## Example maker categories and requests

These are illustrative requests. Budgets, materials, dimensions, finish, location, and deadlines would need to be supplied or confirmed for each one.

| Category | Example buyer request | What needs checking |
| --- | --- | --- |
| Clothing and sewing | 30 custom aprons or 200 cloth bags | Fabric, sizes, stitching, print details, quantity, and production time |
| Woodwork and sawing | 20 cut wooden display stands | Wood type, dimensions, cutting accuracy, finish, and workshop capacity |
| Sculpting | A small commissioned sculpture | Material, dimensions, style, work samples, and making time |
| Ornament making | 50 handmade event ornaments | Design, material, consistency, quantity, and completion date |
| Arts and crafts | 25 hand-painted gifts | Medium, design approval, repeatability, and artist availability |
| Wall art and painting | A mural for a cafe wall | Wall area, surface preparation, style, site access, and painter availability |

Capacity must reflect the task. A clothing workshop may report units per week, while an artist may report available days for a commission. Unrelated categories must not be ranked against one another unless both can meet the actual request. These examples describe intended coverage, not an existing supplier network or proven capability.

## Evaluation plan

Run the same 20–30 controlled requests through a simple rule-based baseline, one general-purpose AI agent, and the two-agent workflow. Give each approach the same supplier information. Include capacity shortages, tight deadlines, competing quality and price needs, missing reviews, and suitable workshops with little visibility.

| Measure | What to record |
| --- | --- |
| Qualified match rate | Share of top-three recommendations satisfying mandatory requirements |
| Feasible fulfilment rate | Share of requests with a valid quantity allocation under stated capacity and deadline constraints |
| Affordability and fit | Indicative total cost and requirement fit among feasible options |
| Fair exposure | How often qualified, less-visible workshops appear and whether recommendations concentrate on a few suppliers |
| Agent collaboration | Contradictions found, invalid suggestions corrected, and cases needing human input |
| Response time and cost | Time taken and approximate model inference cost |

A small manual review would check shortlist relevance and work samples. Simulated results would be reported separately from any real business outcomes. No performance improvement, revenue, or job creation is claimed at this stage.

### Possible study with local manufacturers

Subject to availability and willingness to participate, we may invite a small group of local small-scale manufacturers to review sample requests, portfolio-based suggestions, and proposed making plans. We would ask whether the work fits their actual skills, what materials or requirements are missing, whether capacity and timing assumptions are realistic, and whether the suggestions are useful. Feedback would guide revisions and be reported separately from simulated benchmark results. Participation, access to real makers, and improved outcomes are not confirmed at the proposal stage.

## Intended impact

We aim to give capable small manufacturers more relevant opportunities and help buyers choose workable production plans. The initial trial would test this with a small local sample. Wider coverage across these categories and other regions would depend on the findings and access to reliable supplier information.
