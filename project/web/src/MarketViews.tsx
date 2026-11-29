import { useEffect, useState, type FormEvent } from "react";
import {
  addMyMakerWork,
  createEnquiry,
  createRequest,
  decideRequest,
  fetchMaker,
  fetchMakers,
  fetchMyEnquiries,
  fetchMyMakerProfile,
  fetchOutcomes,
  listMyRequests,
  previewPlan,
  refineRequest,
  replyToEnquiry,
  updateMyMakerProfile,
  type AuthMe,
  type BriefInput,
  type EnquiryKind,
  type EnquiryRecord,
  type MakerPublic,
  type OutcomeSummary,
  type PlanPreview,
  type RequestRecord,
  type ShowcaseWork,
  type WorkKind,
} from "./api";

const money = (value: number) => "LKR " + value.toLocaleString("en-US");

function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const data = new FormData(e.currentTarget);
  return (key: string) => String(data.get(key) ?? "").trim();
}

function WorkList({ works }: { works: ShowcaseWork[] }) {
  return (
    <div className="works">
      {works.map((w) => (
        <article key={w.id}>
          <small>
            {w.kind} · {w.id}
          </small>
          <h3>{w.title}</h3>
          <p>{w.description}</p>
        </article>
      ))}
    </div>
  );
}

function EnquiryCard({
  e,
  perspective,
}: {
  e: EnquiryRecord;
  perspective: "buyer" | "maker";
}) {
  return (
    <article className="message">
      <small>
        {e.kind} ·{" "}
        <span className={`pill pill-${e.status}`}>
          {e.status === "replied" ? "Replied" : "Sent"}
        </span>{" "}
        · {new Date(e.created_at).toLocaleString()} · ID: {e.id.slice(0, 8)}
      </small>
      <h3>{perspective === "buyer" ? e.maker_name : e.sender_label}</h3>
      <p>{e.idea}</p>
      {e.work_title && <p>Reference work · {e.work_title}</p>}
      {e.status === "replied" && (
        <div className="reply-box">
          <b>Workshop reply</b>
          <p>{e.reply_text}</p>
          {e.indicative_price_lkr !== null && (
            <p>
              <b>Indicative quotation:</b> {money(e.indicative_price_lkr)}
            </p>
          )}
          {e.timing && (
            <p>
              <b>Timing:</b> {e.timing}
            </p>
          )}
          {e.terms && (
            <p>
              <b>Terms:</b> {e.terms}
            </p>
          )}
        </div>
      )}
    </article>
  );
}

type PlanViewState = {
  id?: string;
  decision?: RequestRecord["decision"];
  updated_at?: string;
} & PlanPreview;

