from __future__ import annotations

from datetime import datetime, timedelta


EXPERIENCES = [
    {
        "id": "web",
        "name": "Web Booking",
        "headline": "Lys, branded købsoplevelse til gæster",
        "description": "Program, sædekort, reservationer og checkout som gæst.",
        "accent": "#f97316",
        "heroMetric": "Responsivt køb",
        "heroValue": "Guest-first",
        "focusSheets": ["Brugsscenarier", "Frontend & UI", "API & Architecture"],
    },
    {
        "id": "member",
        "name": "Member Lounge",
        "headline": "Medlemsprofil med fordele og genkøb",
        "description": "Medlemskab, pointsaldo, medlemspris og digital billet i samme flow.",
        "accent": "#0f766e",
        "heroMetric": "Loyalitet",
        "heroValue": "Membership",
        "focusSheets": ["Brugsscenarier", "Commerce & Identity", "Legal & Compliance"],
    },
    {
        "id": "pos",
        "name": "Box Office / POS",
        "headline": "Driftsnær visning for billetsalg og indgang",
        "description": "Reservationer, betaling ved skranke, scanning og live status.",
        "accent": "#2563eb",
        "heroMetric": "Live drift",
        "heroValue": "Operations",
        "focusSheets": ["POS & Hardware", "Support & Service", "Reports & BI"],
    },
]


FILMS = [
    {
        "id": "film-solaris",
        "title": "Solaris Revisited",
        "tagline": "Retrospektiv med analog varme og ny lydside",
        "runtime": 123,
        "language": "DA / EN subtitles",
        "format": "35mm + intro",
        "description": "Et kurateret retrospektivspor med pladsvalg, medlemspris og mixed basket-demo.",
        "palette": "#f97316",
    },
    {
        "id": "film-nordlys",
        "title": "Nordlys Sessions",
        "tagline": "Samtale, live musik og nordisk premiere",
        "runtime": 97,
        "language": "EN",
        "format": "Q&A event",
        "description": "Event-visning med høj efterspørgsel og tydelig gruppekøbsadgang.",
        "palette": "#0f766e",
    },
    {
        "id": "film-midnight",
        "title": "Midnight Archive",
        "tagline": "Sen aftenvisning med medlemsfordel og wallet-fokus",
        "runtime": 109,
        "language": "FR / EN subtitles",
        "format": "Digital 4K",
        "description": "Viser hvordan et mere eksklusivt medlemsflow kan spille sammen med ordinært billetsalg.",
        "palette": "#2563eb",
    },
]


def make_showtimes() -> list[dict[str, object]]:
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    return [
        {
            "id": "show-001",
            "film_id": "film-solaris",
            "starts_at": (now + timedelta(hours=2)).isoformat(timespec="minutes"),
            "hall": "Asta",
            "venue": "Cinemateket",
            "capacity": 72,
            "price_standard": 105.0,
            "price_member": 82.0,
            "price_child": 70.0,
            "hold_minutes": 8,
        },
        {
            "id": "show-002",
            "film_id": "film-nordlys",
            "starts_at": (now + timedelta(hours=4, minutes=30)).isoformat(timespec="minutes"),
            "hall": "Carl",
            "venue": "Cinemateket",
            "capacity": 90,
            "price_standard": 125.0,
            "price_member": 95.0,
            "price_child": 80.0,
            "hold_minutes": 10,
        },
        {
            "id": "show-003",
            "film_id": "film-midnight",
            "starts_at": (now + timedelta(hours=7)).isoformat(timespec="minutes"),
            "hall": "Henning",
            "venue": "Cinemateket",
            "capacity": 64,
            "price_standard": 110.0,
            "price_member": 84.0,
            "price_child": 70.0,
            "hold_minutes": 8,
        },
    ]


MEMBERS = [
    {
        "id": "member-001",
        "name": "Amalie Stage",
        "email": "amalie@example.com",
        "tier": "Årskort",
        "status": "Aktiv",
        "points": 340,
        "expires_in_days": 219,
    },
    {
        "id": "member-002",
        "name": "Jonas Riis",
        "email": "jonas@example.com",
        "tier": "Plus",
        "status": "Aktiv",
        "points": 160,
        "expires_in_days": 102,
    },
]


PRESET_STATES = {
    "show-001": {
        "sold": ["C4", "C5", "C6", "D4", "D5", "E5", "E6", "F5", "F6", "G5"],
        "reserved": ["B8", "B9", "C8"],
        "blocked": ["A1", "A2"],
    },
    "show-002": {
        "sold": ["C3", "C4", "C5", "C6", "D3", "D4", "D5", "D6", "E4", "E5", "F4", "F5"],
        "reserved": ["G8", "G9", "H8", "H9"],
        "blocked": ["A10", "A11"],
    },
    "show-003": {
        "sold": ["D4", "D5", "E4", "E5", "F4", "F5"],
        "reserved": ["B2", "B3"],
        "blocked": ["A7", "A8"],
    },
}


def seat_layout_for_show(showtime_id: str) -> list[dict[str, object]]:
    rows = "ABCDEFGH"
    numbers = range(1, 10)
    presets = PRESET_STATES.get(showtime_id, {})
    seats = []
    for row in rows:
        for number in numbers:
            code = f"{row}{number}"
            seat_type = "standard"
            if row == "A" and number in (4, 5):
                seat_type = "accessible"
            if number in (1, 9):
                seat_type = "aisle"
            status = "available"
            if code in presets.get("blocked", []):
                status = "blocked"
            elif code in presets.get("reserved", []):
                status = "reserved"
            elif code in presets.get("sold", []):
                status = "sold"
            seats.append(
                {
                    "code": code,
                    "row_label": row,
                    "seat_number": number,
                    "seat_type": seat_type,
                    "status": status,
                }
            )
    return seats


def historical_activity() -> list[dict[str, object]]:
    today = datetime.now().replace(hour=13, minute=0, second=0, microsecond=0)
    activity = []
    base_revenue = [4200, 5100, 4800, 6200, 7100, 5600, 6900, 7500, 8100, 9200, 8800, 9400]
    channels = ["web", "web", "member", "web", "pos", "member", "web", "pos", "member", "web", "pos", "member"]
    for offset, revenue in enumerate(base_revenue):
        timestamp = today - timedelta(days=len(base_revenue) - offset)
        activity.append(
            {
                "date": timestamp.date().isoformat(),
                "revenue": revenue,
                "orders": 18 + offset,
                "channel": channels[offset],
            }
        )
    return activity
