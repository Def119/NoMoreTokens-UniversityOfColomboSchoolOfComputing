# MakeWise proposed workflow

**Proposed domain: Manufacturing and logistics.** Manufacturing sourcing and feasibility are the initial focus, with logistics planned as an extension.

This is the planned product workflow for the proposal stage. It describes how the two agents would work together; it is not an implemented service.

## From request to buyer decision

1. **The user starts with an idea or need.** Accept a clear order, a custom commission, a reference, or an uncertain idea. Ask about intended use, style, budget, quantity, location, and timing. Help the user shape a brief without requiring them to know the right craft or process. Matching is triggered by this need and uses capabilities shared by local makers.
2. **The Discovery and Evidence Agent finds candidates.** Read maker profiles, skills, relevant portfolio pieces, indicative quotes, and available reliability information. Link each suggestion to work that supports the requested style or capability. Past work supports a suggestion; it does not prove a new design is already feasible. Filter known failures of mandatory requirements and label missing evidence.
3. **The discovery agent proposes a shortlist.** Rank eligible suppliers using the criteria in [PROJECT_DETAILS.md](PROJECT_DETAILS.md). Explain the reasons and uncertainties. Where a new product needs complementary skills, suggest a collaboration between suitable makers for the buyer to explore.
4. **The Production Feasibility Agent checks the plan.** Check whether reported capacity and lead time can meet the requested quantity and deadline. Do not treat unknown capacity or an unconfirmed quote as a guarantee.
5. **The agents resolve problems.** The feasibility agent can reject a suggestion and ask for another supplier or revised timing. It may suggest splitting the quantity between up to two compatible suppliers when the work can be divided without losing the required quality or consistency. The discovery agent rechecks quality, compatibility, and total indicative cost.
6. **The system reports the outcome.** Show an explained shortlist and a feasible, infeasible, or needs-confirmation result. Keep the evidence, agent messages, conflicts, revisions, and final checks. If no valid plan is found, explain which requirement needs to change or be confirmed.
7. **The buyer reviews the options.** The buyer chooses whether to request quotations, accept a proposed split, revise the request, or stop. Quotation requests and approval are simulated in the first prototype.
8. **People confirm real order terms.** For any later real-world use, suppliers and buyers would confirm prices, capacity, quality expectations, and deadlines before committing. Agents do not enter contracts or make payments.

## Examples

A cafe owner says they want something unique for a wall but do not know what to commission. After clarifying style, wall dimensions, budget, and timing, MakeWise could suggest a wooden display with painted artwork and show relevant portfolios from a woodworker and a painter. The buyer and makers would refine the concept and confirm design, cost, materials, responsibilities, and timing. This is an illustrative product idea, not a completed commission.

A buyer requests 200 custom cloth bags within 14 days. The discovery agent prefers Workshop X based on fit, evidence, and indicative price. The feasibility agent finds that X reports capacity for only 120 bags before the deadline and proposes Workshop Y for the remaining 80.

The discovery agent then checks that the combined plan meets the buyer's quality and budget requirements. If it does, the buyer sees the proposed split and any information still needing confirmation. If it does not, the agents seek another option or explain why the request cannot currently be met. This example is illustrative.

Other requests could include custom clothing, cut wooden display stands, a sculpture, handmade event ornaments, painted gifts, or a cafe mural. The same workflow would first check the relevant craft, materials, dimensions, and finish. Capacity checks would use the units suited to the request, such as items per week or available days for a commission. A mural would also require site access and wall details.

## Roles of AI and ordinary code

Language models would interpret buyer requests and explain recommendations. Ordinary code would calculate scores and enforce quantity, budget, and deadline constraints. Missing evidence must stay visible throughout the process.

A Logistics Agent for delivery planning is a possible later extension and is outside the first prototype.
