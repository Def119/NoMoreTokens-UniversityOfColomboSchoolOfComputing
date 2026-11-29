const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export type WorkKind = "Product" | "Project";
export type EnquiryKind = "Information" | "Quotation";
export type DecisionType = "quote_requested" | "approved";
export type OfferingKind = "rate" | "custom_est";
export type BookingStatus =
  | "accepted"
  | "in_progress"
  | "completed"
  | "cancelled"
  | "blocked";

export type BookingSpec = {
  booking_id: string;
  maker_id: string;
  offering_id: string | null;
  request_id: string | null;
  enquiry_id: string | null;
  buyer_uid: string | null;
  start_date: string;
  end_date: string;
  reserved_units: number;
  status: BookingStatus;
  notes: string;
  created_at: string | null;
};

export type PublicCalendarSlot = {
  booking_id: string;
  maker_id: string;
  offering_id: string | null;
  start_date: string;
  end_date: string;
  reserved_units: number;
  status: "accepted" | "in_progress" | "blocked";
  label: string;
};

export type MakerCalendarOut = {
  maker_id: string;
  display_name: string;
  bookings: PublicCalendarSlot[];
};

export type OfferingSpec = {
  offering_id: string;
  maker_id: string;
  title: string;
  offering_kind: OfferingKind;
  skill: string;
  material: string | null;
  unit: string;
  daily_rate: number | null;
  available_units: number | null;
  booked_days: number;
  booked_units: number;
  capacity_confirmed: boolean;
  lead_days_min: number | null;
  lead_days_max: number | null;
  unit_price_lkr: number | null;
  est_note: string | null;
};

export type IndexedTag = {
  maker_id: string;
  item_id: string;
  domain: string;
  skills: string[];
  materials: string[];
  keywords: string[];
  evidence_quotes: string[];
  source_hash: string;
};

export type PathwaySpec = {
  pathway_id: string;
  label: string;
  material: string | null;
  required_skills: string[];
  covered_skills: string[];
  uncovered_skills: string[];
  coverage_ratio: number;
  candidate_ids: string[];
  substitutions?: string[];
  requires_buyer_approval?: boolean;
};

export type RejectionReason = {
  maker_id: string;
  code: string;
  reason: string;
};

export type PathwayOption = {
  pathway_id: string;
  label: string;
  material: string | null;
  required_skills: string[];
  covered_skills: string[];
  uncovered_skills: string[];
  coverage_ratio: number;
  status: "feasible" | "infeasible" | "needs_confirmation";
  plan_type: "single" | "split" | "collaboration" | null;
  assignments: Assignment[];
  indicative_total_lkr: number | null;
  is_estimated: boolean;
  estimated_days_range: [number, number] | null;
  reasons: string[];
  gaps: string[];
  exclusions: RejectionReason[];
  substitutions?: string[];
  requires_buyer_approval?: boolean;
};

export type AuthMe = {
  uid: string;
  email: string | null;
  role: "buyer" | "maker";
  maker_id: string | null;
  auth_mode: "firebase" | "local_dev";
};

export type DevAccountOption = {
  uid: string;
  token: string;
  role: "buyer" | "maker";
  label: string;
  maker_id: string | null;
};

export type ShowcaseWork = {
  id: string;
  maker_id: string;
  kind: WorkKind;
  title: string;
  description: string;
};

export type MakerPublic = {
  id: string;
  display_name: string;
  craft: string;
  locality: string;
  services: string;
  bio: string;
  capabilities: {
    skill: string;
    material: string | null;
    unit: string;
    available_units: number | null;
    lead_days: number | null;
    unit_price_lkr: number | null;
  };
  works: ShowcaseWork[];
  offerings?: OfferingSpec[];
  indexed_tags?: IndexedTag[];
};

export type BriefInput = {
  idea: string;
  quantity?: number | null;
  unit?: string | null;
  material?: string | null;
  deadline_days?: number | null;
  budget_lkr?: number | null;
  divisible?: boolean;
  parallel_stages?: boolean;
  strict_material?: boolean;
};

export type Candidate = {
  maker_id: string;
  evidence_ids: string[];
  reason: string;
  missing: string[];
  score_breakdown?: Record<string, number> | null;
  history_alignment_score?: number | null;
  matched_project_count?: number;
  matched_evidence_titles?: string[];
  pathway_id?: string | null;
};

export type Assignment = {
  maker_id: string;
  quantity: number | null;
  task: string | null;
};

export type Assessment = {
  status: "feasible" | "infeasible" | "needs_confirmation";
  plan_type: "single" | "split" | "collaboration" | null;
  assignments: Assignment[];
  indicative_total_lkr: number | null;
  reasons: string[];
  gaps: string[];
  is_estimated?: boolean;
  estimated_days_range?: [number, number] | null;
  selectable_options?: PathwayOption[];
  uncovered_tasks?: string[];
  exclusions?: RejectionReason[];
  selected_pathway_id?: string | null;
  substitutions?: string[];
  requires_buyer_approval?: boolean;
};

