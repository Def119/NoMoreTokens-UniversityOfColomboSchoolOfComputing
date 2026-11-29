# MakeWise — System & Functionality Walkthrough Guide

This guide explains **what MakeWise does** and **how anyone can test every feature step-by-step** using everyday language—no programming background required.

---

## 1. What MakeWise Does (In Plain Terms)

Imagine you want something custom made—like *a painted wooden display for a café wall*, *200 cotton tote bags*, or *custom corporate awards*—but you do not know which local workshops have the right machinery, free time on their schedule, or compatible skills.

MakeWise helps **two kinds of people** talk to each other honestly without false promises:

1. **Buyers** type what they want to build in everyday words. MakeWise figures out which craft skills are needed, checks which local workshops have **real proof in their past work**, calculates whether they have **enough time, daily capacity, and open calendar dates**, and lets the buyer request quotes and lock in dates.
2. **Workshops (Makers)** showcase their past work, list their daily production speed and pricing, block busy days on their **Availability Calendar**, and reply directly to buyer enquiries.

### How the "Brains" Behind MakeWise Work (Simple Overview)
1. **Skill Reader (runs when a studio saves a work or profile):** Reads a studio's portfolio once and pulls out verified skills with exact quotes from their description. It also checks **meaning, not just keywords**—for instance, *"painted a wooden cabinet"* proves the studio can **paint**, not that they can do **carpentry**.
2. **Pathway & Match Planner:** Splits complex ideas into stages (for example, *woodwork first, then painting*), removes materials the buyer said they do *not* want (like *"no resin"*), and gives newer qualified workshops a fair chance to appear.
3. **Schedule & Capacity Calculator:** Does real math instead of guessing. It checks batch limits, daily production rates minus already-booked days, full end-to-end timelines across multiple workshops, two-studio splits for large orders, and warns the buyer if an option changes their requested material (like suggesting acrylic instead of brass). If the first group of studios cannot meet the budget or deadline, it automatically retries once to look for backup options.

---

## 2. How to Start MakeWise

Open two terminals in the project folder:

- **Terminal 1 (Starts the backend server):**
  ```powershell
  .\.venv\Scripts\python.exe -m uvicorn project.main:app --reload
  ```
- **Terminal 2 (Starts the website):**
  ```powershell
  cd project\web
  npm run dev
  ```
- Open **`http://localhost:5173`** in your browser.
- Use the **Demo session: Sign in…** dropdown in the top-right corner to switch between ready-made demo accounts (**Demo Buyer**, **Second Buyer**, **Kotte Wood Studio**, **Brush House**, and **Loom Lane**).

---

## 3. Step-by-Step Checklist to Test Every Feature

### Check 1 — Exploring Ideas & Alternative Routes ("No Resin" Rule)
1. Stay on **Explore Studios** and sign in as **Demo Buyer (`buyer@makewise.local`)** from the top-right dropdown.
2. Click the preset chip **`Custom shiny award (pathways)`** (fills in *"I want a custom made shiny award, no resin"* with a 15-day deadline and 50,000 LKR budget).
3. Click **`Explore possible makers`**.
4. **What to look for:**
   - The system shows multiple making routes (for example, metal or wood+metal combinations) instead of forcing one guess.
   - Epoxy/resin workshops are completely excluded because of *"no resin"*.
   - Click **`Why / Agent Decision Trace`** to open the side drawer and inspect the exact portfolio items and scores explaining why each studio ranked #1.

### Check 2 — Large Order Splitting Across Two Studios
1. Click the preset chip **`200 bags · 14d (split)`** -> click **`Explore possible makers`**.
2. **What to look for:**
   - Because one sewing studio alone can only finish 120 bags inside 14 days, MakeWise automatically combines two compatible studios (`120 + 80` bags) and shows the combined total price.

### Check 3 — Honest Refusal on Impossible Deadlines
1. Click **`200 bags · 2d (infeasible)`** -> click **`Explore possible makers`**.
2. Or click **`Constraints`** next to the search box to open the constraints pop-up, adjust quantity, deadline, or toggles (`Divisible order`, `Strict material guard`), save, and run again.
3. **What to look for:**
   - MakeWise clearly marks the 2-day deadline as **infeasible** and explains the capacity/time shortfall instead of pretending the order is possible.

### Check 4 — Multi-Workshop Sequence & Refining Details
1. Click **`Café wall commission`** -> click **`Explore possible makers`**.
2. Click **`Refine constraints`**, enter Budget `35000` and Deadline `14`, and save.
3. **What to look for:**
   - MakeWise identifies a **two-stage collaboration** (*Woodwork* followed by *Painting*), checks that the combined sequential timeline fits the deadline, and lists recommended workshops without sending any messages yet.

### Check 5 — Checking a Studio's Calendar & Sending a Quote Request
1. From the suggested workshops, click **Kotte Wood Studio** (or any workshop card).
2. **What to look for:**
   - You see their verified past products/projects, service offerings, and a read-only **Availability & project calendar** showing which days are open vs. booked.
3. Click **`Request quote`** (opens a pop-up modal), optionally pick a showcase item, write your custom dimensions/message, and click **`Send quotation request`**.
4. Open **My Enquiries** in the top bar to confirm your sent request appears with status **sent**.

### Check 6 — Studio Side: Managing Offerings, Calendar Blocks & Replying
1. Click **Sign out** in the top-right corner, then sign in as **Kotte Wood Studio (`wood@makewise.local`)**.
2. Click **Workshop Portal** in the top bar and check each tab:
   - **Profile:** Click **`Edit Studio Profile`** to update bio/details in a pop-up, or add/edit service offerings (daily output rate, min–max lead days, and committed days).
   - **Products & projects:** Click **`Add Portfolio Work`** to add a new past project in a modal—notice how MakeWise automatically extracts verified skill tags and literal supporting quotes.
   - **Calendar:** View scheduled bookings, click any open day (or **`Block Calendar Dates`**) to mark busy/maintenance days in a pop-up.
   - **Client requests:** Find the buyer's quotation request from Check 5, click to reply via the modal with an indicative price, terms, and lead time. *(Note: Switching to **Brush House** shows an empty inbox because workshops only see enquiries addressed to them.)*

### Check 7 — Accepting a Quote & Live Calendar Capacity Deduction
1. Sign out and sign back in as **Demo Buyer (`buyer@makewise.local`)**.
2. Open **My Enquiries** -> see the price and reply from **Kotte Wood Studio**.
3. Click **`Accept Quote & Schedule Dates`**, pick the start and end dates in the pop-up, and confirm.
4. **What to look for:**
   - Switch back to **Kotte Wood Studio -> Workshop Portal -> Calendar** (or check their public profile calendar as a buyer): those scheduled dates now appear blocked/booked on the monthly calendar.
   - Any new buyer request overlapping those dates will have those booked days subtracted from the studio's available capacity.

### Check 8 — Studio Visibility & Fairness Dashboard
1. Click **Outcomes** in the top bar.
2. **What to look for:**
   - Shows request conversion stats and an exposure fairness score across all 14 studios so visibility is not monopolized by a single shop.

### Check 9 — Optional Automated Proof (Terminal Check)
For reviewers who want automated confirmation of all rules, security checks, calendar math, and AI guardrails:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m project.evaluation.runner
```
- All automated tests check buyer/maker privacy, calendar overlap math, sequential deadlines, material guards, and semantic skill matching.
- The evaluation runner prints a clear comparison table against simpler baselines and an ablation table proving the value of each stage.
