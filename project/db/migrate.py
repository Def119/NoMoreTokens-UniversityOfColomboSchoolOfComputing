"""Database migration, seed, and smoke-test CLI for Role A.

Usage:
    python -m project.db.migrate --seed --smoke
"""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
import psycopg

DB_DIR = Path(__file__).resolve().parent
ROOT_DIR = DB_DIR.parent.parent


def run_sql_file(conn: psycopg.Connection, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def main() -> None:
    load_dotenv(ROOT_DIR / ".env")
    parser = argparse.ArgumentParser(description="Apply MakeWise SQL migrations and optional seed/smoke test.")
    parser.add_argument("--seed", action="store_true", help="Run seed_catalogue.sql after migrations.")
    parser.add_argument("--smoke", action="store_true", help="Run a read/write smoke check against Neon.")
    parser.add_argument("--buyer-uid", default="", help="Optional Firebase buyer UID to upsert into accounts.")
    parser.add_argument("--maker-uid", default="", help="Optional Firebase maker UID to upsert into accounts and bind to maker_id.")
    parser.add_argument("--maker-id", default="wood", help="Maker ID to bind to --maker-uid (default: wood).")
    args = parser.parse_args()

    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise SystemExit("DATABASE_URL is not set in .env or environment.")

    with psycopg.connect(dsn) as conn:
        for migration in sorted(DB_DIR.glob("[0-9][0-9][0-9]_*.sql")):
            print(f"Applying {migration.name}...")
            run_sql_file(conn, migration)

        if args.seed:
            print("Seeding public catalogue...")
            run_sql_file(conn, DB_DIR / "seed_catalogue.sql")

        if args.buyer_uid:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO accounts (firebase_uid, role) VALUES (%s, 'buyer') "
                    "ON CONFLICT (firebase_uid) DO UPDATE SET role = 'buyer'",
                    (args.buyer_uid,),
                )
            conn.commit()
            print(f"Upserted buyer account {args.buyer_uid}.")

        if args.maker_uid:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO accounts (firebase_uid, role) VALUES (%s, 'maker') "
                    "ON CONFLICT (firebase_uid) DO UPDATE SET role = 'maker'",
                    (args.maker_uid,),
                )
                cur.execute(
                    "UPDATE makers SET owner_uid = %s WHERE id = %s",
                    (args.maker_uid, args.maker_id),
                )
            conn.commit()
            print(f"Upserted maker account {args.maker_uid} -> {args.maker_id}.")

        if args.smoke:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM makers")
                maker_count = cur.fetchone()[0]
                cur.execute("SELECT count(*) FROM portfolio_items")
                work_count = cur.fetchone()[0]
                cur.execute("SELECT count(*) FROM accounts")
                account_count = cur.fetchone()[0]
            print(f"Smoke OK: makers={maker_count}, portfolio_items={work_count}, accounts={account_count}")


if __name__ == "__main__":
    main()
