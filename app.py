from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from billetsystem.database import (
    bootstrap_payload,
    create_experience_session,
    create_membership,
    create_order,
    create_reservation,
    dashboard_payload,
    get_connection,
    get_seat_map,
    hold_seats,
    init_database,
    list_reservations,
    requirements_for_experience,
    scan_qr,
    collect_reservation,
)


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict | list) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


class BilletRequestHandler(BaseHTTPRequestHandler):
    server_version = "BilletSystem/0.1"

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/bootstrap":
            with get_connection() as connection:
                json_response(self, HTTPStatus.OK, bootstrap_payload(connection))
            return
        if parsed.path == "/api/dashboard":
            with get_connection() as connection:
                json_response(self, HTTPStatus.OK, dashboard_payload(connection))
            return
        if parsed.path.startswith("/api/showtimes/") and parsed.path.endswith("/seats"):
            showtime_id = parsed.path.split("/")[3]
            with get_connection() as connection:
                json_response(self, HTTPStatus.OK, {"showtimeId": showtime_id, "seats": get_seat_map(connection, showtime_id)})
            return
        if parsed.path == "/api/reservations":
            with get_connection() as connection:
                json_response(self, HTTPStatus.OK, {"items": list_reservations(connection)})
            return
        if parsed.path == "/api/requirements":
            query = parse_qs(parsed.query)
            experience_id = query.get("experience", ["web"])[0]
            json_response(self, HTTPStatus.OK, {"experienceId": experience_id, "items": requirements_for_experience(experience_id)})
            return
        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self.read_json()
            with get_connection() as connection:
                if parsed.path == "/api/experience":
                    result = create_experience_session(connection, payload["experienceId"])
                    json_response(self, HTTPStatus.CREATED, result)
                    return
                if parsed.path == "/api/hold":
                    result = hold_seats(
                        connection,
                        payload["showtimeId"],
                        payload["seatCodes"],
                        payload["sessionId"],
                        payload["channel"],
                    )
                    json_response(self, HTTPStatus.OK, result)
                    return
                if parsed.path == "/api/reserve":
                    result = create_reservation(
                        connection,
                        payload["showtimeId"],
                        payload["seatCodes"],
                        payload["customerName"],
                        payload.get("customerEmail", ""),
                        payload["sessionId"],
                        payload["channel"],
                    )
                    json_response(self, HTTPStatus.CREATED, result)
                    return
                if parsed.path == "/api/purchase":
                    result = create_order(
                        connection,
                        payload["showtimeId"],
                        payload["seatCodes"],
                        payload["customerName"],
                        payload["customerEmail"],
                        payload["paymentMethod"],
                        payload["channel"],
                        payload["sessionId"],
                        payload.get("ticketType", "standard"),
                        payload.get("createMembership", False),
                        payload.get("membershipTier", "Årskort"),
                    )
                    json_response(self, HTTPStatus.CREATED, result)
                    return
                if parsed.path == "/api/membership":
                    result = create_membership(
                        connection,
                        payload["name"],
                        payload["email"],
                        payload.get("tier", "Årskort"),
                        payload.get("channel", "member"),
                    )
                    json_response(self, HTTPStatus.CREATED, result)
                    return
                if parsed.path == "/api/pos/collect":
                    result = collect_reservation(
                        connection,
                        payload["reference"],
                        payload["paymentMethod"],
                        payload.get("customerName", "Desk sale"),
                        payload.get("customerEmail", "desk@example.com"),
                        payload.get("channel", "pos"),
                        payload["sessionId"],
                    )
                    json_response(self, HTTPStatus.OK, result)
                    return
                if parsed.path == "/api/scan":
                    result = scan_qr(connection, payload["qrCode"], payload.get("channel", "pos"))
                    json_response(self, HTTPStatus.OK, result)
                    return
            self.send_error(HTTPStatus.NOT_FOUND, "Ukendt endpoint")
        except KeyError as error:
            json_response(self, HTTPStatus.BAD_REQUEST, {"error": f"Manglende felt: {error.args[0]}"})
        except ValueError as error:
            json_response(self, HTTPStatus.BAD_REQUEST, {"error": str(error)})

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def serve_static(self, raw_path: str) -> None:
        safe_path = raw_path.lstrip("/") or "index.html"
        candidate = (STATIC_DIR / safe_path).resolve()
        if not str(candidate).startswith(str(STATIC_DIR.resolve())) or not candidate.exists() or candidate.is_dir():
            candidate = STATIC_DIR / "index.html"
        content = candidate.read_bytes()
        content_type, _ = mimetypes.guess_type(candidate.name)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type or 'text/html'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    init_database()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), BilletRequestHandler)
    print(f"Billetsystem demo kører på http://0.0.0.0:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