export type PlanPreview = {
  brief: BriefInput;
  result: {
    questions: string[];
    candidates: Candidate[];
    assessment: Assessment | null;
    mode: string;
    pathways?: PathwaySpec[];
    decomposed_skills?: string[];
    uncovered_tasks?: string[];
    exclusions?: string[];
    agent_messages?: Array<Record<string, unknown>>;
  };
  trace: string[];
};

export type RequestRecord = PlanPreview & {
  id: string;
  buyer_uid: string;
  decision: DecisionType | null;
  created_at: string;
  updated_at: string;
};

export type EnquiryRecord = {
  id: string;
  maker_id: string;
  maker_name: string;
  sender_label: string;
  kind: EnquiryKind;
  idea: string;
  work_id: string | null;
  work_title: string | null;
  request_id: string | null;
  status: "sent" | "replied";
  reply_text: string;
  indicative_price_lkr: number | null;
  terms: string;
  timing: string;
  created_at: string;
  replied_at: string | null;
  booking?: BookingSpec | null;
};

export type HealthInfo = {
  status: string;
  auth_mode: "firebase" | "local_dev";
  storage_mode: "postgres" | "memory";
  model_provider: string;
};

export type MakerExposure = {
  maker_id: string;
  display_name: string;
  craft: string;
  candidate_appearances: number;
  assigned_plans: number;
  enquiries_received: number;
};

export type OutcomeSummary = {
  total_requests: number;
  feasible_count: number;
  needs_confirmation_count: number;
  infeasible_count: number;
  clarifying_count: number;
  simulated_quote_requested: number;
  simulated_approved: number;
  enquiries_sent: number;
  enquiries_replied: number;
  estimated_count?: number;
  confirmed_count?: number;
  maker_exposure: MakerExposure[];
};

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-JSON error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthInfo> {
  return requestJson<HealthInfo>("/api/health");
}

export function fetchOutcomes(): Promise<OutcomeSummary> {
  return requestJson<OutcomeSummary>("/api/v1/outcomes");
}

export function fetchDevAccounts(): Promise<DevAccountOption[]> {
  return requestJson<DevAccountOption[]>("/api/v1/dev/accounts");
}

export function fetchMe(token: string): Promise<AuthMe> {
  return requestJson<AuthMe>("/api/v1/me", {}, token);
}

export function fetchMakers(q = "", kind = "All"): Promise<MakerPublic[]> {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (kind && kind !== "All") params.set("kind", kind);
  const qs = params.toString();
  return requestJson<MakerPublic[]>(`/api/v1/makers${qs ? `?${qs}` : ""}`);
}

export function fetchMaker(makerId: string): Promise<MakerPublic> {
  return requestJson<MakerPublic>(`/api/v1/makers/${encodeURIComponent(makerId)}`);
}

export function fetchMyMakerProfile(token: string): Promise<MakerPublic> {
  return requestJson<MakerPublic>("/api/v1/makers/me", {}, token);
}

export function updateMyMakerProfile(
  token: string,
  patch: {
    display_name: string;
    craft?: string;
    locality?: string;
    services?: string;
    bio?: string;
  },
): Promise<MakerPublic> {
  return requestJson<MakerPublic>(
    "/api/v1/makers/me",
    { method: "PATCH", body: JSON.stringify(patch) },
    token,
  );
}

export function addMyMakerWork(
  token: string,
  work: { kind: WorkKind; title: string; description: string },
): Promise<ShowcaseWork> {
  return requestJson<ShowcaseWork>(
    "/api/v1/makers/me/works",
    { method: "POST", body: JSON.stringify(work) },
    token,
  );
}

export function updateMyMakerWork(
  token: string,
  workId: string,
  patch: { kind?: WorkKind; title?: string; description?: string },
): Promise<ShowcaseWork> {
  return requestJson<ShowcaseWork>(
    `/api/v1/makers/me/works/${encodeURIComponent(workId)}`,
    { method: "PATCH", body: JSON.stringify(patch) },
    token,
  );
}

export function listMyOfferings(token: string): Promise<OfferingSpec[]> {
  return requestJson<OfferingSpec[]>("/api/v1/makers/me/offerings", {}, token);
}

