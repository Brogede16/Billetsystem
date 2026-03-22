from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .demo_data import EXPERIENCES, FILMS, MEMBERS, historical_activity, make_showtimes, seat_layout_for_show


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "billetsystem.db"
DEFAULT_REQUIREMENTS_PATH = ROOT_DIR / "data" / "requirements.json"


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def db_path() -> Path:
    configured = os.environ.get("DATABASE_PATH")
    return Path(configured) if configured else DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def init_database() -> None:
    with get_connection() as connection:
        connection.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS films (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                tagline TEXT,
                runtime INTEGER,
                language TEXT,
                format TEXT,
                description TEXT,
                palette TEXT
            );

            CREATE TABLE IF NOT EXISTS showtimes (
                id TEXT PRIMARY KEY,
                film_id TEXT NOT NULL,
                starts_at TEXT NOT NULL,
                hall TEXT NOT NULL,
                venue TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                price_standard REAL NOT NULL,
                price_member REAL NOT NULL,
                price_child REAL NOT NULL,
                hold_minutes INTEGER NOT NULL,
                FOREIGN KEY (film_id) REFERENCES films(id)
            );

            CREATE TABLE IF NOT EXISTS seats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                showtime_id TEXT NOT NULL,
                seat_code TEXT NOT NULL,
                row_label TEXT NOT NULL,
                seat_number INTEGER NOT NULL,
                seat_type TEXT NOT NULL,
                status TEXT NOT NULL,
                hold_session_id TEXT,
                hold_until TEXT,
                reservation_id TEXT,
                order_id TEXT,
                FOREIGN KEY (showtime_id) REFERENCES showtimes(id)
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_seats_showtime_code
            ON seats(showtime_id, seat_code);

            CREATE TABLE IF NOT EXISTS members (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                tier TEXT NOT NULL,
                status TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                points INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                experience_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reservations (
                id TEXT PRIMARY KEY,
                reference TEXT NOT NULL UNIQUE,
                showtime_id TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_email TEXT,
                seat_codes TEXT NOT NULL,
                amount_total REAL NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL,
                channel TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (showtime_id) REFERENCES showtimes(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                reference TEXT NOT NULL UNIQUE,
                showtime_id TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                seat_codes TEXT NOT NULL,
                amount_total REAL NOT NULL,
                payment_method TEXT NOT NULL,
                channel TEXT NOT NULL,
                order_type TEXT NOT NULL,
                member_id TEXT,
                qr_code TEXT NOT NULL,
                checked_in_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (showtime_id) REFERENCES showtimes(id),
                FOREIGN KEY (member_id) REFERENCES members(id)
            );

            CREATE TABLE IF NOT EXISTS event_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                category TEXT NOT NULL,
                action TEXT NOT NULL,
                channel TEXT NOT NULL,
                actor TEXT NOT NULL,
                payload TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_snapshots (
                day TEXT PRIMARY KEY,
                revenue REAL NOT NULL,
                order_count INTEGER NOT NULL,
                dominant_channel TEXT NOT NULL
            );
            """
        )
        seed_database(connection)


def seed_database(connection: sqlite3.Connection) -> None:
    film_count = connection.execute("SELECT COUNT(*) AS count FROM films").fetchone()["count"]
    if film_count:
        return

    created_at = now_iso()
    connection.executemany(
        """
        INSERT INTO films (id, title, tagline, runtime, language, format, description, palette)
        VALUES (:id, :title, :tagline, :runtime, :language, :format, :description, :palette)
        """,
        FILMS,
    )
    showtimes = make_showtimes()
    connection.executemany(
        """
        INSERT INTO showtimes (
            id, film_id, starts_at, hall, venue, capacity,
            price_standard, price_member, price_child, hold_minutes
        )
        VALUES (
            :id, :film_id, :starts_at, :hall, :venue, :capacity,
            :price_standard, :price_member, :price_child, :hold_minutes
        )
        """,
        showtimes,
    )
    for showtime in showtimes:
        connection.executemany(
            """
            INSERT INTO seats (
                showtime_id, seat_code, row_label, seat_number, seat_type, status
            ) VALUES (
                :showtime_id, :seat_code, :row_label, :seat_number, :seat_type, :status
            )
            """,
            [
                {
                    "showtime_id": showtime["id"],
                    "seat_code": seat["code"],
                    "row_label": seat["row_label"],
                    "seat_number": seat["seat_number"],
                    "seat_type": seat["seat_type"],
                    "status": seat["status"],
                }
                for seat in seat_layout_for_show(showtime["id"])
            ],
        )

    member_rows = []
    for member in MEMBERS:
        member_rows.append(
            {
                "id": member["id"],
                "name": member["name"],
                "email": member["email"],
                "tier": member["tier"],
                "status": member["status"],
                "points": member["points"],
                "expires_at": (datetime.now() + timedelta(days=member["expires_in_days"])).isoformat(timespec="seconds"),
                "created_at": created_at,
            }
        )
    connection.executemany(
        """
        INSERT INTO members (id, name, email, tier, status, points, expires_at, created_at)
        VALUES (:id, :name, :email, :tier, :status, :points, :expires_at, :created_at)
        """,
        member_rows,
    )

    history = historical_activity()
    connection.executemany(
        """
        INSERT INTO daily_snapshots (day, revenue, order_count, dominant_channel)
        VALUES (:date, :revenue, :orders, :channel)
        """,
        history,
    )

    base_order_data = [
        {
            "id": "order-seed-001",
            "reference": "ORD-2026-104",
            "showtime_id": "show-001",
            "customer_name": "Eva Holm",
            "customer_email": "eva@example.com",
            "seat_codes": json.dumps(["C4", "C5"]),
            "amount_total": 210.0,
            "payment_method": "Kort",
            "channel": "web",
            "order_type": "guest",
            "member_id": None,
            "qr_code": "QR-ORD-2026-104",
            "created_at": created_at,
        },
        {
            "id": "order-seed-002",
            "reference": "ORD-2026-105",
            "showtime_id": "show-002",
            "customer_name": "Amalie Stage",
            "customer_email": "amalie@example.com",
            "seat_codes": json.dumps(["D4", "D5"]),
            "amount_total": 190.0,
            "payment_method": "MobilePay",
            "channel": "member",
            "order_type": "member",
            "member_id": "member-001",
            "qr_code": "QR-ORD-2026-105",
            "created_at": created_at,
        },
    ]
    connection.executemany(
        """
        INSERT INTO orders (
            id, reference, showtime_id, customer_name, customer_email, seat_codes, amount_total,
            payment_method, channel, order_type, member_id, qr_code, created_at
        ) VALUES (
            :id, :reference, :showtime_id, :customer_name, :customer_email, :seat_codes, :amount_total,
            :payment_method, :channel, :order_type, :member_id, :qr_code, :created_at
        )
        """,
        base_order_data,
    )

    reservation_rows = [
        {
            "id": "reservation-seed-001",
            "reference": "RES-4821",
            "showtime_id": "show-001",
            "customer_name": "Mikkel Sørensen",
            "customer_email": "mikkel@example.com",
            "seat_codes": json.dumps(["B8", "B9", "C8"]),
            "amount_total": 315.0,
            "expires_at": (datetime.now() + timedelta(hours=4)).isoformat(timespec="seconds"),
            "status": "active",
            "channel": "pos",
            "created_at": created_at,
        }
    ]
    connection.executemany(
        """
        INSERT INTO reservations (
            id, reference, showtime_id, customer_name, customer_email, seat_codes, amount_total,
            expires_at, status, channel, created_at
        ) VALUES (
            :id, :reference, :showtime_id, :customer_name, :customer_email, :seat_codes, :amount_total,
            :expires_at, :status, :channel, :created_at
        )
        """,
        reservation_rows,
    )

    for event in [
        {
            "category": "system",
            "action": "seeded-demo",
            "channel": "system",
            "actor": "bootstrap",
            "payload": {"message": "Demo data loaded"},
        },
        {
            "category": "order",
            "action": "created",
            "channel": "web",
            "actor": "Eva Holm",
            "payload": {"reference": "ORD-2026-104", "showtimeId": "show-001", "amount": 210.0},
        },
        {
            "category": "membership",
            "action": "applied-benefits",
            "channel": "member",
            "actor": "Amalie Stage",
            "payload": {"memberId": "member-001", "points": 340},
        },
        {
            "category": "reservation",
            "action": "held-for-desk",
            "channel": "pos",
            "actor": "Mikkel Sørensen",
            "payload": {"reference": "RES-4821", "seatCount": 3},
        },
    ]:
        log_event(connection, **event)


def log_event(
    connection: sqlite3.Connection,
    category: str,
    action: str,
    channel: str,
    actor: str,
    payload: dict[str, Any],
) -> None:
    connection.execute(
        """
        INSERT INTO event_log (created_at, category, action, channel, actor, payload)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (now_iso(), category, action, channel, actor, json.dumps(payload, ensure_ascii=False)),
    )


def cleanup_expired_holds(connection: sqlite3.Connection) -> None:
    timestamp = now_iso()
    connection.execute(
        """
        UPDATE seats
        SET status = 'available', hold_session_id = NULL, hold_until = NULL
        WHERE status = 'held' AND hold_until IS NOT NULL AND hold_until < ?
        """,
        (timestamp,),
    )
    connection.execute(
        """
        UPDATE reservations
        SET status = 'expired'
        WHERE status = 'active' AND expires_at < ?
        """,
        (timestamp,),
    )
    expired_refs = connection.execute(
        """
        SELECT id FROM reservations WHERE status = 'expired'
        """
    ).fetchall()
    if expired_refs:
        connection.execute(
            """
            UPDATE seats
            SET status = 'available', reservation_id = NULL
            WHERE reservation_id IN ({placeholders})
            """.format(placeholders=",".join("?" for _ in expired_refs)),
            [row["id"] for row in expired_refs],
        )


def update_session(connection: sqlite3.Connection, session_id: str, experience_id: str) -> dict[str, Any]:
    existing = connection.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if existing:
        connection.execute(
            "UPDATE sessions SET experience_id = ?, last_seen_at = ? WHERE id = ?",
            (experience_id, now_iso(), session_id),
        )
    else:
        connection.execute(
            "INSERT INTO sessions (id, experience_id, created_at, last_seen_at) VALUES (?, ?, ?, ?)",
            (session_id, experience_id, now_iso(), now_iso()),
        )
    return {"id": session_id, "experienceId": experience_id}


def create_experience_session(connection: sqlite3.Connection, experience_id: str) -> dict[str, Any]:
    session_id = str(uuid.uuid4())
    update_session(connection, session_id, experience_id)
    log_event(
        connection,
        category="experience",
        action="selected",
        channel=experience_id,
        actor="frontend-selector",
        payload={"sessionId": session_id, "experienceId": experience_id},
    )
    return {"sessionId": session_id, "experienceId": experience_id}


def price_lookup(showtime_row: sqlite3.Row, ticket_type: str) -> float:
    if ticket_type == "member":
        return float(showtime_row["price_member"])
    if ticket_type == "child":
        return float(showtime_row["price_child"])
    return float(showtime_row["price_standard"])


def showtime_detail(connection: sqlite3.Connection, showtime_id: str) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT s.*, f.title, f.tagline, f.runtime, f.language, f.format, f.description, f.palette
        FROM showtimes AS s
        JOIN films AS f ON f.id = s.film_id
        WHERE s.id = ?
        """,
        (showtime_id,),
    ).fetchone()
    if not row:
        raise ValueError("Visningen findes ikke")
    return row


def parse_seat_codes(seat_codes: list[str]) -> list[str]:
    normalized = sorted({seat_code.strip().upper() for seat_code in seat_codes if seat_code})
    if not normalized:
        raise ValueError("Vælg mindst ét sæde")
    return normalized


def hold_seats(
    connection: sqlite3.Connection,
    showtime_id: str,
    seat_codes: list[str],
    session_id: str,
    channel: str,
) -> dict[str, Any]:
    cleanup_expired_holds(connection)
    seat_codes = parse_seat_codes(seat_codes)
    showtime = showtime_detail(connection, showtime_id)
    rows = connection.execute(
        """
        SELECT seat_code, status, hold_session_id FROM seats
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [showtime_id, *seat_codes],
    ).fetchall()
    if len(rows) != len(seat_codes):
        raise ValueError("Et eller flere sæder blev ikke fundet")
    for row in rows:
        if row["status"] in {"sold", "reserved", "blocked"}:
            raise ValueError(f"Sædet {row['seat_code']} er ikke tilgængeligt")
        if row["status"] == "held" and row["hold_session_id"] != session_id:
            raise ValueError(f"Sædet {row['seat_code']} er midlertidigt holdt af en anden")

    hold_until = (datetime.now() + timedelta(minutes=int(showtime["hold_minutes"]))).isoformat(timespec="seconds")
    connection.execute(
        """
        UPDATE seats
        SET status = 'held', hold_session_id = ?, hold_until = ?, reservation_id = NULL, order_id = NULL
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [session_id, hold_until, showtime_id, *seat_codes],
    )
    log_event(
        connection,
        category="seat",
        action="held",
        channel=channel,
        actor=session_id,
        payload={"showtimeId": showtime_id, "seatCodes": seat_codes, "holdUntil": hold_until},
    )
    return {"showtimeId": showtime_id, "seatCodes": seat_codes, "holdUntil": hold_until}


def create_reservation(
    connection: sqlite3.Connection,
    showtime_id: str,
    seat_codes: list[str],
    customer_name: str,
    customer_email: str,
    session_id: str,
    channel: str,
) -> dict[str, Any]:
    cleanup_expired_holds(connection)
    showtime = showtime_detail(connection, showtime_id)
    seat_codes = parse_seat_codes(seat_codes)
    rows = connection.execute(
        """
        SELECT seat_code, status, hold_session_id FROM seats
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [showtime_id, *seat_codes],
    ).fetchall()
    if len(rows) != len(seat_codes):
        raise ValueError("Et eller flere sæder blev ikke fundet")
    for row in rows:
        if row["status"] in {"sold", "reserved", "blocked"}:
            raise ValueError(f"Sædet {row['seat_code']} er ikke tilgængeligt til reservation")
        if row["status"] == "held" and row["hold_session_id"] != session_id:
            raise ValueError(f"Sædet {row['seat_code']} er midlertidigt holdt af en anden")
    amount = sum(price_lookup(showtime, "standard") for _ in seat_codes)
    reservation_id = f"reservation-{uuid.uuid4()}"
    reference = f"RES-{str(uuid.uuid4()).upper().split('-')[0][:4]}"
    expires_at = (datetime.now() + timedelta(hours=6)).isoformat(timespec="seconds")
    connection.execute(
        """
        INSERT INTO reservations (
            id, reference, showtime_id, customer_name, customer_email, seat_codes, amount_total,
            expires_at, status, channel, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """,
        (
            reservation_id,
            reference,
            showtime_id,
            customer_name,
            customer_email,
            json.dumps(seat_codes),
            amount,
            expires_at,
            channel,
            now_iso(),
        ),
    )
    connection.execute(
        """
        UPDATE seats
        SET status = 'reserved', reservation_id = ?, hold_session_id = ?, hold_until = NULL
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [reservation_id, session_id, showtime_id, *seat_codes],
    )
    log_event(
        connection,
        category="reservation",
        action="created",
        channel=channel,
        actor=customer_name,
        payload={"reference": reference, "showtimeId": showtime_id, "seatCodes": seat_codes},
    )
    return {
        "reference": reference,
        "reservationId": reservation_id,
        "seatCodes": seat_codes,
        "amountTotal": amount,
        "expiresAt": expires_at,
    }


def get_member_by_email(connection: sqlite3.Connection, email: str | None) -> sqlite3.Row | None:
    if not email:
        return None
    return connection.execute("SELECT * FROM members WHERE email = ?", (email.lower().strip(),)).fetchone()


def create_membership(
    connection: sqlite3.Connection,
    name: str,
    email: str,
    tier: str,
    channel: str,
) -> dict[str, Any]:
    existing = get_member_by_email(connection, email)
    if existing:
        return dict(existing)
    member_id = f"member-{uuid.uuid4()}"
    row = {
        "id": member_id,
        "name": name,
        "email": email.lower().strip(),
        "tier": tier,
        "status": "Aktiv",
        "expires_at": (datetime.now() + timedelta(days=365)).isoformat(timespec="seconds"),
        "points": 120,
        "created_at": now_iso(),
    }
    connection.execute(
        """
        INSERT INTO members (id, name, email, tier, status, expires_at, points, created_at)
        VALUES (:id, :name, :email, :tier, :status, :expires_at, :points, :created_at)
        """,
        row,
    )
    log_event(
        connection,
        category="membership",
        action="created",
        channel=channel,
        actor=name,
        payload={"memberId": member_id, "tier": tier, "email": email},
    )
    return row


def create_order(
    connection: sqlite3.Connection,
    showtime_id: str,
    seat_codes: list[str],
    customer_name: str,
    customer_email: str,
    payment_method: str,
    channel: str,
    session_id: str,
    ticket_type: str = "standard",
    create_membership_flag: bool = False,
    membership_tier: str = "Årskort",
) -> dict[str, Any]:
    cleanup_expired_holds(connection)
    showtime = showtime_detail(connection, showtime_id)
    seat_codes = parse_seat_codes(seat_codes)
    rows = connection.execute(
        """
        SELECT seat_code, status, hold_session_id FROM seats
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [showtime_id, *seat_codes],
    ).fetchall()
    if len(rows) != len(seat_codes):
        raise ValueError("Kunne ikke finde alle valgte sæder")
    for row in rows:
        if row["status"] == "sold":
            raise ValueError(f"Sædet {row['seat_code']} er allerede solgt")
        if row["status"] == "blocked":
            raise ValueError(f"Sædet {row['seat_code']} kan ikke sælges")
        if row["status"] == "held" and row["hold_session_id"] != session_id:
            raise ValueError(f"Sædet {row['seat_code']} er holdt af en anden session")
        if row["status"] == "reserved" and channel != "pos":
            raise ValueError(f"Sædet {row['seat_code']} er reserveret til skrankesalg")

    member = get_member_by_email(connection, customer_email)
    if create_membership_flag and not member:
        member = create_membership(connection, customer_name, customer_email, membership_tier, channel)
    total = round(sum(price_lookup(showtime, ticket_type if member else "standard") for _ in seat_codes), 2)
    order_id = f"order-{uuid.uuid4()}"
    reference = f"ORD-{datetime.now().year}-{str(uuid.uuid4()).upper().split('-')[0][:4]}"
    qr_code = f"QR-{reference}"
    connection.execute(
        """
        INSERT INTO orders (
            id, reference, showtime_id, customer_name, customer_email, seat_codes, amount_total,
            payment_method, channel, order_type, member_id, qr_code, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            reference,
            showtime_id,
            customer_name,
            customer_email,
            json.dumps(seat_codes),
            total,
            payment_method,
            channel,
            "member" if member else "guest",
            member["id"] if member else None,
            qr_code,
            now_iso(),
        ),
    )
    connection.execute(
        """
        UPDATE seats
        SET status = 'sold', order_id = ?, reservation_id = NULL, hold_session_id = NULL, hold_until = NULL
        WHERE showtime_id = ? AND seat_code IN ({placeholders})
        """.format(placeholders=",".join("?" for _ in seat_codes)),
        [order_id, showtime_id, *seat_codes],
    )
    if member:
        connection.execute(
            "UPDATE members SET points = points + ? WHERE id = ?",
            (len(seat_codes) * 12, member["id"]),
        )
        log_event(
            connection,
            category="membership",
            action="benefits-applied",
            channel=channel,
            actor=customer_name,
            payload={"memberId": member["id"], "ticketType": ticket_type, "seatCount": len(seat_codes)},
        )
    log_event(
        connection,
        category="order",
        action="created",
        channel=channel,
        actor=customer_name,
        payload={
            "reference": reference,
            "showtimeId": showtime_id,
            "seatCodes": seat_codes,
            "amountTotal": total,
            "paymentMethod": payment_method,
        },
    )
    return {
        "reference": reference,
        "orderId": order_id,
        "seatCodes": seat_codes,
        "amountTotal": total,
        "qrCode": qr_code,
        "memberApplied": bool(member),
    }


def collect_reservation(
    connection: sqlite3.Connection,
    reference: str,
    payment_method: str,
    actor_name: str,
    actor_email: str,
    channel: str,
    session_id: str,
) -> dict[str, Any]:
    reservation = connection.execute(
        "SELECT * FROM reservations WHERE reference = ?",
        (reference.strip().upper(),),
    ).fetchone()
    if not reservation:
        raise ValueError("Reservationen blev ikke fundet")
    if reservation["status"] != "active":
        raise ValueError("Reservationen er ikke længere aktiv")
    seat_codes = json.loads(reservation["seat_codes"])
    order = create_order(
        connection,
        reservation["showtime_id"],
        seat_codes,
        actor_name or reservation["customer_name"],
        actor_email or reservation["customer_email"] or "desk@example.com",
        payment_method,
        channel,
        session_id,
    )
    connection.execute(
        "UPDATE reservations SET status = 'collected' WHERE id = ?",
        (reservation["id"],),
    )
    log_event(
        connection,
        category="reservation",
        action="collected",
        channel=channel,
        actor=actor_name or reservation["customer_name"],
        payload={"reference": reference.strip().upper(), "orderReference": order["reference"]},
    )
    return order


def scan_qr(connection: sqlite3.Connection, qr_code: str, channel: str) -> dict[str, Any]:
    order = connection.execute("SELECT * FROM orders WHERE qr_code = ?", (qr_code.strip(),)).fetchone()
    if not order:
        raise ValueError("QR-koden matcher ingen aktiv ordre")
    if order["checked_in_at"]:
        raise ValueError("Ordren er allerede checket ind")
    checked_in_at = now_iso()
    connection.execute(
        "UPDATE orders SET checked_in_at = ? WHERE id = ?",
        (checked_in_at, order["id"]),
    )
    log_event(
        connection,
        category="admission",
        action="checked-in",
        channel=channel,
        actor=order["customer_name"],
        payload={"reference": order["reference"], "qrCode": qr_code.strip()},
    )
    return {
        "reference": order["reference"],
        "customerName": order["customer_name"],
        "checkedInAt": checked_in_at,
        "seatCodes": json.loads(order["seat_codes"]),
    }


def serialize_showtime(row: sqlite3.Row, stats: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "filmId": row["film_id"],
        "title": row["title"],
        "tagline": row["tagline"],
        "description": row["description"],
        "runtime": row["runtime"],
        "language": row["language"],
        "format": row["format"],
        "startsAt": row["starts_at"],
        "hall": row["hall"],
        "venue": row["venue"],
        "capacity": row["capacity"],
        "priceStandard": row["price_standard"],
        "priceMember": row["price_member"],
        "priceChild": row["price_child"],
        "holdMinutes": row["hold_minutes"],
        "palette": row["palette"],
        "sold": stats["sold"],
        "reserved": stats["reserved"],
        "held": stats["held"],
        "available": stats["available"],
        "occupancyPercent": round((stats["sold"] + stats["reserved"]) / max(row["capacity"], 1) * 100, 1),
    }


def showtime_stats(connection: sqlite3.Connection) -> dict[str, dict[str, int]]:
    rows = connection.execute(
        """
        SELECT showtime_id, status, COUNT(*) AS count
        FROM seats
        GROUP BY showtime_id, status
        """
    ).fetchall()
    stats: dict[str, dict[str, int]] = defaultdict(lambda: {"sold": 0, "reserved": 0, "held": 0, "available": 0, "blocked": 0})
    for row in rows:
        stats[row["showtime_id"]][row["status"]] = row["count"]
    return stats


def list_showtimes(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    cleanup_expired_holds(connection)
    stats = showtime_stats(connection)
    rows = connection.execute(
        """
        SELECT s.*, f.title, f.tagline, f.runtime, f.language, f.format, f.description, f.palette
        FROM showtimes AS s
        JOIN films AS f ON f.id = s.film_id
        ORDER BY s.starts_at
        """
    ).fetchall()
    return [serialize_showtime(row, stats.get(row["id"], {"sold": 0, "reserved": 0, "held": 0, "available": row["capacity"]})) for row in rows]


def get_seat_map(connection: sqlite3.Connection, showtime_id: str) -> list[dict[str, Any]]:
    cleanup_expired_holds(connection)
    rows = connection.execute(
        """
        SELECT seat_code, row_label, seat_number, seat_type, status, hold_until
        FROM seats
        WHERE showtime_id = ?
        ORDER BY row_label, seat_number
        """,
        (showtime_id,),
    ).fetchall()
    return [
        {
            "code": row["seat_code"],
            "rowLabel": row["row_label"],
            "seatNumber": row["seat_number"],
            "seatType": row["seat_type"],
            "status": row["status"],
            "holdUntil": row["hold_until"],
        }
        for row in rows
    ]


def list_members(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        SELECT id, name, email, tier, status, points, expires_at
        FROM members
        ORDER BY created_at
        """
    ).fetchall()
    return [dict(row) for row in rows]


