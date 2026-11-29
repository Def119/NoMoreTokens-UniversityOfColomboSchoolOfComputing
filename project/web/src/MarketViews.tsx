import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  acceptEnquiry,
  addMyMakerWork,
  createEnquiry,
  createMyBooking,
  createMyOffering,
  createRequest,
  decideRequest,
  fetchMaker,
  fetchMakerCalendar,
  fetchMakers,
  fetchMyEnquiries,
  fetchMyMakerProfile,
  fetchOutcomes,
  listMyBookings,
  listMyRequests,
  previewPlan,
  refineRequest,
  replyToEnquiry,
  updateMyBooking,
  updateMyMakerProfile,
  updateMyMakerWork,
  updateMyOffering,
  type AuthMe,
  type BookingSpec,
  type BookingStatus,
  type BriefInput,
  type EnquiryKind,
  type EnquiryRecord,
  type IndexedTag,
  type MakerCalendarOut,
  type MakerPublic,
  type OfferingKind,
  type OfferingSpec,
  type OutcomeSummary,
  type PathwayOption,
  type PlanPreview,
  type RequestRecord,
  type ShowcaseWork,
  type WorkKind,
} from "./api";
import {
  addDaysIso,
  BookingCalendar,
  toIsoDateLocal,
  type CalendarBookingItem,
} from "./BookingCalendar";
import {
  IconAlert,
  IconArrowRight,
  IconCalendar,
  IconCheck,
  IconClock,
  IconEdit,
  IconHammer,
  IconInbox,
  IconLayers,
  IconMapPin,
  IconPackage,
  IconPlus,
  IconSearch,
  IconShield,
  IconSliders,
  IconSparkles,
} from "./Icons";
import { Modal, SlideDrawer, StepIndicator } from "./UiPrimitives";
import { getMakerMedia, getWorkMedia, HERO_MEDIA } from "./workshopMedia";

const money = (value: number) => "LKR " + value.toLocaleString("en-US");

function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const data = new FormData(e.currentTarget);
  return (key: string) => String(data.get(key) ?? "").trim();
}