export function createMyOffering(
  token: string,
  payload: {
    title: string;
    offering_kind: OfferingKind;
    skill: string;
    material?: string | null;
    unit?: string;
    daily_rate?: number | null;
    available_units?: number | null;
    booked_days?: number;
    booked_units?: number;
    capacity_confirmed?: boolean;
    lead_days_min?: number | null;
    lead_days_max?: number | null;
    unit_price_lkr?: number | null;
    est_note?: string | null;
  },
): Promise<OfferingSpec> {
  return requestJson<OfferingSpec>(
    "/api/v1/makers/me/offerings",
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function updateMyOffering(
  token: string,
  offeringId: string,
  patch: Partial<{
    title: string;
    offering_kind: OfferingKind;
    skill: string;
    material: string | null;
    unit: string;
    daily_rate: number | null;
    available_units: number | null;
    booked_days: number;
    booked_units: number;
    capacity_confirmed: boolean;
    lead_days_min: number | null;
    lead_days_max: number | null;
    unit_price_lkr: number | null;
    est_note: string | null;
  }>,
): Promise<OfferingSpec> {
  return requestJson<OfferingSpec>(
    `/api/v1/makers/me/offerings/${encodeURIComponent(offeringId)}`,
    { method: "PATCH", body: JSON.stringify(patch) },
    token,
  );
}

export function createRequest(token: string, brief: BriefInput): Promise<RequestRecord> {
  return requestJson<RequestRecord>(
    "/api/v1/requests",
    { method: "POST", body: JSON.stringify({ brief }) },
    token,
  );
}

export function previewPlan(brief: BriefInput): Promise<PlanPreview> {
  return requestJson<PlanPreview>("/api/v1/discovery/plan", {
    method: "POST",
    body: JSON.stringify({ brief }),
  });
}

export function listMyRequests(token: string): Promise<RequestRecord[]> {
  return requestJson<RequestRecord[]>("/api/v1/requests", {}, token);
}

export function refineRequest(
  token: string,
  requestId: string,
  payload: {
    answers?: Record<string, string>;
    brief_updates?: BriefInput;
    extra_notes?: string;
  },
): Promise<RequestRecord> {
  return requestJson<RequestRecord>(
    `/api/v1/requests/${encodeURIComponent(requestId)}/refine`,
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function decideRequest(
  token: string,
  requestId: string,
  decision: DecisionType,
): Promise<RequestRecord> {
  return requestJson<RequestRecord>(
    `/api/v1/requests/${encodeURIComponent(requestId)}/decision`,
    { method: "POST", body: JSON.stringify({ decision }) },
    token,
  );
}

export function createEnquiry(
  token: string,
  payload: {
    makerId: string;
    kind: EnquiryKind;
    idea: string;
    workId?: string | null;
    requestId?: string | null;
  },
): Promise<EnquiryRecord> {
  return requestJson<EnquiryRecord>(
    "/api/v1/enquiries",
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function fetchMyEnquiries(token: string): Promise<EnquiryRecord[]> {
  return requestJson<EnquiryRecord[]>("/api/v1/me/enquiries", {}, token);
}

export function replyToEnquiry(
  token: string,
  enquiryId: string,
  payload: {
    reply_text: string;
    indicative_price_lkr?: number | null;
    terms?: string;
    timing?: string;
  },
): Promise<EnquiryRecord> {
  return requestJson<EnquiryRecord>(
    `/api/v1/enquiries/${encodeURIComponent(enquiryId)}/reply`,
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function acceptEnquiry(
  token: string,
  enquiryId: string,
  payload: {
    start_date: string;
    end_date: string;
    offering_id?: string | null;
    reserved_units?: number;
    notes?: string;
  },
): Promise<BookingSpec> {
  return requestJson<BookingSpec>(
    `/api/v1/enquiries/${encodeURIComponent(enquiryId)}/accept`,
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function fetchMakerCalendar(makerId: string): Promise<MakerCalendarOut> {
  return requestJson<MakerCalendarOut>(
    `/api/v1/makers/${encodeURIComponent(makerId)}/calendar`,
  );
}

export function listMyBookings(token: string): Promise<BookingSpec[]> {
  return requestJson<BookingSpec[]>("/api/v1/makers/me/bookings", {}, token);
}

export function createMyBooking(
  token: string,
  payload: {
    offering_id?: string | null;
    start_date: string;
    end_date: string;
    reserved_units?: number;
    status?: "accepted" | "in_progress" | "blocked";
    notes?: string;
  },
): Promise<BookingSpec> {
  return requestJson<BookingSpec>(
    "/api/v1/makers/me/bookings",
    { method: "POST", body: JSON.stringify(payload) },
    token,
  );
}

export function updateMyBooking(
  token: string,
  bookingId: string,
  patch: Partial<{
    start_date: string;
    end_date: string;
    reserved_units: number;
    status: BookingStatus;
    notes: string;
  }>,
): Promise<BookingSpec> {
  return requestJson<BookingSpec>(
    `/api/v1/makers/me/bookings/${encodeURIComponent(bookingId)}`,
    { method: "PATCH", body: JSON.stringify(patch) },
    token,
  );
}