function RequestAssessmentPanel({
  record,
  makers,
  token,
  canPersistBuyer,
  onUpdated,
  onSelectMaker,
}: {
  record: PlanViewState;
  makers: MakerPublic[];
  token: string | null;
  canPersistBuyer: boolean;
  onUpdated: (next: PlanViewState) => void;
  onSelectMaker: () => void;
}) {
  const [notes, setNotes] = useState("");
  const [budget, setBudget] = useState(
    record.brief.budget_lkr ? String(record.brief.budget_lkr) : "",
  );
  const [deadline, setDeadline] = useState(
    record.brief.deadline_days ? String(record.brief.deadline_days) : "",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBudget(record.brief.budget_lkr ? String(record.brief.budget_lkr) : "");
    setDeadline(
      record.brief.deadline_days ? String(record.brief.deadline_days) : "",
    );
  }, [record.id, record.updated_at, record.brief.budget_lkr, record.brief.deadline_days]);

  const assessment = record.result.assessment;

  const handleRefine = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const updatedBrief: BriefInput = {
        ...record.brief,
        idea: notes.trim()
          ? `${record.brief.idea} (${notes.trim()})`
          : record.brief.idea,
        budget_lkr: budget ? Number(budget) : null,
        deadline_days: deadline ? Number(deadline) : null,
      };
      if (canPersistBuyer && token && record.id) {
        const updated = await refineRequest(token, record.id, {
          extra_notes: notes,
          brief_updates: {
            ...record.brief,
            budget_lkr: budget ? Number(budget) : null,
            deadline_days: deadline ? Number(deadline) : null,
          },
        });
        setNotes("");
        onUpdated(updated);
      } else {
        const preview = await previewPlan(updatedBrief);
        setNotes("");
        onUpdated({
          ...preview,
          trace: [...record.trace, "Refined the brief.", ...preview.trace],
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not refine request.");
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (decision: "quote_requested" | "approved") => {
    if (!canPersistBuyer || !token || !record.id) return;
    setBusy(true);
    setError("");
    try {
      const updated = await decideRequest(token, record.id, decision);
      onUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save decision.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="assessment-panel" aria-live="polite">
      <div className="panel-head">
        <h3>Suggested workshops & feasibility</h3>
        <small>
          {record.id ? `Request ID ${record.id.slice(0, 8)} · ` : "Preview plan · "}
          {record.result.mode === "fixture"
            ? "Offline fixture mode"
            : record.result.mode}
        </small>
      </div>

      {record.result.questions.length > 0 && (
        <div className="notice">
          <strong>Clarifications requested</strong>
          <ul>
            {record.result.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      {record.result.candidates.length > 0 && (
        <div className="candidates">
          <h4>Candidate workshops (no enquiry sent yet)</h4>
          {record.result.candidates.map((cand) => {
            const maker = makers.find((m) => m.id === cand.maker_id);
            return (
              <article key={cand.maker_id} className="candidate-card">
                <div className="candidate-top">
                  <a
                    href={`#maker/${cand.maker_id}`}
                    onClick={onSelectMaker}
                  >
                    {maker?.display_name ?? cand.maker_id}
                  </a>
                  <small>{maker?.craft ?? ""}</small>
                </div>
                <p>{cand.reason}</p>
                <p>
                  <small>
                    Supporting evidence:{" "}
                    {cand.evidence_ids.length
                      ? cand.evidence_ids
                          .map((eid) => {
                            const work = maker?.works.find((w) => w.id === eid);
                            return work ? `${work.title} (${eid})` : eid;
                          })
                          .join(", ")
                      : "None"}
                  </small>
                </p>
                {cand.missing.length > 0 && (
                  <p>
                    <small>Needs confirmation: {cand.missing.join(", ")}</small>
                  </p>
                )}
                <p>
                  <a href={`#maker/${cand.maker_id}`} onClick={onSelectMaker}>
                    Open profile &amp; send enquiry →
                  </a>
                </p>
              </article>
            );
          })}
        </div>
      )}

      {assessment && (
        <div className="notice">
          <div className="candidate-top">
            <strong>Production assessment</strong>
            <span className={`pill pill-${assessment.status}`}>
              {assessment.status.replace("_", " ")}
              {assessment.plan_type ? ` · ${assessment.plan_type}` : ""}
            </span>
          </div>
          {assessment.indicative_total_lkr !== null && (
            <p>
              <strong>{money(assessment.indicative_total_lkr)}</strong>{" "}
              indicative total
            </p>
          )}
          {assessment.reasons.length > 0 && (
            <p>{assessment.reasons.join(" ")}</p>
          )}
          {assessment.assignments.length > 0 && (
            <ul>
              {assessment.assignments.map((a) => {
                const maker = makers.find((m) => m.id === a.maker_id);
                return (
                  <li key={a.maker_id}>
                    <b>{maker?.display_name ?? a.maker_id}</b>
                    {a.quantity ? ` · Qty ${a.quantity}` : ""}
                    {a.task ? ` · ${a.task}` : ""}
                  </li>
                );
              })}
            </ul>
          )}
          {assessment.gaps.length > 0 && (
            <p>
              <small>Open gaps: {assessment.gaps.join(" ")}</small>
            </p>
          )}
        </div>
      )}

      <form onSubmit={handleRefine} className="refine-form">
        <h4>Refine brief</h4>
        <div className="filters">
          <label>
            Target budget (LKR)
            <input
              type="number"
              min={0}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="e.g. 35000"
            />
          </label>
          <label>
            Deadline (days)
            <input
              type="number"
              min={1}
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
              placeholder="e.g. 14"
            />
          </label>
        </div>
        <label>
          Dimensions, materials, style or clarifications
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="e.g. 2m x 1m wall, warm natural wood and botanical artwork"
          />
        </label>
        <div className="actions-row">
          <button disabled={busy} className="primary">
            {busy ? "Updating…" : "Refine & recheck plan"}
          </button>
          {canPersistBuyer && record.id ? (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDecision("quote_requested")}
              >
                Simulate quote request
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDecision("approved")}
              >
                Simulate approval
              </button>
            </>
          ) : (
            <small>
              Sign in as a buyer to save this brief, simulate approval, or send
              enquiries.
            </small>
          )}
        </div>
        {record.decision && (
          <p className="label">
            Simulated decision saved: {record.decision.replace("_", " ")} (no
            real order or commitment created).{" "}
            <a href="#outcomes">View outcome counts →</a>
          </p>
        )}
      </form>

      <details>
        <summary>Agent decision trace ({record.trace.length} steps)</summary>
        <ol>
          {record.trace.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>
      </details>

      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
    </div>
  );
}

export function Buyer({
  route,
  user,
  token,
}: {
  route: string;
  user: AuthMe | null;
  token: string | null;
}) {
  const [makers, setMakers] = useState<MakerPublic[]>([]);
  const [makersLoading, setMakersLoading] = useState(true);
  const [makersError, setMakersError] = useState("");
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("All");

  const [idea, setIdea] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("");
  const [material, setMaterial] = useState("");
  const [deadlineDays, setDeadlineDays] = useState("");
  const [budgetLkr, setBudgetLkr] = useState("");
  const [divisible, setDivisible] = useState(false);
  const [showOptions, setShowOptions] = useState(false);

  const [activeRequest, setActiveRequest] = useState<PlanViewState | null>(
    null,
  );
  const [requestBusy, setRequestBusy] = useState(false);
  const [requestError, setRequestError] = useState("");

  const [detailMaker, setDetailMaker] = useState<MakerPublic | null>(null);
  const [detailError, setDetailError] = useState("");
  const [enquiryBusy, setEnquiryBusy] = useState(false);
  const [enquiryError, setEnquiryError] = useState("");

  const [sentEnquiries, setSentEnquiries] = useState<EnquiryRecord[]>([]);
  const [savedRequests, setSavedRequests] = useState<RequestRecord[]>([]);
  const [sentLoading, setSentLoading] = useState(false);
  const [sentError, setSentError] = useState("");

  useEffect(() => {
    let active = true;
    setMakersLoading(true);
    setMakersError("");
    fetchMakers(search, kind)
      .then((rows) => {
        if (active) setMakers(rows);
      })
      .catch((err) => {
        if (active)
          setMakersError(
            err instanceof Error ? err.message : "Could not load catalogue.",
          );
      })
      .finally(() => {
        if (active) setMakersLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search, kind, route]);

  const makerRouteId = route.startsWith("maker/")
    ? route.slice("maker/".length)
    : "";

  useEffect(() => {
    if (!makerRouteId) {
      setDetailMaker(null);
      return;
    }
    let active = true;
    setDetailError("");
    fetchMaker(makerRouteId)
      .then((m) => {
        if (active) setDetailMaker(m);
      })
      .catch((err) => {
        if (active)
          setDetailError(
            err instanceof Error ? err.message : "Workshop not found.",
          );
      });
    return () => {
      active = false;
    };
  }, [makerRouteId]);

  useEffect(() => {
    if (route !== "sent" || !token || user?.role !== "buyer") return;
    let active = true;
    setSentLoading(true);
    setSentError("");
    Promise.all([fetchMyEnquiries(token), listMyRequests(token)])
      .then(([enqs, reqs]) => {
        if (active) {
          setSentEnquiries(enqs);
          setSavedRequests(reqs);
        }
      })
      .catch((err) => {
        if (active)
          setSentError(
            err instanceof Error ? err.message : "Could not load enquiries.",
          );
      })
      .finally(() => {
        if (active) setSentLoading(false);
      });
    return () => {
      active = false;
    };
  }, [route, token, user]);

  if (route === "sent") {
    if (!user || !token) {
      return (
        <section>
          <h1>My enquiries</h1>
          <p>Sign in with a buyer account above to view your sent enquiries and saved requests.</p>
        </section>
      );
    }
    if (user.role !== "buyer") {
      return (
        <section>
          <h1>My enquiries</h1>
          <p>
            You are signed in as a workshop ({user.maker_id}). Switch to a buyer
            account or open <a href="#worker/inbox">Client requests</a>.
          </p>
        </section>
      );
    }
    return (
      <>
        <h1>My enquiries</h1>
        {sentLoading && <p role="status">Loading your enquiries…</p>}
        {sentError && (
          <p role="alert" className="error-text">
            {sentError}
          </p>
        )}
        {!sentLoading && !sentEnquiries.length && (
          <p>
            No enquiries sent yet. <a href="#browse">Explore the catalogue</a>
          </p>
        )}
        {sentEnquiries.map((e) => (
          <EnquiryCard key={e.id} e={e} perspective="buyer" />
        ))}

        {savedRequests.length > 0 && (
          <section>
            <h2>Saved custom briefs & plans</h2>
            {savedRequests.map((req) => (
              <article key={req.id} className="message">
                <small>
                  {new Date(req.updated_at).toLocaleString()} ·{" "}
                  {req.result.assessment?.status ?? "clarifying"}
                  {req.decision ? ` · ${req.decision.replace("_", " ")}` : ""}
                </small>
                <h3>{req.brief.idea}</h3>
                <button
                  type="button"
                  onClick={() => {
                    setIdea(req.brief.idea);
                    setQuantity(
                      req.brief.quantity ? String(req.brief.quantity) : "",
                    );
                    setUnit(req.brief.unit ?? "");
                    setMaterial(req.brief.material ?? "");
                    setDeadlineDays(
                      req.brief.deadline_days
                        ? String(req.brief.deadline_days)
                        : "",
                    );
                    setBudgetLkr(
                      req.brief.budget_lkr ? String(req.brief.budget_lkr) : "",
                    );
                    setDivisible(Boolean(req.brief.divisible));
                    setShowOptions(
                      Boolean(
                        req.brief.quantity ||
                          req.brief.unit ||
                          req.brief.material ||
                          req.brief.deadline_days ||
                          req.brief.budget_lkr ||
                          req.brief.divisible,
                      ),
                    );
                    setActiveRequest(req);
                    location.hash = "browse";
                  }}
                >
                  Reopen in planner
                </button>
              </article>
            ))}
          </section>
        )}
      </>
    );
  }

  if (makerRouteId) {
    if (detailError) {
      return (
        <section>
          <a href="#browse">← Catalogue</a>
          <h1>Workshop unavailable</h1>
          <p role="alert">{detailError}</p>
        </section>
      );
    }
    if (!detailMaker) return <p role="status">Loading workshop…</p>;

    return (
      <>
        <a href="#browse">← Catalogue</a>
        <h1>{detailMaker.display_name}</h1>
        <p>
          {detailMaker.craft} · {detailMaker.locality}
        </p>
        <p>{detailMaker.bio}</p>
        {detailMaker.services && (
          <p>
            <small>Services: {detailMaker.services}</small>
          </p>
        )}
        <h2>Products and past projects</h2>
        <WorkList works={detailMaker.works} />

        <section>
          <h2>Contact this workshop</h2>
          {!user || user.role !== "buyer" ? (
            <p>Sign in with a buyer account above to send an information or quotation request.</p>
          ) : (
            <form
              onSubmit={async (e) => {
                const f = values(e);
                if (!f("idea") || !token) return;
                setEnquiryBusy(true);
                setEnquiryError("");
                try {
                  await createEnquiry(token, {
                    makerId: detailMaker.id,
                    kind: f("kind") as EnquiryKind,
                    idea: f("idea"),
                    workId: f("workId") || null,
                    requestId: activeRequest?.id || null,
                  });
                  location.hash = "sent";
                } catch (err) {
                  setEnquiryError(
                    err instanceof Error
                      ? err.message
                      : "Could not send enquiry.",
                  );
                } finally {
                  setEnquiryBusy(false);
                }
              }}
            >
              <label>
                Your custom idea
                <textarea
                  name="idea"
                  required
                  value={idea}
                  onChange={(e) => setIdea(e.target.value)}
                />
              </label>
              <label>
                Reference work
                <select name="workId" defaultValue="">
                  <option value="">General enquiry</option>
                  {detailMaker.works.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.title} ({w.kind})
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Request type
                <select name="kind" defaultValue="Information">
                  <option value="Information">Information</option>
                  <option value="Quotation">Quotation</option>
                </select>
              </label>
              {enquiryError && (
                <p role="alert" className="error-text">
                  {enquiryError}
                </p>
              )}
              <button className="primary" disabled={enquiryBusy}>
                {enquiryBusy
                  ? "Sending…"
                  : `Send enquiry to ${detailMaker.display_name}`}
              </button>
            </form>
          )}
        </section>
      </>
    );
  }

  const handleIdeaSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = idea.trim();
    if (!trimmed) return;
    setRequestError("");
    setRequestBusy(true);
    const brief: BriefInput = {
      idea: trimmed,
      quantity: quantity ? Number(quantity) : null,
      unit: unit.trim() || null,
      material: material.trim() || null,
      deadline_days: deadlineDays ? Number(deadlineDays) : null,
      budget_lkr: budgetLkr ? Number(budgetLkr) : null,
      divisible,
    };

    try {
      if (token && user?.role === "buyer") {
        const created = await createRequest(token, brief);
        setActiveRequest(created);
      } else {
        const preview = await previewPlan(brief);
        setActiveRequest(preview);
      }
    } catch (err) {
      setActiveRequest(null);
      setRequestError(
        err instanceof Error
          ? err.message
          : "Could not evaluate requirement. You can still browse workshops below.",
      );
    } finally {
      setRequestBusy(false);
    }
  };

  return (
    <>
      <h1>Local makers and their work</h1>
      <p>
        Explore Colombo workshops or describe something you would like made.
      </p>
      <section className="prompt">
        <h2>What do you have in mind?</h2>
        <div className="actions-row" style={{ marginBottom: 12 }}>
          <small>Sample scenarios:</small>
          <button
            type="button"
            onClick={() => {
              setIdea("I want a painted wooden display for my café wall");
              setQuantity("");
              setUnit("");
              setMaterial("");
              setDeadlineDays("");
              setBudgetLkr("");
              setDivisible(false);
              setShowOptions(false);
            }}
          >
            Café wall commission
          </button>
          <button
            type="button"
            onClick={() => {
              setIdea("200 plain cotton bags");
              setQuantity("200");
              setUnit("bag");
              setMaterial("cotton");
              setDeadlineDays("14");
              setBudgetLkr("140000");
              setDivisible(true);
              setShowOptions(true);
            }}
          >
            200 bags · 14 days (split)
          </button>
          <button
            type="button"
            onClick={() => {
              setIdea("200 plain cotton bags");
              setQuantity("200");
              setUnit("bag");
              setMaterial("cotton");
              setDeadlineDays("2");
              setBudgetLkr("140000");
              setDivisible(true);
              setShowOptions(true);
            }}
          >
            200 bags · 2 days (infeasible)
          </button>
        </div>
        <form onSubmit={handleIdeaSubmit}>
          <label>
            Describe your requirement
            <textarea
              value={idea}
              onChange={(e) => setIdea(e.target.value)}
              placeholder="I want a painted wooden display for my café wall…"
              required
            />
          </label>
          <details
            open={showOptions}
            onToggle={(e) => setShowOptions(e.currentTarget.open)}
          >
            <summary>Optional quantity, material, budget & deadline</summary>
            <div className="filters">
              <label>
                Quantity
                <input
                  type="number"
                  min={1}
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                  placeholder="e.g. 200"
                />
              </label>
              <label>
                Unit
                <input
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  placeholder="e.g. bag"
                />
              </label>
              <label>
                Material
                <input
                  value={material}
                  onChange={(e) => setMaterial(e.target.value)}
                  placeholder="e.g. cotton"
                />
              </label>
              <label>
                Deadline (days)
                <input
                  type="number"
                  min={1}
                  value={deadlineDays}
                  onChange={(e) => setDeadlineDays(e.target.value)}
                  placeholder="e.g. 14"
                />
              </label>
              <label>
                Budget (LKR)
                <input
                  type="number"
                  min={0}
                  value={budgetLkr}
                  onChange={(e) => setBudgetLkr(e.target.value)}
                  placeholder="e.g. 140000"
                />
              </label>
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={divisible}
                  onChange={(e) => setDivisible(e.target.checked)}
                />
                Allow split across two workshops
              </label>
            </div>
          </details>
          <div className="actions-row">
            <button className="primary" disabled={requestBusy}>
              {requestBusy ? "Evaluating…" : "Explore possible makers"}
            </button>
            {(!user || user.role !== "buyer") && (
              <small>
                Runs full discovery &amp; feasibility preview. Sign in as a{" "}
                <b>buyer</b> to save plans and send enquiries.
              </small>
            )}
          </div>
        </form>

        {requestError && (
          <p role="alert" className="error-text">
            {requestError}
          </p>
        )}

        {activeRequest && (
          <RequestAssessmentPanel
            key={activeRequest.id ?? activeRequest.brief.idea + activeRequest.trace.length}
            record={activeRequest}
            makers={makers}
            token={token}
            canPersistBuyer={Boolean(token && user?.role === "buyer")}
            onUpdated={setActiveRequest}
            onSelectMaker={() => {}}
          />
        )}
      </section>

      <h2>Catalogue</h2>
      <div className="filters">
        <label>
          Search catalogue
          <input
            type="search"
            placeholder="Workshop, product or skill"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <label>
          Show
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            {["All", "Product", "Project"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
      </div>

      {makersError && (
        <p role="alert" className="error-text">
          {makersError}
        </p>
      )}
      {makersLoading && <p role="status">Loading workshops…</p>}
      {!makersLoading && !makersError && makers.length === 0 && (
        <p>No matching work. Try a different search or type.</p>
      )}

      <div className="catalogue">
        {makers.map((m) => (
          <section key={m.id}>
            <small>
              {m.craft} · {m.locality}
            </small>
            <h2>
              <a href={"#maker/" + m.id}>{m.display_name}</a>
            </h2>
            <p>{m.bio}</p>
            <ul>
              {m.works.map((w) => (
                <li key={w.id}>
                  {w.title} <small>· {w.kind}</small>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}

export function Worker({
  tab,
  user,
  token,
}: {
  tab: string;
  user: AuthMe | null;
  token: string | null;
}) {
  const [maker, setMaker] = useState<MakerPublic | null>(null);
  const [inbox, setInbox] = useState<EnquiryRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    if (!token || user?.role !== "maker") return;
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([fetchMyMakerProfile(token), fetchMyEnquiries(token)])
      .then(([profile, enquiries]) => {
        if (active) {
          setMaker(profile);
          setInbox(enquiries);
        }
      })
      .catch((err) => {
        if (active)
          setError(
            err instanceof Error
              ? err.message
              : "Could not load workshop workspace.",
          );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token, user, tab]);

  if (!user || !token) {
    return (
      <section>
        <h1>Workshop workspace</h1>
        <p>Sign in with a workshop maker account above to manage your profile, showcase, and client requests.</p>
      </section>
    );
  }
  if (user.role !== "maker") {
    return (
      <section>
        <h1>Workshop workspace</h1>
        <p>
          You are signed in as a buyer. Switch to a workshop account to edit
          showcase items or reply to client requests.
        </p>
      </section>
    );
  }

  return (
    <>
      <h1>Workshop workspace</h1>
      <p className="label">
        Verified workshop: {maker?.display_name ?? user.maker_id}
      </p>
      <nav aria-label="Workshop sections">
        {["profile", "showcase", "inbox"].map((t) => (
          <a
            aria-current={tab === t ? "page" : undefined}
            key={t}
            href={"#worker/" + t}
          >
            {t === "profile"
              ? "Profile"
              : t === "inbox"
                ? `Client requests (${inbox.length})`
                : "Products and projects"}
          </a>
        ))}
      </nav>

      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}
      {savedMsg && <p className="label">{savedMsg}</p>}
      {loading && !maker && <p role="status">Loading workshop…</p>}

      {maker && (
        <section key={maker.id + tab}>
          {tab === "profile" ? (
            <>
              <h2>{maker.display_name}</h2>
              <form
                onSubmit={async (e) => {
                  const f = values(e);
                  if (!f("display_name") || !token) return;
                  setError("");
                  setSavedMsg("");
                  try {
                    const updated = await updateMyMakerProfile(token, {
                      display_name: f("display_name"),
                      craft: f("craft"),
                      locality: f("locality"),
                      services: f("services"),
                      bio: f("bio"),
                    });
                    setMaker(updated);
                    setSavedMsg("Workshop profile saved.");
                  } catch (err) {
                    setError(
                      err instanceof Error
                        ? err.message
                        : "Failed to save profile.",
                    );
                  }
                }}
              >
                <label>
                  Workshop name
                  <input
                    required
                    name="display_name"
                    defaultValue={maker.display_name}
                  />
                </label>
                <div className="filters">
                  <label>
                    Primary craft
                    <input name="craft" defaultValue={maker.craft} />
                  </label>
                  <label>
                    Locality
                    <input name="locality" defaultValue={maker.locality} />
                  </label>
                </div>
                <label>
                  Services offered
                  <textarea name="services" defaultValue={maker.services} />
                </label>
                <label>
                  Workshop bio & capabilities
                  <textarea required name="bio" defaultValue={maker.bio} />
                </label>
                <button className="primary">Save profile</button>
              </form>
            </>
          ) : tab === "showcase" ? (
            <>
              <h2>Products and projects</h2>
              <WorkList works={maker.works} />
              <h3>Add a work sample</h3>
              <form
                onSubmit={async (e) => {
                  const form = e.currentTarget;
                  const f = values(e);
                  if (!f("title") || !f("description") || !token) return;
                  setError("");
                  setSavedMsg("");
                  try {
                    const created = await addMyMakerWork(token, {
                      kind: f("kind") as WorkKind,
                      title: f("title"),
                      description: f("description"),
                    });
                    setMaker({ ...maker, works: [...maker.works, created] });
                    setSavedMsg(`Published "${created.title}" to catalogue.`);
                    form.reset();
                  } catch (err) {
                    setError(
                      err instanceof Error
                        ? err.message
                        : "Failed to publish work.",
                    );
                  }
                }}
              >
                <label>
                  Type
                  <select name="kind" defaultValue="Product">
                    <option value="Product">Product</option>
                    <option value="Project">Project</option>
                  </select>
                </label>
                <label>
                  Title
                  <input required name="title" />
                </label>
                <label>
                  Work description
                  <textarea required name="description" />
                </label>
                <button className="primary">Add to showcase</button>
              </form>
            </>
          ) : (
            <>
              <h2>Client requests</h2>
              {!inbox.length && <p>No enquiries for this workshop yet.</p>}
              {inbox.map((e) => (
                <div key={e.id}>
                  <EnquiryCard e={e} perspective="maker" />
                  {e.status !== "replied" && (
                    <form
                      onSubmit={async (event) => {
                        const f = values(event);
                        if (!f("reply_text") || !token) return;
                        setError("");
                        try {
                          const priceRaw = f("indicative_price_lkr");
                          const updated = await replyToEnquiry(token, e.id, {
                            reply_text: f("reply_text"),
                            indicative_price_lkr: priceRaw
                              ? Number(priceRaw)
                              : null,
                            terms: f("terms"),
                            timing: f("timing"),
                          });
                          setInbox((prev) =>
                            prev.map((x) => (x.id === e.id ? updated : x)),
                          );
                        } catch (err) {
                          setError(
                            err instanceof Error
                              ? err.message
                              : "Could not send reply.",
                          );
                        }
                      }}
                    >
                      <label>
                        Reply to buyer
                        <textarea name="reply_text" required />
                      </label>
                      {e.kind === "Quotation" && (
                        <div className="filters">
                          <label>
                            Indicative price (LKR)
                            <input
                              type="number"
                              min={0}
                              name="indicative_price_lkr"
                              placeholder="e.g. 25000"
                            />
                          </label>
                          <label>
                            Estimated timing
                            <input
                              name="timing"
                              placeholder="e.g. 10 working days"
                            />
                          </label>
                          <label>
                            Terms
                            <input
                              name="terms"
                              placeholder="e.g. 50% advance on sample sign-off"
                            />
                          </label>
                        </div>
                      )}
                      <button className="primary">Send reply</button>
                    </form>
                  )}
                </div>
              ))}
            </>
          )}
        </section>
      )}
    </>
  );
}

export function OutcomesView() {
  const [data, setData] = useState<OutcomeSummary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetchOutcomes()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active)
          setError(
            err instanceof Error ? err.message : "Could not load outcome summary.",
          );
      });
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <section>
        <h1>Outcomes & qualified exposure</h1>
        <p role="alert" className="error-text">
          {error}
        </p>
      </section>
    );
  }
  if (!data) return <p role="status">Loading outcome counts…</p>;

  return (
    <>
      <h1>Outcomes & qualified exposure</h1>
      <p>
        Recorded prototype counts across stored briefs, simulated decisions,
        and two-sided enquiries (no real commercial orders are claimed).
      </p>
      <div className="filters">
        <section>
          <small>Briefs evaluated</small>
          <strong>{data.total_requests}</strong>
          <p>
            Feasible: {data.feasible_count} · Needs confirmation:{" "}
            {data.needs_confirmation_count} · Infeasible:{" "}
            {data.infeasible_count} · Clarifying: {data.clarifying_count}
          </p>
        </section>
        <section>
          <small>Simulated buyer decisions</small>
          <strong>
            {data.simulated_approved + data.simulated_quote_requested}
          </strong>
          <p>
            Approved: {data.simulated_approved} · Quote requested:{" "}
            {data.simulated_quote_requested}
          </p>
        </section>
        <section>
          <small>Workshop enquiries</small>
          <strong>{data.enquiries_sent}</strong>
          <p>Replied: {data.enquiries_replied}</p>
        </section>
      </div>
      <section>
        <h2>Qualified workshop exposure</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Workshop</th>
                <th>Craft</th>
                <th>Shortlist appearances</th>
                <th>Assigned plans</th>
                <th>Enquiries</th>
              </tr>
            </thead>
            <tbody>
              {data.maker_exposure.map((m) => (
                <tr key={m.maker_id}>
                  <th scope="row">
                    <a href={`#maker/${m.maker_id}`}>{m.display_name}</a>
                  </th>
                  <td>{m.craft}</td>
                  <td>{m.candidate_appearances}</td>
                  <td>{m.assigned_plans}</td>
                  <td>{m.enquiries_received}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
