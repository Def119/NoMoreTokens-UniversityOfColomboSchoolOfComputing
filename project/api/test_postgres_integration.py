"""Live Neon PostgreSQL store integration test (skips when DATABASE_URL is unset)."""
import uuid

import psycopg
import pytest

from project.api.config import get_settings
from project.api.schemas import (
    EnquiryCreate,
    EnquiryReplyCreate,
    MakerProfileUpdate,
    RequestRunResult,
    ShowcaseWorkCreate,
)
from project.api.store import PostgresStore
from project.contracts.models import Assessment, Assignment, Brief, Candidate


def test_postgres_store_full_lifecycle():
    settings = get_settings()
    if not settings.postgres_enabled:
        pytest.skip("DATABASE_URL is not configured.")

    store = PostgresStore(settings.database_url)
    suffix = uuid.uuid4().hex[:8]
    buyer_uid = f"test-buyer-{suffix}"
    maker_uid = f"test-maker-{suffix}"
    maker_id = f"test-workshop-{suffix}"
    created_req_id: str | None = None
    created_enq_id: str | None = None
    created_work_id: str | None = None

    try:
        # Seed isolated test accounts + maker row
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO accounts (firebase_uid, role) VALUES (%s, 'buyer'), (%s, 'maker')",
                (buyer_uid, maker_uid),
            )
            cur.execute(
                """
                INSERT INTO makers (id, owner_uid, display_name, craft, locality, services, bio, capabilities)
                VALUES (%s, %s, %s, 'Woodwork', 'Colombo', 'Test shelving', 'Test bio', '{}'::jsonb)
                """,
                (maker_id, maker_uid, f"Test Studio {suffix}"),
            )
            conn.commit()

        assert store.get_account(buyer_uid) == ("buyer", None)
        assert store.get_account(maker_uid) == ("maker", maker_id)

        # Maker updates profile and publishes work
        updated_maker = store.update_maker_profile(
            maker_id,
            MakerProfileUpdate(display_name=f"Updated Studio {suffix}", locality="Kotte"),
        )
        assert updated_maker.display_name == f"Updated Studio {suffix}"
        assert updated_maker.locality == "Kotte"

        work = store.add_maker_work(
            maker_id,
            ShowcaseWorkCreate(
                kind="Project",
                title=f"Teak Wall Display {suffix}",
                description="Made-to-measure wooden display.",
            ),
        )
        created_work_id = work.id

        # Public search finds the new work
        hits = store.list_makers(query=suffix, work_kind="Project")
        assert len(hits) == 1
        assert hits[0].id == maker_id
        assert hits[0].works[0].id == created_work_id

        # Buyer request -> refine -> decision
        brief = Brief(idea=f"Wooden wall display {suffix}", budget_lkr=35000, deadline_days=14)
        run_res = RequestRunResult(
            questions=[],
            candidates=[
                Candidate(
                    maker_id=maker_id,
                    evidence_ids=[created_work_id],
                    reason="Woodwork match",
                    missing=[],
                )
            ],
            assessment=Assessment(
                status="feasible",
                plan_type="single",
                assignments=[Assignment(maker_id=maker_id, quantity=1)],
                indicative_total_lkr=30000,
                reasons=["Fits budget and schedule."],
                gaps=[],
            ),
            mode="fixture",
        )
        req = store.create_request(buyer_uid, brief, run_res, ["Step 1"])
        created_req_id = req.id
        assert store.get_request(created_req_id) is not None

        refined = store.update_request_run(
            created_req_id,
            brief.model_copy(update={"idea": f"Refined wooden wall display {suffix}"}),
            run_res,
            ["Step 1", "Refined"],
        )
        assert "Refined" in refined.brief.idea

        decided = store.set_request_decision(created_req_id, "approved")
        assert decided.decision == "approved"

        # Buyer sends enquiry -> maker reads & replies -> buyer sees reply
        enq = store.create_enquiry(
            buyer_uid,
            EnquiryCreate(
                makerId=maker_id,
                kind="Quotation",
                idea=refined.brief.idea,
                workId=created_work_id,
                requestId=created_req_id,
            ),
        )
        created_enq_id = enq.id
        assert len(store.list_enquiries_for_maker(maker_id)) == 1

        replied = store.reply_to_enquiry(
            created_enq_id,
            EnquiryReplyCreate(
                reply_text="Can build in 10 days.",
                indicative_price_lkr=30000,
                terms="50% deposit",
                timing="10 days",
            ),
        )
        assert replied.status == "replied"
        assert replied.indicative_price_lkr == 30000

        buyer_sent = store.list_enquiries_for_buyer(buyer_uid)
        assert len(buyer_sent) == 1
        assert buyer_sent[0].status == "replied"

        # Outcomes summary reflects persisted rows
        summary = store.get_outcome_summary()
        exp = next(m for m in summary.maker_exposure if m.maker_id == maker_id)
        assert exp.candidate_appearances >= 1
        assert exp.assigned_plans >= 1
        assert exp.enquiries_received == 1
    finally:
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            if created_enq_id:
                cur.execute("DELETE FROM enquiries WHERE id = %s", (created_enq_id,))
            if created_req_id:
                cur.execute("DELETE FROM runs WHERE request_id = %s", (created_req_id,))
                cur.execute("DELETE FROM requests WHERE id = %s", (created_req_id,))
            if created_work_id:
                cur.execute("DELETE FROM portfolio_items WHERE id = %s", (created_work_id,))
            cur.execute("DELETE FROM makers WHERE id = %s", (maker_id,))
            cur.execute("DELETE FROM accounts WHERE firebase_uid IN (%s, %s)", (buyer_uid, maker_uid))
            conn.commit()