function WorkList({
  works,
  indexedTags = [],
  makerCraft = "",
  editable = false,
  onEditWork,
  onEnquireWork,
}: {
  works: ShowcaseWork[];
  indexedTags?: IndexedTag[];
  makerCraft?: string;
  editable?: boolean;
  onEditWork?: (work: ShowcaseWork) => void;
  onEnquireWork?: (work: ShowcaseWork) => void;
}) {
  return (
    <div className="works">
      {works.map((w) => {
        const tag = indexedTags.find((t) => t.item_id === w.id);
        const media = getWorkMedia(w.id, w.maker_id, makerCraft, w.title);
        return (
          <article key={w.id} className="work-card">
            <div className="work-card-media">
              <img src={media.image} alt={media.alt} />
            </div>
            <div className="work-card-body">
              <div className="candidate-top">
                <span className="pill pill-tag">
                  {w.kind} · <span className="mono">{w.id}</span>
                </span>
                <div className="actions-row">
                  {editable && onEditWork && (
                    <button type="button" onClick={() => onEditWork(w)}>
                      <IconEdit />
                      Edit
                    </button>
                  )}
                  {!editable && onEnquireWork && (
                    <button type="button" onClick={() => onEnquireWork(w)}>
                      Enquire
                      <IconArrowRight size={14} />
                    </button>
                  )}
                </div>
              </div>
              <h3 style={{ marginTop: 10 }}>{w.title}</h3>
              <p className="muted-text">{w.description}</p>
              {tag && (
                <div className="tag-row" aria-label="Extracted portfolio skill tags">
                  {tag.domain && tag.domain !== "general" && (
                    <span className="pill pill-tag">domain:{tag.domain}</span>
                  )}
                  {tag.skills.map((s) => (
                    <span key={`sk-${s}`} className="pill pill-tag">
                      {s}
                    </span>
                  ))}
                  {tag.materials.map((m) => (
                    <span key={`mat-${m}`} className="pill pill-tag">
                      mat:{m}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}

function OfferingListSummary({
  offerings,
  onEditOffering,
}: {
  offerings: OfferingSpec[];
  onEditOffering?: (offering: OfferingSpec) => void;
}) {
  if (!offerings.length) return null;
  return (
    <div className="candidates">
      {offerings.map((o) => (
        <article key={o.offering_id} className="candidate-card">
          <div className="candidate-top">
            <strong>{o.title}</strong>
            <div className="actions-row">
              <span
                className={`pill ${
                  o.offering_kind === "custom_est" ? "pill-est" : "pill-feasible"
                }`}
              >
                {o.offering_kind === "rate" ? "daily rate" : "custom est"}
              </span>
              {onEditOffering && (
                <button type="button" onClick={() => onEditOffering(o)}>
                  <IconEdit />
                  Edit
                </button>
              )}
            </div>
          </div>
          <p className="muted-text" style={{ marginBottom: 4 }}>
            Skill: <b>{o.skill}</b>
            {o.material ? ` · Material: ${o.material}` : ""}
            {o.daily_rate ? ` · ~${o.daily_rate} ${o.unit}s/day` : ""}
            {o.available_units !== null ? ` · Cap ${o.available_units} ${o.unit}s` : ""}
            {o.booked_days > 0 ? ` · Booked ${o.booked_days}d` : ""}
            {o.booked_units > 0 ? ` · ${o.booked_units} ${o.unit}s committed` : ""}
            {!o.capacity_confirmed ? " · Slots unconfirmed" : ""}
            {o.lead_days_min !== null && o.lead_days_max !== null
              ? ` · ${o.lead_days_min}–${o.lead_days_max}d est`
              : ""}
            {o.unit_price_lkr !== null ? (
              <>
                {" · "}
                <span className="mono">{money(o.unit_price_lkr)}</span>/{o.unit}
              </>
            ) : (
              ""
            )}
          </p>
          {o.est_note && (
            <p className="muted-text" style={{ margin: 0 }}>
              <small>{o.est_note}</small>
            </p>
          )}
        </article>
      ))}
    </div>
  );
}

function EnquiryCard({
  e,
  perspective,
  actions,
}: {
  e: EnquiryRecord;
  perspective: "buyer" | "maker";
  actions?: ReactNode;
}) {
  return (
    <article className="message" style={{ marginBottom: 12 }}>
      <div className="candidate-top">
        <div className="actions-row">
          <span className={`pill pill-${e.status}`}>
            {e.status === "replied" ? "Replied" : "Sent"}
          </span>
          <span className="pill pill-tag">{e.kind}</span>
          <small className="muted-text mono">
            {new Date(e.created_at).toLocaleString()} · ID:{e.id.slice(0, 8)}
          </small>
        </div>
        {e.booking && (
          <span className={`pill pill-${e.booking.status}`}>
            <IconCalendar size={12} />
            Scheduled: {e.booking.start_date} → {e.booking.end_date}
            {e.booking.reserved_units > 0 ? ` (${e.booking.reserved_units} units)` : ""}
          </span>
        )}
      </div>
      <h3 style={{ marginTop: 8 }}>
        {perspective === "buyer" ? e.maker_name : e.sender_label}
      </h3>
      <p>{e.idea}</p>
      {e.work_title && <p className="muted-text">Reference work · {e.work_title}</p>}
      {e.status === "replied" && (
        <div className="reply-box">
          <b>Workshop reply</b>
          <p>{e.reply_text}</p>
          <div className="actions-row" style={{ marginTop: 6 }}>
            {e.indicative_price_lkr !== null && (
              <span className="constraint-chip">
                Quote: {money(e.indicative_price_lkr)}
              </span>
            )}
            {e.timing && (
              <span className="constraint-chip">
                <IconClock size={12} />
                {e.timing}
              </span>
            )}
            {e.terms && <span className="pill pill-tag">{e.terms}</span>}
          </div>
        </div>
      )}
      {actions && (
        <div className="actions-row" style={{ marginTop: 12 }}>
          {actions}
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
  onOpenRefineModal,
  onSelectMaker,
}: {
  record: PlanViewState;
  makers: MakerPublic[];
  token: string | null;
  canPersistBuyer: boolean;
  onUpdated: (next: PlanViewState) => void;
  onOpenRefineModal: () => void;
  onSelectMaker: () => void;
}) {
  const [selectedPathwayId, setSelectedPathwayId] = useState<string>(
    record.result.assessment?.selected_pathway_id ??
      record.result.assessment?.selectable_options?.[0]?.pathway_id ??
      "",
  );
  const [traceDrawerOpen, setTraceDrawerOpen] = useState(false);
  const [approvalModalOpen, setApprovalModalOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setSelectedPathwayId(
      record.result.assessment?.selected_pathway_id ??
        record.result.assessment?.selectable_options?.[0]?.pathway_id ??
        "",
    );
  }, [
    record.id,
    record.updated_at,
    record.result.assessment?.selected_pathway_id,
  ]);

  const assessment = record.result.assessment;
  const selectableOptions: PathwayOption[] = assessment?.selectable_options ?? [];
  const activeOption: PathwayOption | null =
    selectableOptions.find((o) => o.pathway_id === selectedPathwayId) ?? null;

  const displayedStatus = activeOption?.status ?? assessment?.status;
  const displayedPlanType = activeOption?.plan_type ?? assessment?.plan_type;
  const displayedTotal = activeOption
    ? activeOption.indicative_total_lkr
    : assessment?.indicative_total_lkr ?? null;
  const displayedReasons = activeOption?.reasons ?? assessment?.reasons ?? [];
  const displayedAssignments =
    activeOption?.assignments ?? assessment?.assignments ?? [];
  const displayedGaps = activeOption?.gaps ?? assessment?.gaps ?? [];
  const displayedEstimated =
    activeOption?.is_estimated ?? assessment?.is_estimated ?? false;
  const displayedRange =
    activeOption?.estimated_days_range ?? assessment?.estimated_days_range ?? null;
  const displayedSubstitutions =
    activeOption?.substitutions ?? assessment?.substitutions ?? [];
  const displayedRequiresApproval =
    activeOption?.requires_buyer_approval ??
    assessment?.requires_buyer_approval ??
    false;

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
        <div>
          <span className="eyebrow">
            <IconLayers size={13} />
            Multi-agent evaluation
          </span>
          <h3 style={{ margin: 0 }}>Suggested workshops &amp; feasibility</h3>
          <small className="muted-text mono">
            {record.id ? `Request ${record.id.slice(0, 8)} · ` : "Preview plan · "}
            {record.result.mode === "fixture"
              ? "Offline fixture mode"
              : record.result.mode}
          </small>
        </div>
        <div className="actions-row">
          <button type="button" onClick={onOpenRefineModal}>
            <IconSliders size={15} />
            Refine constraints
          </button>
          <button type="button" onClick={() => setTraceDrawerOpen(true)}>
            <IconShield size={15} />
            Why / Agent Trace ({record.trace.length})
          </button>
        </div>
      </div>

      {record.result.questions.length > 0 && (
        <div className="notice">
          <strong>Clarifications requested</strong>
          <ul className="compact-list">
            {record.result.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      {(record.result.exclusions?.length ?? 0) > 0 && (
        <div className="chip-row">
          <small className="muted-text">Active exclusions:</small>
          {record.result.exclusions?.map((ex) => (
            <span key={ex} className="pill pill-infeasible">
              {ex}
            </span>
          ))}
        </div>
      )}

      {(displayedRequiresApproval || displayedSubstitutions.length > 0) && (
        <div className="notice alert-banner" role="alert">
          <div style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
            <IconAlert size={18} style={{ color: "#b45309", flexShrink: 0, marginTop: 2 }} />
            <div>
              <strong>Buyer approval required — material/spec substitution</strong>
              <p className="muted-text" style={{ margin: "2px 0 0" }}>
                {displayedSubstitutions[0] ??
                  "A fallback material or process was proposed to fit your deadline/budget."}
              </p>
            </div>
          </div>
          <button type="button" onClick={() => setApprovalModalOpen(true)}>
            Review substitution
          </button>
        </div>
      )}

      {selectableOptions.length > 0 && (
        <div className="candidates">
          <h4>Selectable fabrication pathways</h4>
          <div className="pathway-grid">
            {selectableOptions.map((opt) => {
              const isSelected =
                opt.pathway_id === (activeOption?.pathway_id ?? selectedPathwayId);
              const firstMakerId =
                opt.assignments[0]?.maker_id ??
                record.result.candidates.find((c) => c.pathway_id === opt.pathway_id)
                  ?.maker_id ??
                record.result.candidates[0]?.maker_id;
              const covPct = Math.round((opt.coverage_ratio ?? 1) * 100);
              return (
                <article
                  key={opt.pathway_id}
                  className={`pathway-card ${
                    isSelected ? "pathway-card-selected" : ""
                  }`}
                >
                  <div>
                    <div className="candidate-top">
                      <strong>{opt.label}</strong>
                      <span className={`pill pill-${opt.status}`}>
                        {opt.status.replace("_", " ")}
                      </span>
                    </div>
                    <div
                      className="coverage-track"
                      title={`${covPct}% skill coverage`}
                      style={{ marginTop: 8 }}
                    >
                      <div
                        className="coverage-fill"
                        style={{ width: `${covPct}%` }}
                      />
                    </div>
                    <div className="tag-row" style={{ marginTop: 8 }}>
                      {opt.covered_skills.map((sk) => (
                        <span key={`cov-${sk}`} className="pill pill-tag">
                          <IconCheck size={12} />
                          {sk}
                        </span>
                      ))}
                      {opt.uncovered_skills.map((sk) => (
                        <span key={`uncov-${sk}`} className="pill pill-infeasible">
                          missing: {sk}
                        </span>
                      ))}
                      {opt.is_estimated && (
                        <span className="pill pill-est">
                          <IconClock size={11} />
                          {opt.estimated_days_range
                            ? `${opt.estimated_days_range[0]}–${opt.estimated_days_range[1]}d (est)`
                            : "(est)"}
                        </span>
                      )}
                      {opt.requires_buyer_approval && (
                        <span className="pill pill-needs_confirmation">
                          approval required
                        </span>
                      )}
                    </div>
                    {opt.indicative_total_lkr !== null && (
                      <p style={{ marginTop: 10, marginBottom: 4 }}>
                        <span className="mono" style={{ fontSize: 17, fontWeight: 600 }}>
                          {money(opt.indicative_total_lkr)}
                        </span>{" "}
                        <small className="muted-text">indicative</small>
                      </p>
                    )}
                    <p className="muted-text" style={{ margin: "4px 0 0" }}>
                      <small>{opt.reasons.join(" ")}</small>
                    </p>
                  </div>
                  <div className="actions-row" style={{ marginTop: 6 }}>
                    <button
                      type="button"
                      className={isSelected ? "primary" : undefined}
                      onClick={() => setSelectedPathwayId(opt.pathway_id)}
                    >
                      {isSelected ? (
                        <>
                          <IconCheck size={14} /> Selected pathway
                        </>
                      ) : (
                        "Select pathway"
                      )}
                    </button>
                    {firstMakerId && opt.uncovered_skills.length === 0 && (
                      <a
                        href={`#maker/${firstMakerId}`}
                        onClick={() => {
                          setSelectedPathwayId(opt.pathway_id);
                          onSelectMaker();
                        }}
                      >
                        Contact workshops →
                      </a>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}

      {assessment && displayedStatus && (
        <div className="notice">
          <div className="candidate-top">
            <strong>Production assessment</strong>
            <div className="actions-row">
              {displayedEstimated && (
                <span className="pill pill-est">
                  <IconClock size={12} />
                  {displayedRange
                    ? `${displayedRange[0]}–${displayedRange[1]} days (est)`
                    : "Estimated (est)"}
                </span>
              )}
              <span className={`pill pill-${displayedStatus}`}>
                {displayedStatus.replace("_", " ")}
                {displayedPlanType ? ` · ${displayedPlanType}` : ""}
              </span>
            </div>
          </div>
          {displayedTotal !== null && (
            <p style={{ marginTop: 8 }}>
              <span className="big-metric">{money(displayedTotal)}</span>
              <span className="muted-text">indicative total</span>
            </p>
          )}
          {displayedReasons.length > 0 && <p>{displayedReasons.join(" ")}</p>}
          {displayedAssignments.length > 0 && (
            <ul className="compact-list">
              {displayedAssignments.map((a) => {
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
          {displayedGaps.length > 0 && (
            <p className="muted-text">
              <small>Open gaps: {displayedGaps.join(" ")}</small>
            </p>
          )}
          <div className="actions-row" style={{ marginTop: 12 }}>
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
              <small className="muted-text">
                Sign in as a buyer to save briefs, simulate approval, or send enquiries.
              </small>
            )}
          </div>
          {record.decision && (
            <p className="label" style={{ marginTop: 8 }}>
              Simulated decision saved: {record.decision.replace("_", " ")}.{" "}
              <a href="#outcomes">View outcome counts →</a>
            </p>
          )}
        </div>
      )}

      {record.result.candidates.length > 0 && (
        <div className="candidates">
          <h4>Candidate workshops (no enquiry sent yet)</h4>
          {record.result.candidates.map((cand, idx) => {
            const maker = makers.find((m) => m.id === cand.maker_id);
            const projCount = cand.matched_project_count ?? 0;
            const alignPct =
              cand.history_alignment_score !== null &&
              cand.history_alignment_score !== undefined
                ? Math.round(cand.history_alignment_score * 100)
                : null;
            const totalScore = cand.score_breakdown?.total;
            return (
              <article key={cand.maker_id} className="candidate-card">
                <div className="candidate-top">
                  <div className="actions-row">
                    <span className="rank-badge">#{idx + 1}</span>
                    <a
                      href={`#maker/${cand.maker_id}`}
                      onClick={onSelectMaker}
                      style={{ fontWeight: 700 }}
                    >
                      {maker?.display_name ?? cand.maker_id}
                    </a>
                    {maker?.craft && (
                      <span className="pill pill-tag">{maker.craft}</span>
                    )}
                  </div>
                  <a href={`#maker/${cand.maker_id}`} onClick={onSelectMaker}>
                    Open profile &amp; send enquiry →
                  </a>
                </div>
                {(projCount > 0 || alignPct !== null || totalScore !== undefined) && (
                  <div className="why-badge">
                    <b>Why ranked #{idx + 1}:</b>{" "}
                    {projCount > 0
                      ? `${projCount} matching past project${projCount > 1 ? "s" : ""}`
                      : "Declared workshop skill fit"}
                    {alignPct !== null ? ` · ${alignPct}% history alignment` : ""}
                    {totalScore !== undefined ? ` · score ${totalScore.toFixed(2)}` : ""}
                  </div>
                )}
                <p>{cand.reason}</p>
                <p className="muted-text">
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
                  <p className="muted-text">
                    <small>Needs confirmation: {cand.missing.join(", ")}</small>
                  </p>
                )}
              </article>
            );
          })}
        </div>
      )}

      {error && (
        <p role="alert" className="error-text">
          {error}
        </p>
      )}

      <SlideDrawer
        open={traceDrawerOpen}
        title="Why / Agent Decision Trace"
        subtitle="LangGraph 3-agent orchestration, handoffs, and scoring breakdown"
        onClose={() => setTraceDrawerOpen(false)}
      >
        <h4>Execution trace ({record.trace.length} steps)</h4>
        <ol className="compact-list">
          {record.trace.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ol>

        {(record.result.agent_messages?.length ?? 0) > 0 && (
          <div style={{ marginTop: 18 }}>
            <h4>LangGraph agent handoffs</h4>
            <ul className="compact-list">
              {record.result.agent_messages?.map((m, idx) => (
                <li key={idx}>
                  <b>
                    {String(m.from_agent ?? "")} → {String(m.to_agent ?? "")}
                  </b>{" "}
                  ({String(m.action ?? "")})
                  {m.status ? ` · status=${String(m.status)}` : ""}
                </li>
              ))}
            </ul>
          </div>
        )}

        {record.result.candidates.some((c) => c.score_breakdown) && (
          <div style={{ marginTop: 18 }}>
            <h4>Candidate scoring breakdown</h4>
            {record.result.candidates.map((c) =>
              c.score_breakdown ? (
                <div key={c.maker_id} className="notice" style={{ marginTop: 8 }}>
                  <b>{c.maker_id}</b>
                  <p className="muted-text mono" style={{ margin: "4px 0 0", fontSize: 12 }}>
                    {Object.entries(c.score_breakdown)
                      .map(([k, v]) => `${k}=${Number(v).toFixed(2)}`)
                      .join(" · ")}
                  </p>
                </div>
              ) : null,
            )}
          </div>
        )}
      </SlideDrawer>

      <Modal
        open={approvalModalOpen}
        title="Buyer approval — substitution review"
        subtitle="Confirm whether an alternate material or process meets your intent"
        size="sm"
        onClose={() => setApprovalModalOpen(false)}
        footer={
          <>
            <button
              type="button"
              onClick={() => {
                setApprovalModalOpen(false);
                onOpenRefineModal();
              }}
            >
              Adjust constraints
            </button>
            <button
              type="button"
              className="primary"
              onClick={() => setApprovalModalOpen(false)}
            >
              Understood
            </button>
          </>
        }
      >
        <p>
          Your brief specified a firm material constraint, and the planner identified
          the following substitution(s) to meet your timeline or budget:
        </p>
        <ul className="compact-list">
          {displayedSubstitutions.map((sub) => (
            <li key={sub}>{sub}</li>
          ))}
        </ul>
        <p className="muted-text" style={{ marginTop: 12 }}>
          Because strict material confirmation is enabled, this option stays{" "}
          <b>needs confirmation</b> until you discuss it directly with the workshop.
        </p>
      </Modal>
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
  const [craftFilter, setCraftFilter] = useState("All");

  const [idea, setIdea] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("");
  const [material, setMaterial] = useState("");
  const [deadlineDays, setDeadlineDays] = useState("");
  const [budgetLkr, setBudgetLkr] = useState("");
  const [divisible, setDivisible] = useState(false);
  const [parallelStages, setParallelStages] = useState(false);
  const [strictMaterial, setStrictMaterial] = useState(true);
  const [refineNotes, setRefineNotes] = useState("");
  const [constraintsModalOpen, setConstraintsModalOpen] = useState(false);

  const [activeRequest, setActiveRequest] = useState<PlanViewState | null>(null);
  const [requestBusy, setRequestBusy] = useState(false);
  const [requestError, setRequestError] = useState("");

  const [detailMaker, setDetailMaker] = useState<MakerPublic | null>(null);
  const [detailCalendar, setDetailCalendar] = useState<MakerCalendarOut | null>(null);
  const [detailError, setDetailError] = useState("");
  const [enquiryModalOpen, setEnquiryModalOpen] = useState(false);
  const [enquiryKind, setEnquiryKind] = useState<EnquiryKind>("Quotation");
  const [enquiryWorkId, setEnquiryWorkId] = useState("");
  const [enquiryBusy, setEnquiryBusy] = useState(false);
  const [enquiryError, setEnquiryError] = useState("");

  const [sentEnquiries, setSentEnquiries] = useState<EnquiryRecord[]>([]);
  const [savedRequests, setSavedRequests] = useState<RequestRecord[]>([]);
  const [sentLoading, setSentLoading] = useState(false);
  const [sentError, setSentError] = useState("");
  const [acceptTarget, setAcceptTarget] = useState<EnquiryRecord | null>(null);
  const [acceptOfferings, setAcceptOfferings] = useState<OfferingSpec[]>([]);
  const [acceptBusy, setAcceptBusy] = useState(false);
  const [acceptError, setAcceptError] = useState("");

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
      setDetailCalendar(null);
      return;
    }
    let active = true;
    setDetailError("");
    Promise.all([
      fetchMaker(makerRouteId),
      fetchMakerCalendar(makerRouteId).catch(() => null),
    ])
      .then(([m, cal]) => {
        if (active) {
          setDetailMaker(m);
          setDetailCalendar(cal);
        }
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

  useEffect(() => {
    if (!acceptTarget) {
      setAcceptOfferings([]);
      return;
    }
    let active = true;
    fetchMaker(acceptTarget.maker_id)
      .then((m) => {
        if (active) setAcceptOfferings(m.offerings ?? []);
      })
      .catch(() => {
        if (active) setAcceptOfferings([]);
      });
    return () => {
      active = false;
    };
  }, [acceptTarget]);

  const activeConstraintChips = useMemo(() => {
    const chips: string[] = [];
    if (quantity) chips.push(`Qty ${quantity}${unit ? ` ${unit}` : ""}`);
    if (material) chips.push(`Material: ${material}`);
    if (deadlineDays) chips.push(`Deadline: ${deadlineDays}d`);
    if (budgetLkr) chips.push(`Budget: ${money(Number(budgetLkr))}`);
    if (divisible) chips.push("Split allowed");
    if (parallelStages) chips.push("Parallel stages");
    if (!strictMaterial) chips.push("Material flexible");
    return chips;
  }, [quantity, unit, material, deadlineDays, budgetLkr, divisible, parallelStages, strictMaterial]);

  const craftCategories = useMemo(() => {
    const counts = new Map<string, number>();
    for (const m of makers) {
      if (!m.craft) continue;
      counts.set(m.craft, (counts.get(m.craft) ?? 0) + 1);
    }
    const entries = Array.from(counts.entries()).sort((a, b) =>
      a[0].localeCompare(b[0]),
    );
    return [{ name: "All", count: makers.length }, ...entries.map(([name, count]) => ({ name, count }))];
  }, [makers]);

  const filteredMakers = useMemo(() => {
    if (craftFilter === "All") return makers;
    return makers.filter(
      (m) => m.craft.toLowerCase() === craftFilter.toLowerCase(),
    );
  }, [makers, craftFilter]);

  const currentBriefPayload = (overrideIdea?: string): BriefInput => ({
    idea: (overrideIdea ?? idea).trim(),
    quantity: quantity ? Number(quantity) : null,
    unit: unit.trim() || null,
    material: material.trim() || null,
    deadline_days: deadlineDays ? Number(deadlineDays) : null,
    budget_lkr: budgetLkr ? Number(budgetLkr) : null,
    divisible,
    parallel_stages: parallelStages,
    strict_material: strictMaterial,
  });

  const runBriefEvaluation = async (brief: BriefInput) => {
    setRequestError("");
    setRequestBusy(true);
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

  const handleIdeaSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!idea.trim()) return;
    await runBriefEvaluation(currentBriefPayload());
  };

  const handleApplyConstraintsModal = async (e: FormEvent) => {
    e.preventDefault();
    setConstraintsModalOpen(false);
    if (!activeRequest) {
      if (idea.trim()) {
        await runBriefEvaluation(currentBriefPayload());
      }
      return;
    }

    const updatedBrief = currentBriefPayload(
      refineNotes.trim()
        ? `${activeRequest.brief.idea} (${refineNotes.trim()})`
        : activeRequest.brief.idea,
    );
    setRequestBusy(true);
    setRequestError("");
    try {
      if (token && user?.role === "buyer" && activeRequest.id) {
        const updated = await refineRequest(token, activeRequest.id, {
          extra_notes: refineNotes,
          brief_updates: currentBriefPayload(activeRequest.brief.idea),
        });
        setRefineNotes("");
        setActiveRequest(updated);
      } else {
        const preview = await previewPlan(updatedBrief);
        setRefineNotes("");
        setActiveRequest({
          ...preview,
          trace: [...activeRequest.trace, "Refined the brief.", ...preview.trace],
        });
      }
    } catch (err) {
      setRequestError(
        err instanceof Error ? err.message : "Could not refine request.",
      );
    } finally {
      setRequestBusy(false);
    }
  };

  if (route === "sent") {
    if (!user || !token) {
      return (
        <section>
          <span className="eyebrow">Buyer portal</span>
          <h1>My enquiries</h1>
          <p className="muted-text">
            Sign in with a buyer account in the top bar to view your sent enquiries
            and saved requests.
          </p>
        </section>
      );
    }
    if (user.role !== "buyer") {
      return (
        <section>
          <span className="eyebrow">Buyer portal</span>
          <h1>My enquiries</h1>
          <p className="muted-text">
            You are signed in as a workshop ({user.maker_id}). Switch to a buyer
            account or open <a href="#worker/inbox">Client requests</a>.
          </p>
        </section>
      );
    }

    const todayIso = toIsoDateLocal(new Date());
    const defaultEndIso = addDaysIso(todayIso, 6);

    return (
      <>
        <StepIndicator
          steps={[
            "Describe idea",
            "Compare pathways",
            "Contact workshop",
            "Schedule dates",
          ]}
          activeIndex={sentEnquiries.some((e) => e.booking) ? 3 : 2}
        />
        <span className="eyebrow">Buyer portal</span>
        <h1>My enquiries</h1>
        {sentLoading && <p role="status">Loading your enquiries…</p>}
        {sentError && (
          <p role="alert" className="error-text">
            {sentError}
          </p>
        )}
        {!sentLoading && !sentEnquiries.length && (
          <section>
            <p className="muted-text">
              No enquiries sent yet. <a href="#browse">Explore the catalogue</a>
            </p>
          </section>
        )}
        {sentEnquiries.map((e) => (
          <EnquiryCard
            key={e.id}
            e={e}
            perspective="buyer"
            actions={
              e.status === "replied" && e.kind === "Quotation" && !e.booking ? (
                <button
                  type="button"
                  className="primary"
                  onClick={() => {
                    setAcceptError("");
                    setAcceptTarget(e);
                  }}
                >
                  <IconCalendar size={15} />
                  Accept Quote &amp; Schedule Dates
                </button>
              ) : undefined
            }
          />
        ))}

        {savedRequests.length > 0 && (
          <section>
            <h2>Saved custom briefs &amp; plans</h2>
            {savedRequests.map((req) => (
              <article key={req.id} className="message" style={{ marginBottom: 10 }}>
                <div className="candidate-top">
                  <small className="muted-text mono">
                    {new Date(req.updated_at).toLocaleString()} ·{" "}
                    {req.result.assessment?.status ?? "clarifying"}
                    {req.decision ? ` · ${req.decision.replace("_", " ")}` : ""}
                  </small>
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
                      setParallelStages(Boolean(req.brief.parallel_stages));
                      setStrictMaterial(req.brief.strict_material ?? true);
                      setActiveRequest(req);
                      location.hash = "browse";
                    }}
                  >
                    Reopen in planner
                    <IconArrowRight size={14} />
                  </button>
                </div>
                <h3 style={{ marginTop: 6 }}>{req.brief.idea}</h3>
              </article>
            ))}
          </section>
        )}

        <Modal
          open={acceptTarget !== null}
          title="Accept quote & schedule production dates"
          subtitle={
            acceptTarget
              ? `${acceptTarget.maker_name}${
                  acceptTarget.indicative_price_lkr !== null
                    ? ` · ${money(acceptTarget.indicative_price_lkr)}`
                    : ""
                }`
              : undefined
          }
          size="md"
          onClose={() => setAcceptTarget(null)}
        >
          {acceptTarget && (
            <form
              onSubmit={async (ev) => {
                const f = values(ev);
                if (!token || !f("start_date") || !f("end_date")) return;
                setAcceptBusy(true);
                setAcceptError("");
                try {
                  const booking = await acceptEnquiry(token, acceptTarget.id, {
                    start_date: f("start_date"),
                    end_date: f("end_date"),
                    offering_id: f("offering_id") || null,
                    reserved_units: f("reserved_units")
                      ? Number(f("reserved_units"))
                      : 0,
                    notes: f("notes"),
                  });
                  setSentEnquiries((prev) =>
                    prev.map((item) =>
                      item.id === acceptTarget.id ? { ...item, booking } : item,
                    ),
                  );
                  setAcceptTarget(null);
                } catch (err) {
                  setAcceptError(
                    err instanceof Error ? err.message : "Could not accept quote.",
                  );
                } finally {
                  setAcceptBusy(false);
                }
              }}
            >
              <div className="filters">
                <label>
                  Start date
                  <input
                    type="date"
                    name="start_date"
                    required
                    defaultValue={todayIso}
                  />
                </label>
                <label>
                  End date
                  <input
                    type="date"
                    name="end_date"
                    required
                    defaultValue={defaultEndIso}
                  />
                </label>
              </div>
              <div className="filters">
                <label>
                  Service offering (optional)
                  <select name="offering_id" defaultValue="">
                    <option value="">Workshop-wide booking</option>
                    {acceptOfferings.map((off) => (
                      <option key={off.offering_id} value={off.offering_id}>
                        {off.title} ({off.skill})
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Reserved units
                  <input
                    type="number"
                    min={0}
                    name="reserved_units"
                    defaultValue={quantity || "1"}
                  />
                </label>
              </div>
              <label>
                Scheduling notes
                <textarea
                  name="notes"
                  placeholder="Delivery milestone or agreed terms…"
                  defaultValue={
                    acceptTarget.timing ? `Timing: ${acceptTarget.timing}` : ""
                  }
                />
              </label>
              {acceptError && (
                <p role="alert" className="error-text">
                  {acceptError}
                </p>
              )}
              <div className="actions-row">
                <button className="primary" disabled={acceptBusy}>
                  {acceptBusy ? "Confirming…" : "Confirm & book dates"}
                </button>
                <button type="button" onClick={() => setAcceptTarget(null)}>
                  Cancel
                </button>
              </div>
            </form>
          )}
        </Modal>
      </>
    );
  }

  if (makerRouteId) {
    if (detailError) {
      return (
        <section>
          <a href="#browse">← Catalogue</a>
          <h1>Workshop unavailable</h1>
          <p role="alert" className="error-text">
            {detailError}
          </p>
        </section>
      );
    }
    if (!detailMaker) return <p role="status">Loading workshop…</p>;

    const studioMedia = getMakerMedia(
      detailMaker.id,
      detailMaker.craft,
      detailMaker.display_name,
    );

    const openEnquiryModal = (presetKind: EnquiryKind, workId = "") => {
      setEnquiryError("");
      setEnquiryKind(presetKind);
      setEnquiryWorkId(workId);
      setEnquiryModalOpen(true);
    };

    return (
      <>
        <StepIndicator
          steps={[
            "Describe idea",
            "Compare pathways",
            "Contact workshop",
            "Schedule dates",
          ]}
          activeIndex={2}
        />

        <section className="studio-hero studio-hero-editorial">
          <div className="studio-hero-media">
            <img src={studioMedia.cover} alt={studioMedia.alt} />
            <span className="studio-media-pill">{detailMaker.craft}</span>
          </div>

          <div className="studio-hero-content">
            <a href="#browse" className="back-link">
              ← Back to maker catalogue
            </a>

            <div className="maker-meta" style={{ marginTop: 12 }}>
              <span className="pill pill-tag">{detailMaker.craft}</span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <IconMapPin size={13} />
                {detailMaker.locality}
              </span>
            </div>

            <h1 className="studio-display-title">{detailMaker.display_name}</h1>
            <p className="studio-lead-bio">{detailMaker.bio}</p>

            {detailMaker.services && (
              <p className="muted-text" style={{ margin: "0 0 14px" }}>
                <b>Capabilities:</b> {detailMaker.services}
              </p>
            )}

            <div className="studio-stats-strip">
              <div className="studio-stat-item">
                <span className="mono">{detailMaker.works.length}</span>
                <small>Showcase {detailMaker.works.length === 1 ? "piece" : "pieces"}</small>
              </div>
              <div className="studio-stat-item">
                <span className="mono">{detailMaker.offerings?.length ?? 0}</span>
                <small>Structured offerings</small>
              </div>
              <div className="studio-stat-item">
                <span className="mono">
                  {detailMaker.capabilities.unit_price_lkr != null
                    ? money(detailMaker.capabilities.unit_price_lkr)
                    : "Custom"}
                </span>
                <small>
                  {detailMaker.capabilities.unit_price_lkr != null
                    ? `Base / ${detailMaker.capabilities.unit}`
                    : "On enquiry"}
                </small>
              </div>
            </div>

            <div className="actions-row" style={{ marginTop: 18 }}>
              <button
                type="button"
                className="primary"
                onClick={() => openEnquiryModal("Quotation")}
              >
                Request Quote
                <IconArrowRight size={14} />
              </button>
              <button
                type="button"
                onClick={() => openEnquiryModal("Information")}
              >
                Ask Question
              </button>
            </div>
          </div>
        </section>

        <div className="studio-bento-grid">
          <section>
            <h2>Service offerings &amp; capacity</h2>
            {(detailMaker.offerings?.length ?? 0) > 0 ? (
              <OfferingListSummary offerings={detailMaker.offerings ?? []} />
            ) : (
              <p className="muted-text">
                No structured offerings published yet. Send a question or quote
                request to confirm lead time and pricing.
              </p>
            )}
          </section>

          <section>
            <h2>Workshop availability calendar</h2>
            <p className="muted-text" style={{ marginTop: 0 }}>
              Live booked project spans and studio blocked dates. Open days
              remain available for new orders.
            </p>
            <BookingCalendar
              bookings={detailCalendar?.bookings ?? []}
              mode="buyer"
            />
          </section>
        </div>

        <section>
          <h2>Products and past projects ({detailMaker.works.length})</h2>
          <WorkList
            works={detailMaker.works}
            indexedTags={detailMaker.indexed_tags ?? []}
            makerCraft={detailMaker.craft}
            onEnquireWork={(work) => openEnquiryModal("Quotation", work.id)}
          />
        </section>

        <Modal
          open={enquiryModalOpen}
          title={`Contact ${detailMaker.display_name}`}
          subtitle="Send a direct information or quotation enquiry to this workshop"
          size="md"
          onClose={() => setEnquiryModalOpen(false)}
        >
          {!user || user.role !== "buyer" ? (
            <p>
              Sign in with a <b>buyer</b> account in the header bar to send an
              information or quotation request.
            </p>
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
                  setEnquiryModalOpen(false);
                  location.hash = "sent";
                } catch (err) {
                  setEnquiryError(
                    err instanceof Error ? err.message : "Could not send enquiry.",
                  );
                } finally {
                  setEnquiryBusy(false);
                }
              }}
            >
              <label>
                Request type
                <select
                  name="kind"
                  value={enquiryKind}
                  onChange={(ev) => setEnquiryKind(ev.target.value as EnquiryKind)}
                >
                  <option value="Information">Information</option>
                  <option value="Quotation">Quotation</option>
                </select>
              </label>
              <label>
                Reference work
                <select
                  name="workId"
                  value={enquiryWorkId}
                  onChange={(ev) => setEnquiryWorkId(ev.target.value)}
                >
                  <option value="">General enquiry</option>
                  {detailMaker.works.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.title} ({w.kind})
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Your custom idea
                <textarea
                  name="idea"
                  required
                  value={idea}
                  onChange={(e) => setIdea(e.target.value)}
                  placeholder="Describe dimensions, material, quantity, and target deadline…"
                />
              </label>
              {enquiryError && (
                <p role="alert" className="error-text">
                  {enquiryError}
                </p>
              )}
              <div className="actions-row">
                <button className="primary" disabled={enquiryBusy}>
                  {enquiryBusy
                    ? "Sending…"
                    : `Send ${enquiryKind.toLowerCase()} request`}
                </button>
                <button type="button" onClick={() => setEnquiryModalOpen(false)}>
                  Cancel
                </button>
              </div>
            </form>
          )}
        </Modal>
      </>
    );
  }

  return (
    <>
      <section className="hero-editorial">
        <img
          className="hero-bg-img"
          src={HERO_MEDIA.image}
          alt={HERO_MEDIA.alt}
        />
        <div className="hero-scrim" aria-hidden="true" />

        <div className="hero-inner">
          <div className="hero-head">
            <div>
              <span className="hero-eyebrow">
                <IconSparkles size={13} />
                Colombo Craft Atelier · Direct Fabrication
              </span>
              <h1 className="hero-display-title">
                Bespoke objects, <em>crafted</em> by local hands.
              </h1>
              <p className="hero-sub">
                Describe what you want made. MakeWise decomposes materials and
                skills, checks live studio capacity, and routes your brief
                directly to verified Colombo workshops.
              </p>
            </div>
            {(!user || user.role !== "buyer") && (
              <span className="hero-preview-badge">
                Preview mode · Sign in as buyer to save plans
              </span>
            )}
          </div>

          <form onSubmit={handleIdeaSubmit}>
            <div className="composer-shell">
              <div className="composer-row">
                <div className="composer-input-wrap">
                  <IconSparkles size={17} />
                  <input
                    aria-label="Describe your requirement"
                    value={idea}
                    onChange={(e) => setIdea(e.target.value)}
                    placeholder="Describe what you want made (e.g. a painted wooden display for my café wall)…"
                    required
                  />
                </div>
                <div className="actions-row composer-actions">
                  <button
                    type="button"
                    onClick={() => setConstraintsModalOpen(true)}
                  >
                    <IconSliders size={15} />
                    Constraints
                    {activeConstraintChips.length > 0
                      ? ` (${activeConstraintChips.length})`
                      : ""}
                  </button>
                  <button className="primary" disabled={requestBusy}>
                    {requestBusy ? "Evaluating…" : "Explore possible makers"}
                    <IconArrowRight size={15} />
                  </button>
                </div>
              </div>
            </div>
          </form>

          <div className="chip-row hero-scenarios">
            <small className="hero-chip-label">Try a scenario:</small>
            <button
              type="button"
              className="chip-btn hero-chip-btn"
              onClick={() => {
                setIdea("I want a painted wooden display for my café wall");
                setQuantity("");
                setUnit("");
                setMaterial("");
                setDeadlineDays("");
                setBudgetLkr("");
                setDivisible(false);
                setParallelStages(false);
                setStrictMaterial(true);
              }}
            >
              Café wall commission
            </button>
            <button
              type="button"
              className="chip-btn hero-chip-btn"
              onClick={() => {
                setIdea("200 plain cotton bags");
                setQuantity("200");
                setUnit("bag");
                setMaterial("cotton");
                setDeadlineDays("14");
                setBudgetLkr("140000");
                setDivisible(true);
                setParallelStages(false);
                setStrictMaterial(true);
              }}
            >
              200 bags · 14d (split)
            </button>
            <button
              type="button"
              className="chip-btn hero-chip-btn"
              onClick={() => {
                setIdea("I want a custom made shiny award, no resin");
                setQuantity("");
                setUnit("");
                setMaterial("");
                setDeadlineDays("15");
                setBudgetLkr("50000");
                setDivisible(false);
                setParallelStages(false);
                setStrictMaterial(true);
              }}
            >
              Custom shiny award (pathways)
            </button>
            <button
              type="button"
              className="chip-btn hero-chip-btn"
              onClick={() => {
                setIdea("200 plain cotton bags");
                setQuantity("200");
                setUnit("bag");
                setMaterial("cotton");
                setDeadlineDays("2");
                setBudgetLkr("140000");
                setDivisible(true);
                setParallelStages(false);
                setStrictMaterial(true);
              }}
            >
              200 bags · 2d (infeasible)
            </button>
          </div>

          {activeConstraintChips.length > 0 && (
            <div className="chip-row" style={{ marginTop: 10 }}>
              <small className="hero-chip-label">Active constraints:</small>
              {activeConstraintChips.map((chip) => (
                <span key={chip} className="constraint-chip hero-constraint-chip">
                  {chip}
                </span>
              ))}
            </div>
          )}
        </div>
      </section>

      <div className="step-strip">
        <StepIndicator
          steps={[
            "Describe idea",
            "Compare pathways",
            "Contact workshop",
            "Schedule dates",
          ]}
          activeIndex={activeRequest ? 1 : 0}
        />
      </div>

      {requestError && (
        <p role="alert" className="error-text" style={{ marginTop: 12 }}>
          {requestError}
        </p>
      )}

      {activeRequest && (
        <section className="assessment-section">
          <RequestAssessmentPanel
            key={
              activeRequest.id ??
              activeRequest.brief.idea + activeRequest.trace.length
            }
            record={activeRequest}
            makers={makers}
            token={token}
            canPersistBuyer={Boolean(token && user?.role === "buyer")}
            onUpdated={setActiveRequest}
            onOpenRefineModal={() => setConstraintsModalOpen(true)}
            onSelectMaker={() => {}}
          />
        </section>
      )}

      <div className="catalogue-toolbar">
        <div>
          <span className="eyebrow">Verified Studios</span>
          <h2 className="catalogue-heading">
            Curated Colombo workshops ({filteredMakers.length})
          </h2>
        </div>

        <div className="actions-row" style={{ flex: 1, justifyContent: "flex-end" }}>
          <div className="search-input-wrap" style={{ minWidth: 230, flex: "0 1 320px" }}>
            <IconSearch size={15} />
            <input
              type="search"
              aria-label="Search catalogue"
              placeholder="Search workshop, product or skill…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="segmented-bar" role="group" aria-label="Filter work type">
            {["All", "Product", "Project"].map((k) => (
              <button
                key={k}
                type="button"
                className={`seg-tab ${kind === k ? "is-active" : ""}`}
                aria-pressed={kind === k}
                onClick={() => setKind(k)}
              >
                {k}
              </button>
            ))}
          </div>
        </div>
      </div>

      {craftCategories.length > 1 && (
        <div className="craft-tabs" role="tablist" aria-label="Filter by craft discipline">
          {craftCategories.map((cat) => (
            <button
              key={cat.name}
              type="button"
              role="tab"
              aria-selected={craftFilter === cat.name}
              className={`craft-tab ${craftFilter === cat.name ? "is-active" : ""}`}
              onClick={() => setCraftFilter(cat.name)}
            >
              <span>{cat.name}</span>
              <span className="craft-tab-count">{cat.count}</span>
            </button>
          ))}
        </div>
      )}

      {makersError && (
        <p role="alert" className="error-text">
          {makersError}
        </p>
      )}
      {makersLoading && <p role="status">Loading workshops…</p>}
      {!makersLoading && !makersError && filteredMakers.length === 0 && (
        <section>
          <p className="muted-text">
            No matching workshops or work items. Try clearing your search,
            choosing another craft discipline, or switching work type.
          </p>
          {craftFilter !== "All" && (
            <button
              type="button"
              onClick={() => setCraftFilter("All")}
              style={{ marginTop: 8 }}
            >
              Show all crafts
            </button>
          )}
        </section>
      )}

      <div className="catalogue-grid">
        {filteredMakers.map((m) => {
          const media = getMakerMedia(m.id, m.craft, m.display_name);
          const primaryOffering = m.offerings?.[0];
          const priceLabel =
            primaryOffering?.unit_price_lkr != null
              ? `${money(primaryOffering.unit_price_lkr)}/${primaryOffering.unit}`
              : m.capabilities.unit_price_lkr != null
                ? `${money(m.capabilities.unit_price_lkr)}/${m.capabilities.unit}`
                : "Quote on enquiry";

          return (
            <article key={m.id} className="maker-card">
              <a
                href={"#maker/" + m.id}
                className="maker-card-media"
                aria-label={`Open ${m.display_name}`}
              >
                <img
                  className="maker-img-primary"
                  src={media.cover}
                  alt={media.alt}
                />
                <img
                  className="maker-img-hover"
                  src={media.hover}
                  alt=""
                  aria-hidden="true"
                />
                <span className="card-craft-badge">{m.craft}</span>
              </a>

              <div className="maker-card-body">
                <div className="maker-card-meta-row">
                  <span className="maker-locality">
                    <IconMapPin size={12} />
                    {m.locality}
                  </span>
                  <span className="mono maker-price">{priceLabel}</span>
                </div>

                <h3 className="maker-card-title">
                  <a href={"#maker/" + m.id}>{m.display_name}</a>
                </h3>

                <p className="maker-card-bio">{m.bio}</p>

                {m.works.length > 0 && (
                  <ul className="maker-works-preview">
                    {m.works.slice(0, 3).map((w) => (
                      <li key={w.id} className="maker-work-chip">
                        {w.title}
                      </li>
                    ))}
                  </ul>
                )}

                <div className="maker-card-foot">
                  <span className="muted-text" style={{ fontSize: 12.5 }}>
                    {m.works.length} showcase{" "}
                    {m.works.length === 1 ? "piece" : "pieces"}
                  </span>
                  <a href={"#maker/" + m.id} className="studio-link">
                    View studio <IconArrowRight size={14} />
                  </a>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      <Modal
        open={constraintsModalOpen}
        title={activeRequest ? "Refine brief & constraints" : "Brief constraints"}
        subtitle="Optional quantity, material, budget, deadline, and collaboration settings"
        size="md"
        onClose={() => setConstraintsModalOpen(false)}
      >
        <form onSubmit={handleApplyConstraintsModal}>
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
          </div>
          <div className="filters">
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={divisible}
                onChange={(e) => setDivisible(e.target.checked)}
              />
              Allow split across two workshops
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={parallelStages}
                onChange={(e) => setParallelStages(e.target.checked)}
              />
              Allow parallel multi-craft stages
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={strictMaterial}
                onChange={(e) => setStrictMaterial(e.target.checked)}
              />
              Strict material confirmation
            </label>
          </div>
          {activeRequest && (
            <label>
              Additional notes / clarifications
              <input
                value={refineNotes}
                onChange={(e) => setRefineNotes(e.target.value)}
                placeholder="e.g. 2m x 1m wall, warm natural wood and botanical artwork"
              />
            </label>
          )}
          <div className="actions-row">
            <button className="primary" disabled={requestBusy}>
              {activeRequest
                ? requestBusy
                  ? "Updating…"
                  : "Refine & recheck plan"
                : idea.trim()
                  ? "Apply & evaluate"
                  : "Save constraints"}
            </button>
            <button
              type="button"
              onClick={() => {
                setQuantity("");
                setUnit("");
                setMaterial("");
                setDeadlineDays("");
                setBudgetLkr("");
                setDivisible(false);
                setParallelStages(false);
                setStrictMaterial(true);
                setRefineNotes("");
              }}
            >
              Reset
            </button>
            <button type="button" onClick={() => setConstraintsModalOpen(false)}>
              Close
            </button>
          </div>
        </form>
      </Modal>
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
  const [bookings, setBookings] = useState<BookingSpec[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  const [editProfileOpen, setEditProfileOpen] = useState(false);
  const [addOfferingOpen, setAddOfferingOpen] = useState(false);
  const [newOfferingKind, setNewOfferingKind] = useState<OfferingKind>("rate");
  const [editingOffering, setEditingOffering] = useState<OfferingSpec | null>(null);

  const [addWorkOpen, setAddWorkOpen] = useState(false);
  const [editingWork, setEditingWork] = useState<ShowcaseWork | null>(null);

  const [blockModalOpen, setBlockModalOpen] = useState(false);
  const [blockDefaultDate, setBlockDefaultDate] = useState(() =>
    toIsoDateLocal(new Date()),
  );
  const [managingBooking, setManagingBooking] = useState<BookingSpec | null>(null);

  const [replyTarget, setReplyTarget] = useState<EnquiryRecord | null>(null);
  const [modalBusy, setModalBusy] = useState(false);

  const refreshProfile = async (tok: string) => {
    const fresh = await fetchMyMakerProfile(tok);
    setMaker(fresh);
    return fresh;
  };

  const refreshBookings = async (tok: string) => {
    const fresh = await listMyBookings(tok);
    setBookings(fresh);
    return fresh;
  };

  useEffect(() => {
    if (!token || user?.role !== "maker") return;
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([
      fetchMyMakerProfile(token),
      fetchMyEnquiries(token),
      listMyBookings(token),
    ])
      .then(([profile, enquiries, myBookings]) => {
        if (active) {
          setMaker(profile);
          setInbox(enquiries);
          setBookings(myBookings);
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
        <span className="eyebrow">Workshop studio</span>
        <h1>Workshop workspace</h1>
        <p className="muted-text">
          Sign in with a workshop maker account in the header bar to manage your
          profile, showcase, availability calendar, and client requests.
        </p>
      </section>
    );
  }
  if (user.role !== "maker") {
    return (
      <section>
        <span className="eyebrow">Workshop studio</span>
        <h1>Workshop workspace</h1>
        <p className="muted-text">
          You are signed in as a buyer. Switch to a workshop account to edit
          showcase items or reply to client requests.
        </p>
      </section>
    );
  }

  const activeBookingCount = bookings.filter(
    (b) =>
      b.status === "accepted" ||
      b.status === "in_progress" ||
      b.status === "blocked",
  ).length;

  return (
    <>
      <div className="panel-head" style={{ marginBottom: 14 }}>
        <div>
          <span className="eyebrow">Verified workshop studio</span>
          <h1 style={{ margin: 0 }}>{maker?.display_name ?? user.maker_id}</h1>
        </div>
        <nav className="segmented-bar" aria-label="Workshop sections">
          <a
            href="#worker/profile"
            className="seg-tab"
            aria-current={tab === "profile" ? "page" : undefined}
          >
            <IconHammer size={14} />
            Profile
          </a>
          <a
            href="#worker/showcase"
            className="seg-tab"
            aria-current={tab === "showcase" ? "page" : undefined}
          >
            <IconPackage size={14} />
            Products &amp; projects
          </a>
          <a
            href="#worker/calendar"
            className="seg-tab"
            aria-current={tab === "calendar" ? "page" : undefined}
          >
            <IconCalendar size={14} />
            Calendar
            <span className="tab-count">{activeBookingCount}</span>
          </a>
          <a
            href="#worker/inbox"
            className="seg-tab"
            aria-current={tab === "inbox" ? "page" : undefined}
          >
            <IconInbox size={14} />
            Client requests
            <span className="tab-count">{inbox.length}</span>
          </a>
        </nav>
      </div>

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
              <div className="panel-head">
                <div>
                  <h2 style={{ marginBottom: 4 }}>{maker.display_name}</h2>
                  <p className="muted-text" style={{ margin: 0 }}>
                    {maker.craft} · {maker.locality}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setError("");
                    setEditProfileOpen(true);
                  }}
                >
                  <IconEdit />
                  Edit Studio Profile
                </button>
              </div>
              <p style={{ marginTop: 12 }}>{maker.bio}</p>
              {maker.services && (
                <p className="muted-text">
                  <b>Services:</b> {maker.services}
                </p>
              )}

              <hr
                style={{
                  margin: "22px 0",
                  border: 0,
                  borderTop: "1px solid var(--border)",
                }}
              />

              <div className="panel-head" style={{ marginBottom: 14 }}>
                <h3 style={{ margin: 0 }}>
                  Service offerings &amp; capacity ({maker.offerings?.length ?? 0})
                </h3>
                <button
                  type="button"
                  className="primary"
                  onClick={() => {
                    setError("");
                    setNewOfferingKind("rate");
                    setAddOfferingOpen(true);
                  }}
                >
                  <IconPlus />
                  Add Offering
                </button>
              </div>
              <OfferingListSummary
                offerings={maker.offerings ?? []}
                onEditOffering={(off) => {
                  setError("");
                  setEditingOffering(off);
                }}
              />
            </>
          ) : tab === "showcase" ? (
            <>
              <div className="panel-head" style={{ marginBottom: 16 }}>
                <h2 style={{ margin: 0 }}>
                  Products and projects ({maker.works.length})
                </h2>
                <button
                  type="button"
                  className="primary"
                  onClick={() => {
                    setError("");
                    setAddWorkOpen(true);
                  }}
                >
                  <IconPlus />
                  Add Portfolio Work
                </button>
              </div>
              <WorkList
                works={maker.works}
                indexedTags={maker.indexed_tags ?? []}
                makerCraft={maker.craft}
                editable
                onEditWork={(work) => {
                  setError("");
                  setEditingWork(work);
                }}
              />
            </>
          ) : tab === "calendar" ? (
            <>
              <div className="panel-head" style={{ marginBottom: 14 }}>
                <div>
                  <h2 style={{ marginBottom: 4 }}>
                    Availability &amp; project calendar
                  </h2>
                  <p className="muted-text" style={{ margin: 0 }}>
                    Accepted client orders and studio blocked dates dynamically
                    reduce open production capacity in buyer discovery.
                  </p>
                </div>
                <button
                  type="button"
                  className="primary"
                  onClick={() => {
                    setError("");
                    setBlockDefaultDate(toIsoDateLocal(new Date()));
                    setBlockModalOpen(true);
                  }}
                >
                  <IconPlus />
                  Block Calendar Dates
                </button>
              </div>

              <BookingCalendar
                bookings={bookings}
                mode="maker"
                onClickOpenDay={(isoDate) => {
                  setError("");
                  setBlockDefaultDate(isoDate);
                  setBlockModalOpen(true);
                }}
                onSelectBooking={(item: CalendarBookingItem) => {
                  const full = bookings.find(
                    (b) => b.booking_id === item.booking_id,
                  );
                  if (full) setManagingBooking(full);
                }}
              />

              <hr
                style={{
                  margin: "22px 0",
                  border: 0,
                  borderTop: "1px solid var(--border)",
                }}
              />
              <h3>Scheduled projects &amp; blocked spans ({bookings.length})</h3>
              {bookings.length === 0 ? (
                <p className="muted-text">
                  No scheduled bookings or blocked dates yet. Click any open day
                  above to block studio dates.
                </p>
              ) : (
                <div className="candidates" style={{ marginTop: 10 }}>
                  {bookings.map((bk) => (
                    <article key={bk.booking_id} className="candidate-card">
                      <div className="candidate-top">
                        <div className="actions-row">
                          <strong className="mono">
                            {bk.start_date} → {bk.end_date}
                          </strong>
                          <span className={`pill pill-${bk.status}`}>
                            {bk.status.replace("_", " ")}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => setManagingBooking(bk)}
                        >
                          Manage
                        </button>
                      </div>
                      <p className="muted-text" style={{ marginBottom: 0 }}>
                        {bk.reserved_units > 0
                          ? `Reserved units: ${bk.reserved_units}`
                          : "Full-day studio reservation"}
                        {bk.notes ? ` · ${bk.notes}` : ""}
                      </p>
                    </article>
                  ))}
                </div>
              )}
            </>
          ) : (
            <>
              <h2>Client requests ({inbox.length})</h2>
              {!inbox.length && (
                <p className="muted-text">No enquiries for this workshop yet.</p>
              )}
              {inbox.map((e) => (
                <EnquiryCard
                  key={e.id}
                  e={e}
                  perspective="maker"
                  actions={
                    e.status !== "replied" ? (
                      <button
                        type="button"
                        className="primary"
                        onClick={() => {
                          setError("");
                          setReplyTarget(e);
                        }}
                      >
                        Reply to Client
                        <IconArrowRight size={14} />
                      </button>
                    ) : undefined
                  }
                />
              ))}
            </>
          )}
        </section>
      )}

      {/* Edit Studio Profile Modal */}
      <Modal
        open={editProfileOpen && maker !== null}
        title="Edit studio profile"
        subtitle="Changes update public catalogue details and re-index portfolio tags"
        size="md"
        onClose={() => setEditProfileOpen(false)}
      >
        {maker && (
          <form
            onSubmit={async (e) => {
              const f = values(e);
              if (!f("display_name") || !token) return;
              setModalBusy(true);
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
                setEditProfileOpen(false);
              } catch (err) {
                setError(
                  err instanceof Error ? err.message : "Failed to save profile.",
                );
              } finally {
                setModalBusy(false);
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
              Workshop bio &amp; capabilities
              <textarea required name="bio" defaultValue={maker.bio} />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Saving…" : "Save profile"}
              </button>
              <button type="button" onClick={() => setEditProfileOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Add Service Offering Modal */}
      <Modal
        open={addOfferingOpen && maker !== null}
        title="Add service offering"
        subtitle="Declare daily throughput rates or custom estimated lead-time ranges"
        size="lg"
        onClose={() => setAddOfferingOpen(false)}
      >
        {maker && (
          <form
            onSubmit={async (ev) => {
              const f = values(ev);
              if (!f("title") || !f("skill") || !token) return;
              setModalBusy(true);
              setError("");
              setSavedMsg("");
              try {
                const created = await createMyOffering(token, {
                  title: f("title"),
                  offering_kind: newOfferingKind,
                  skill: f("skill"),
                  material: f("material") || null,
                  unit: f("unit") || "piece",
                  daily_rate:
                    newOfferingKind === "rate" && f("daily_rate")
                      ? Number(f("daily_rate"))
                      : null,
                  available_units: f("available_units")
                    ? Number(f("available_units"))
                    : null,
                  booked_days: f("booked_days") ? Number(f("booked_days")) : 0,
                  booked_units: f("booked_units") ? Number(f("booked_units")) : 0,
                  capacity_confirmed: f("capacity_confirmed") !== "false",
                  lead_days_min: f("lead_days_min")
                    ? Number(f("lead_days_min"))
                    : null,
                  lead_days_max: f("lead_days_max")
                    ? Number(f("lead_days_max"))
                    : null,
                  unit_price_lkr: f("unit_price_lkr")
                    ? Number(f("unit_price_lkr"))
                    : null,
                  est_note: f("est_note") || null,
                });
                await refreshProfile(token);
                setSavedMsg(
                  `Added offering "${created.title}" and synced index tags.`,
                );
                setAddOfferingOpen(false);
              } catch (err) {
                setError(
                  err instanceof Error
                    ? err.message
                    : "Failed to create offering.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <div className="filters">
              <label>
                Offering title
                <input
                  required
                  name="title"
                  placeholder="e.g. Engraved acrylic award trophies"
                />
              </label>
              <label>
                Capacity mode
                <select
                  name="offering_kind"
                  value={newOfferingKind}
                  onChange={(ev) =>
                    setNewOfferingKind(ev.target.value as OfferingKind)
                  }
                >
                  <option value="rate">Daily rate (units/day)</option>
                  <option value="custom_est">Custom est range (days est)</option>
                </select>
              </label>
              <label>
                Primary skill
                <input
                  required
                  name="skill"
                  defaultValue={maker.capabilities.skill || maker.craft}
                />
              </label>
              <label>
                Material
                <input
                  name="material"
                  defaultValue={maker.capabilities.material ?? ""}
                  placeholder="e.g. acrylic"
                />
              </label>
              <label>
                Unit
                <input
                  required
                  name="unit"
                  defaultValue={maker.capabilities.unit || "piece"}
                />
              </label>
              {newOfferingKind === "rate" && (
                <label>
                  Units per day
                  <input
                    type="number"
                    min={1}
                    name="daily_rate"
                    placeholder="e.g. 100"
                  />
                </label>
              )}
              <label>
                Max batch units (optional)
                <input
                  type="number"
                  min={0}
                  name="available_units"
                  placeholder="e.g. 1000"
                />
              </label>
              <label>
                Booked days
                <input type="number" min={0} name="booked_days" defaultValue={0} />
              </label>
              <label>
                Booked units
                <input type="number" min={0} name="booked_units" defaultValue={0} />
              </label>
              <label>
                Slot confirmation
                <select name="capacity_confirmed" defaultValue="true">
                  <option value="true">Confirmed open slots</option>
                  <option value="false">Unconfirmed / tentative</option>
                </select>
              </label>
              <label>
                Min lead days {newOfferingKind === "custom_est" ? "(est)" : ""}
                <input
                  type="number"
                  min={0}
                  name="lead_days_min"
                  placeholder="e.g. 5"
                />
              </label>
              <label>
                Max lead days {newOfferingKind === "custom_est" ? "(est)" : ""}
                <input
                  type="number"
                  min={0}
                  name="lead_days_max"
                  placeholder="e.g. 12"
                />
              </label>
              <label>
                Unit price (LKR, optional)
                <input
                  type="number"
                  min={0}
                  name="unit_price_lkr"
                  placeholder="e.g. 2500"
                />
              </label>
            </div>
            <label>
              Capacity / estimation note
              <input
                name="est_note"
                placeholder="e.g. 100/day steady output, or depends on engraving detail"
              />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Adding…" : "Add offering"}
              </button>
              <button type="button" onClick={() => setAddOfferingOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Edit Service Offering Modal */}
      <Modal
        open={editingOffering !== null}
        title={editingOffering ? `Edit ${editingOffering.title}` : "Edit offering"}
        size="lg"
        onClose={() => setEditingOffering(null)}
      >
        {editingOffering && (
          <form
            onSubmit={async (ev) => {
              const f = values(ev);
              if (!token) return;
              setModalBusy(true);
              setError("");
              setSavedMsg("");
              try {
                await updateMyOffering(token, editingOffering.offering_id, {
                  title: f("title") || undefined,
                  daily_rate: f("daily_rate") ? Number(f("daily_rate")) : null,
                  available_units: f("available_units")
                    ? Number(f("available_units"))
                    : null,
                  booked_days: f("booked_days") ? Number(f("booked_days")) : 0,
                  booked_units: f("booked_units") ? Number(f("booked_units")) : 0,
                  capacity_confirmed: f("capacity_confirmed") !== "false",
                  lead_days_min: f("lead_days_min")
                    ? Number(f("lead_days_min"))
                    : null,
                  lead_days_max: f("lead_days_max")
                    ? Number(f("lead_days_max"))
                    : null,
                  unit_price_lkr: f("unit_price_lkr")
                    ? Number(f("unit_price_lkr"))
                    : null,
                  est_note: f("est_note") || null,
                });
                await refreshProfile(token);
                setSavedMsg(`Updated offering "${editingOffering.title}".`);
                setEditingOffering(null);
              } catch (err) {
                setError(
                  err instanceof Error
                    ? err.message
                    : "Failed to update offering.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <div className="filters">
              <label>
                Title
                <input name="title" defaultValue={editingOffering.title} />
              </label>
              {editingOffering.offering_kind === "rate" && (
                <label>
                  Daily rate ({editingOffering.unit}s/day)
                  <input
                    type="number"
                    min={1}
                    name="daily_rate"
                    defaultValue={editingOffering.daily_rate ?? ""}
                  />
                </label>
              )}
              <label>
                Max units (optional)
                <input
                  type="number"
                  min={0}
                  name="available_units"
                  defaultValue={editingOffering.available_units ?? ""}
                />
              </label>
              <label>
                Booked days
                <input
                  type="number"
                  min={0}
                  name="booked_days"
                  defaultValue={editingOffering.booked_days ?? 0}
                />
              </label>
              <label>
                Booked units
                <input
                  type="number"
                  min={0}
                  name="booked_units"
                  defaultValue={editingOffering.booked_units ?? 0}
                />
              </label>
              <label>
                Slot confirmation
                <select
                  name="capacity_confirmed"
                  defaultValue={
                    editingOffering.capacity_confirmed ? "true" : "false"
                  }
                >
                  <option value="true">Confirmed open slots</option>
                  <option value="false">Unconfirmed / tentative</option>
                </select>
              </label>
              <label>
                Min days (est)
                <input
                  type="number"
                  min={0}
                  name="lead_days_min"
                  defaultValue={editingOffering.lead_days_min ?? ""}
                />
              </label>
              <label>
                Max days (est)
                <input
                  type="number"
                  min={0}
                  name="lead_days_max"
                  defaultValue={editingOffering.lead_days_max ?? ""}
                />
              </label>
              <label>
                Unit price (LKR)
                <input
                  type="number"
                  min={0}
                  name="unit_price_lkr"
                  defaultValue={editingOffering.unit_price_lkr ?? ""}
                />
              </label>
            </div>
            <label>
              Estimation / batch note
              <input name="est_note" defaultValue={editingOffering.est_note ?? ""} />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Saving…" : "Save offering"}
              </button>
              <button type="button" onClick={() => setEditingOffering(null)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Add Portfolio Work Modal */}
      <Modal
        open={addWorkOpen}
        title="Add portfolio work"
        subtitle="Publishing a product or project runs write-time tag indexing automatically"
        size="md"
        onClose={() => setAddWorkOpen(false)}
      >
        <form
          onSubmit={async (e) => {
            const f = values(e);
            if (!f("title") || !f("description") || !token) return;
            setModalBusy(true);
            setError("");
            setSavedMsg("");
            try {
              const created = await addMyMakerWork(token, {
                kind: f("kind") as WorkKind,
                title: f("title"),
                description: f("description"),
              });
              await refreshProfile(token);
              setSavedMsg(
                `Published "${created.title}" and extracted portfolio tags.`,
              );
              setAddWorkOpen(false);
            } catch (err) {
              setError(
                err instanceof Error ? err.message : "Failed to publish work.",
              );
            } finally {
              setModalBusy(false);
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
            <input required name="title" placeholder="e.g. Custom acrylic trophy" />
          </label>
          <label>
            Work description
            <textarea
              required
              name="description"
              placeholder="Describe materials, fabrication techniques, and finish…"
            />
          </label>
          <div className="actions-row">
            <button className="primary" disabled={modalBusy}>
              {modalBusy ? "Publishing…" : "Publish & index tags"}
            </button>
            <button type="button" onClick={() => setAddWorkOpen(false)}>
              Cancel
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit Portfolio Work Modal */}
      <Modal
        open={editingWork !== null}
        title={editingWork ? `Edit "${editingWork.title}"` : "Edit work"}
        subtitle="Saving invalidates stale tags via source_hash and re-indexes"
        size="md"
        onClose={() => setEditingWork(null)}
      >
        {editingWork && (
          <form
            onSubmit={async (ev) => {
              const f = values(ev);
              if (!f("title") || !f("description") || !token) return;
              setModalBusy(true);
              setError("");
              setSavedMsg("");
              try {
                await updateMyMakerWork(token, editingWork.id, {
                  kind: f("kind") as WorkKind,
                  title: f("title"),
                  description: f("description"),
                });
                await refreshProfile(token);
                setSavedMsg("Work updated and portfolio skill tags re-indexed.");
                setEditingWork(null);
              } catch (err) {
                setError(
                  err instanceof Error ? err.message : "Failed to update work.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <label>
              Type
              <select name="kind" defaultValue={editingWork.kind}>
                <option value="Product">Product</option>
                <option value="Project">Project</option>
              </select>
            </label>
            <label>
              Title
              <input required name="title" defaultValue={editingWork.title} />
            </label>
            <label>
              Description
              <textarea
                required
                name="description"
                defaultValue={editingWork.description}
              />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Re-indexing…" : "Save & re-index"}
              </button>
              <button type="button" onClick={() => setEditingWork(null)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Block Calendar Dates Modal */}
      <Modal
        open={blockModalOpen && maker !== null}
        title="Block studio calendar dates"
        subtitle="Mark busy periods or maintenance days to reduce open capacity automatically"
        size="md"
        onClose={() => setBlockModalOpen(false)}
      >
        {maker && (
          <form
            key={blockDefaultDate}
            onSubmit={async (ev) => {
              const f = values(ev);
              if (!token || !f("start_date") || !f("end_date")) return;
              setModalBusy(true);
              setError("");
              setSavedMsg("");
              try {
                await createMyBooking(token, {
                  offering_id: f("offering_id") || null,
                  start_date: f("start_date"),
                  end_date: f("end_date"),
                  reserved_units: f("reserved_units")
                    ? Number(f("reserved_units"))
                    : 0,
                  status: "blocked",
                  notes: f("notes"),
                });
                await refreshBookings(token);
                setSavedMsg(
                  `Blocked dates ${f("start_date")} → ${f("end_date")}.`,
                );
                setBlockModalOpen(false);
              } catch (err) {
                setError(
                  err instanceof Error ? err.message : "Failed to block dates.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <div className="filters">
              <label>
                Start date
                <input
                  type="date"
                  required
                  name="start_date"
                  defaultValue={blockDefaultDate}
                />
              </label>
              <label>
                End date
                <input
                  type="date"
                  required
                  name="end_date"
                  defaultValue={blockDefaultDate}
                />
              </label>
            </div>
            <div className="filters">
              <label>
                Offering scope
                <select name="offering_id" defaultValue="">
                  <option value="">Entire workshop</option>
                  {(maker.offerings ?? []).map((off) => (
                    <option key={off.offering_id} value={off.offering_id}>
                      {off.title}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Committed units (optional)
                <input
                  type="number"
                  min={0}
                  name="reserved_units"
                  defaultValue={0}
                />
              </label>
            </div>
            <label>
              Reason / internal note
              <input
                name="notes"
                placeholder="e.g. Kiln maintenance or offline commission"
              />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Blocking…" : "Block dates"}
              </button>
              <button type="button" onClick={() => setBlockModalOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Manage Existing Booking / Block Modal */}
      <Modal
        open={managingBooking !== null}
        title="Manage scheduled booking"
        subtitle={
          managingBooking
            ? `${managingBooking.start_date} → ${managingBooking.end_date}`
            : undefined
        }
        size="md"
        onClose={() => setManagingBooking(null)}
      >
        {managingBooking && (
          <form
            onSubmit={async (ev) => {
              const f = values(ev);
              if (!token) return;
              setModalBusy(true);
              setError("");
              setSavedMsg("");
              try {
                await updateMyBooking(token, managingBooking.booking_id, {
                  start_date: f("start_date") || undefined,
                  end_date: f("end_date") || undefined,
                  reserved_units: f("reserved_units")
                    ? Number(f("reserved_units"))
                    : 0,
                  status: f("status") as BookingStatus,
                  notes: f("notes"),
                });
                await refreshBookings(token);
                setSavedMsg("Updated booking schedule.");
                setManagingBooking(null);
              } catch (err) {
                setError(
                  err instanceof Error
                    ? err.message
                    : "Failed to update booking.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <div className="filters">
              <label>
                Start date
                <input
                  type="date"
                  required
                  name="start_date"
                  defaultValue={managingBooking.start_date}
                />
              </label>
              <label>
                End date
                <input
                  type="date"
                  required
                  name="end_date"
                  defaultValue={managingBooking.end_date}
                />
              </label>
            </div>
            <div className="filters">
              <label>
                Status
                <select name="status" defaultValue={managingBooking.status}>
                  <option value="accepted">Accepted</option>
                  <option value="in_progress">In progress</option>
                  <option value="completed">Completed</option>
                  <option value="blocked">Studio blocked</option>
                  <option value="cancelled">Cancelled (release dates)</option>
                </select>
              </label>
              <label>
                Reserved units
                <input
                  type="number"
                  min={0}
                  name="reserved_units"
                  defaultValue={managingBooking.reserved_units}
                />
              </label>
            </div>
            <label>
              Notes
              <input name="notes" defaultValue={managingBooking.notes} />
            </label>
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Saving…" : "Save changes"}
              </button>
              <button type="button" onClick={() => setManagingBooking(null)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Reply to Client Enquiry Modal */}
      <Modal
        open={replyTarget !== null}
        title={
          replyTarget
            ? `Reply to ${replyTarget.sender_label}`
            : "Reply to client"
        }
        subtitle={
          replyTarget ? `${replyTarget.kind} · ${replyTarget.idea}` : undefined
        }
        size="md"
        onClose={() => setReplyTarget(null)}
      >
        {replyTarget && (
          <form
            onSubmit={async (event) => {
              const f = values(event);
              if (!f("reply_text") || !token) return;
              setModalBusy(true);
              setError("");
              try {
                const priceRaw = f("indicative_price_lkr");
                const updated = await replyToEnquiry(token, replyTarget.id, {
                  reply_text: f("reply_text"),
                  indicative_price_lkr: priceRaw ? Number(priceRaw) : null,
                  terms: f("terms"),
                  timing: f("timing"),
                });
                setInbox((prev) =>
                  prev.map((x) => (x.id === replyTarget.id ? updated : x)),
                );
                setSavedMsg("Reply sent to buyer.");
                setReplyTarget(null);
              } catch (err) {
                setError(
                  err instanceof Error ? err.message : "Could not send reply.",
                );
              } finally {
                setModalBusy(false);
              }
            }}
          >
            <label>
              Reply to buyer
              <textarea
                name="reply_text"
                required
                placeholder="Confirm feasibility, sample details, or next steps…"
              />
            </label>
            {replyTarget.kind === "Quotation" && (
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
                  <input name="timing" placeholder="e.g. 10 working days" />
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
            <div className="actions-row">
              <button className="primary" disabled={modalBusy}>
                {modalBusy ? "Sending…" : "Send reply"}
              </button>
              <button type="button" onClick={() => setReplyTarget(null)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}

function computeGini(valuesList: number[]): number {
  const n = valuesList.length;
  const sum = valuesList.reduce((a, b) => a + b, 0);
  if (n === 0 || sum === 0) return 0;
  let diffSum = 0;
  for (let i = 0; i < n; i += 1) {
    for (let j = 0; j < n; j += 1) {
      diffSum += Math.abs(valuesList[i] - valuesList[j]);
    }
  }
  return diffSum / (2 * n * sum);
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
        <span className="eyebrow">Marketplace telemetry</span>
        <h1>Outcomes &amp; qualified exposure</h1>
        <p role="alert" className="error-text">
          {error}
        </p>
      </section>
    );
  }
  if (!data) return <p role="status">Loading outcome counts…</p>;

  const gini = computeGini(
    data.maker_exposure.map((m) => m.candidate_appearances),
  );
  const balancePct = Math.round((1 - gini) * 100);
  const enquiryRate =
    data.total_requests > 0
      ? Math.round((data.enquiries_sent / data.total_requests) * 100)
      : 0;
  const replyRate =
    data.enquiries_sent > 0
      ? Math.round((data.enquiries_replied / data.enquiries_sent) * 100)
      : 0;

  return (
    <>
      <span className="eyebrow">Marketplace telemetry</span>
      <h1>Outcomes &amp; qualified exposure</h1>
      <p className="muted-text">
        Recorded prototype counts across stored briefs, simulated decisions, and
        two-sided enquiries (no real commercial orders are claimed).
      </p>
      <div className="kpi-grid" style={{ marginTop: 18 }}>
        <section className="kpi-card">
          <small className="muted-text">Conversion funnel</small>
          <strong className="big-metric">
            {data.total_requests} → {data.enquiries_sent} →{" "}
            {data.enquiries_replied}
          </strong>
          <div className="progress-bar-track">
            <div
              className="progress-bar-fill"
              style={{ width: `${Math.min(100, enquiryRate)}%` }}
            />
          </div>
          <p className="muted-text" style={{ margin: 0 }}>
            Brief→Enquiry: <span className="mono">{enquiryRate}%</span> ·
            Enquiry→Reply: <span className="mono">{replyRate}%</span>
          </p>
          <p className="muted-text" style={{ marginTop: 6, marginBottom: 0 }}>
            <small>
              Feasible: {data.feasible_count} · Confirm:{" "}
              {data.needs_confirmation_count} · Infeasible: {data.infeasible_count}{" "}
              · Clarifying: {data.clarifying_count}
            </small>
          </p>
        </section>

        <section className="kpi-card">
          <small className="muted-text">Estimated vs. confirmed plans</small>
          <strong className="big-metric">
            {data.estimated_count ?? 0} est · {data.confirmed_count ?? 0}{" "}
            confirmed
          </strong>
          <p className="muted-text" style={{ margin: 0 }}>
            Simulated decisions — Approved:{" "}
            <span className="mono">{data.simulated_approved}</span> · Quote
            requested:{" "}
            <span className="mono">{data.simulated_quote_requested}</span>
          </p>
        </section>

        <section className="kpi-card">
          <small className="muted-text">Exposure balance (Gini)</small>
          <strong className="big-metric">Gini {gini.toFixed(2)}</strong>
          <div className="progress-bar-track">
            <div
              className="progress-bar-fill is-accent"
              style={{ width: `${balancePct}%` }}
            />
          </div>
          <p className="muted-text" style={{ margin: 0 }}>
            Balance index: <span className="mono">{balancePct}%</span> (0.00 =
            equal exposure across {data.maker_exposure.length} studios)
          </p>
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
                  <td className="mono">{m.candidate_appearances}</td>
                  <td className="mono">{m.assigned_plans}</td>
                  <td className="mono">{m.enquiries_received}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