def list_reservations(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    cleanup_expired_holds(connection)
    rows = connection.execute(
        """
        SELECT r.reference, r.customer_name, r.customer_email, r.amount_total, r.expires_at, r.status, r.channel,
               r.seat_codes, s.starts_at, s.hall, f.title
        FROM reservations AS r
        JOIN showtimes AS s ON s.id = r.showtime_id
        JOIN films AS f ON f.id = s.film_id
        ORDER BY r.created_at DESC
        """
    ).fetchall()
    items = []
    for row in rows:
        items.append(
            {
                "reference": row["reference"],
                "customerName": row["customer_name"],
                "customerEmail": row["customer_email"],
                "amountTotal": row["amount_total"],
                "expiresAt": row["expires_at"],
                "status": row["status"],
                "channel": row["channel"],
                "seatCodes": json.loads(row["seat_codes"]),
                "startsAt": row["starts_at"],
                "hall": row["hall"],
                "title": row["title"],
            }
        )
    return items


def recent_events(connection: sqlite3.Connection, limit: int = 12) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        SELECT created_at, category, action, channel, actor, payload
        FROM event_log
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [
        {
            "createdAt": row["created_at"],
            "category": row["category"],
            "action": row["action"],
            "channel": row["channel"],
            "actor": row["actor"],
            "payload": json.loads(row["payload"]),
        }
        for row in rows
    ]


def load_requirements() -> dict[str, Any]:
    if not DEFAULT_REQUIREMENTS_PATH.exists():
        return {"summary": [], "sheets": {}}
    return json.loads(DEFAULT_REQUIREMENTS_PATH.read_text(encoding="utf-8"))


def requirements_for_experience(experience_id: str) -> list[dict[str, Any]]:
    payload = load_requirements()
    focus = next((item["focusSheets"] for item in EXPERIENCES if item["id"] == experience_id), [])
    cards = []
    for sheet_name in focus:
        for item in payload.get("sheets", {}).get(sheet_name, [])[:6]:
            cards.append(
                {
                    "sheet": sheet_name,
                    "code": item.get("Type", ""),
                    "category": item.get("Kategori", item.get("Brugstype", "")),
                    "title": item.get("Scenarienavn", item.get("Funktionelt krav", "")),
                    "value": item.get("Forretningsværdi", item.get("Formål", "")),
                }
            )
    return cards[:10]


def dashboard_payload(connection: sqlite3.Connection) -> dict[str, Any]:
    cleanup_expired_holds(connection)
    revenue = connection.execute("SELECT COALESCE(SUM(amount_total), 0) AS total FROM orders").fetchone()["total"]
    order_count = connection.execute("SELECT COUNT(*) AS count FROM orders").fetchone()["count"]
    reservation_count = connection.execute(
        "SELECT COUNT(*) AS count FROM reservations WHERE status = 'active'"
    ).fetchone()["count"]
    member_count = connection.execute("SELECT COUNT(*) AS count FROM members").fetchone()["count"]

    channel_rows = connection.execute(
        """
        SELECT channel, COUNT(*) AS count
        FROM event_log
        WHERE channel != 'system'
        GROUP BY channel
        ORDER BY count DESC
        """
    ).fetchall()
    activity_by_channel = [{"channel": row["channel"], "count": row["count"]} for row in channel_rows]

    occupancy = []
    for item in list_showtimes(connection):
        occupancy.append(
            {
                "title": item["title"],
                "startsAt": item["startsAt"],
                "hall": item["hall"],
                "sold": item["sold"],
                "reserved": item["reserved"],
                "available": item["available"],
                "capacity": item["capacity"],
                "occupancyPercent": item["occupancyPercent"],
            }
        )

    revenue_series = [
        {
            "day": row["day"],
            "revenue": row["revenue"],
            "orderCount": row["order_count"],
            "channel": row["dominant_channel"],
        }
        for row in connection.execute(
            "SELECT day, revenue, order_count, dominant_channel FROM daily_snapshots ORDER BY day"
        ).fetchall()
    ]

    event_counts = Counter()
    for event in recent_events(connection, limit=60):
        key = f"{event['category']}:{event['action']}"
        event_counts[key] += 1

    requirements_summary = load_requirements().get("summary", [])
    return {
        "kpis": {
            "revenue": round(float(revenue), 2),
            "orders": order_count,
            "reservations": reservation_count,
            "members": member_count,
        },
        "activityByChannel": activity_by_channel,
        "occupancy": occupancy,
        "revenueSeries": revenue_series,
        "eventMix": [{"label": label, "count": count} for label, count in event_counts.most_common(6)],
        "requirementsSummary": requirements_summary,
        "recentEvents": recent_events(connection, limit=12),
    }


def bootstrap_payload(connection: sqlite3.Connection) -> dict[str, Any]:
    return {
        "experiences": EXPERIENCES,
        "showtimes": list_showtimes(connection),
        "members": list_members(connection),
        "reservations": list_reservations(connection),
        "dashboard": dashboard_payload(connection),
        "requirements": load_requirements(),
    }
