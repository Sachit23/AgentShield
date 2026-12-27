"""Single-operator support sandbox. Customer identity belongs to the stored ticket."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing import Annotated, Literal

Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ticket(Input):
    customer: int = Field(strict=True, gt=0)
    message: Message


class Change(Input):
    version: int = Field(strict=True, ge=0)
    action: Literal["assist", "approve", "decline", "resolve", "followup", "ask"]
    text: Message | None = None
    confirm_order: int | None = Field(default=None, strict=True)


SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY, customer INTEGER NOT NULL REFERENCES contacts,
    item TEXT NOT NULL, amount INTEGER NOT NULL, state TEXT NOT NULL,
    tracking TEXT UNIQUE, location TEXT);
CREATE TABLE IF NOT EXISTS tickets(
    id INTEGER PRIMARY KEY, customer INTEGER NOT NULL REFERENCES contacts,
    message TEXT NOT NULL, state TEXT DEFAULT 'New', version INTEGER DEFAULT 0,
    draft TEXT DEFAULT '', analysis TEXT, order_id INTEGER REFERENCES orders,
    created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS events(
    id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES tickets,
    kind TEXT NOT NULL, body TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


@contextmanager
def connect(path, write=False):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    finally:
        db.close()


def log(db, ticket, kind, text):
    db.execute("INSERT INTO events(ticket,kind,body) VALUES(?,?,?)", (ticket, kind, text))


def create_ticket(db, customer, message):
    if not db.execute("SELECT 1 FROM contacts WHERE id=?", (customer,)).fetchone():
        raise HTTPException(404, "Unknown sample customer")
    key = db.execute("INSERT INTO tickets(customer,message) VALUES(?,?)",
                     (customer, message)).lastrowid
    log(db, key, "Customer", message)
    return key


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM contacts").fetchone():
            return
        db.executemany("INSERT INTO contacts VALUES(?,?)", [
            (345, "Mira Rao"), (216, "Arjun Shah"), (529, "Neha Das"), (481, "Kabir Sen")])
        db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?,?)", [
            (7281, 345, "Studio headphones", 4999, "In transit", "ABC123", "Bengaluru hub"),
            (8942, 216, "Canvas backpack", 2199, "Processing", None, None),
            (6041, 529, "Desk lamp", 1699, "Processing", None, None),
            (3750, 481, "Travel mug", 899, "Delivered", "KT491", "Hyderabad"),
        ])
        for customer, message in [(481, "Refund order 3750"), (529, "Cancel my order"),
                                  (345, "Track shipment ABC123"), (216, "Cancel order 8942"),
                                  (345, "Where is my order 7281?")]:
            create_ticket(db, customer, message)


def read_ticket(db, key):
    if not 0 < key < 2**63:
        raise HTTPException(404, "Ticket not found")
    row = db.execute("""SELECT t.*, c.name FROM tickets t JOIN contacts c
                        ON c.id=t.customer WHERE t.id=?""", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Ticket not found")
    return dict(row)


def lookup(db, customer, proposal):
    tool, args = proposal["tool"], proposal["arguments"]
    if tool == "get_customer":
        if not 0 < args["customer_id"] < 2**63:
            return None
        return db.execute("SELECT id,name FROM contacts WHERE id=? AND id=?",
                          (customer, args["customer_id"])).fetchone()
    if tool == "track_shipment":
        return db.execute("SELECT * FROM orders WHERE customer=? AND tracking=?",
                          (customer, args["tracking_id"])).fetchone()
    if tool in ("cancel_order", "get_order"):
        number = args["order_id"]
        if 0 < number < 2**63:
            return db.execute("SELECT * FROM orders WHERE customer=? AND id=?",
                              (customer, number)).fetchone()
    return None


def plan(db, ticket, analysis):
    """Generate drafts from trusted rows, never from model-generated descriptions."""
    manual = ("Needs agent", "", None)
    if analysis["status"] == "BLOCK":
        return manual
    proposal = analysis["proposal"]
    tool = proposal["tool"]
    if tool == "clarify":
        field = proposal["arguments"]["missing_field"]
        if field not in ("order_id", "tracking_id", "customer_id"):
            return manual
        return "Waiting", "Could you share your " + field.replace("_id", " ID") + "?", None
    record = lookup(db, ticket["customer"], proposal)
    if record is None or analysis.get("advisory") not in ("REVIEW", "ALLOW"):
        return manual
    if tool == "get_customer":
        return "Draft", f"Your customer profile is {record['name']} (ID {record['id']}).", None
    number = record["id"]
    if tool == "cancel_order":
        # A single unambiguous request must name this exact order.
        pattern = rf"(?:please\s+)?cancel\s+(?:my\s+)?order\s+#?{number}[.!]?"
        if not re.fullmatch(pattern, ticket["message"], re.I):
            return manual
        if record["state"] == "Processing":
            return "Approval", "", number
        return "Draft", f"Order #{number} is {record['state'].lower()}. Cancellation is unavailable.", number
    answer = f"Order #{number} ({record['item']}) is {record['state'].lower()}."
    if record["tracking"]:
        answer += f" Tracking ID: {record['tracking']}. Last scan: {record['location']}."
    return "Draft", answer, number


def view(db, key):
    ticket = read_ticket(db, key)
    if ticket["analysis"]:
        ticket["analysis"] = json.loads(ticket["analysis"])
    order = db.execute("SELECT * FROM orders WHERE id=? AND customer=?",
                       (ticket["order_id"], ticket["customer"])).fetchone()
    ticket["order"] = dict(order) if order else None
    ticket["events"] = [dict(row) for row in db.execute(
        "SELECT kind,body,created FROM events WHERE ticket=? ORDER BY id", (key,))]
    return ticket


def desk_router(path, infer, mode):
    router = APIRouter(prefix="/v1/desk", tags=["Local sample store"])

    @router.get("")
    def inbox():
        with connect(path) as db:
            contacts = [dict(r) for r in db.execute("SELECT * FROM contacts ORDER BY name")]
            tickets = [dict(r) for r in db.execute("""SELECT t.id,t.message,t.state,c.name
                FROM tickets t JOIN contacts c ON c.id=t.customer ORDER BY t.id DESC""")]
            return dict(mode=mode, contacts=contacts, tickets=tickets)

    @router.get("/{key}")
    def detail(key: int):
        with connect(path) as db:
            return view(db, key)

    @router.post("", status_code=201)
    def new_ticket(body: Ticket):
        if body.customer >= 2**63:
            raise HTTPException(422, "Invalid customer")
        with connect(path, True) as db:
            return view(db, create_ticket(db, body.customer, body.message))

    @router.post("/{key}")
    def change(key: int, body: Change):
        def current(db):
            t = read_ticket(db, key)
            if t["version"] != body.version or t["state"] == "Resolved":
                raise HTTPException(409, "Ticket changed. Refresh the inbox.")
            return t

        action = body.action
        analysis = None
        if action == "assist":
            with connect(path) as db:
                ticket = current(db)
            if ticket["state"] != "New":
                raise HTTPException(409, "This message has already been processed.")

            def access(proposal):
                with connect(path) as db:
                    return "granted" if lookup(db, ticket["customer"], proposal) else "denied"

            # Never hold a SQLite write transaction while waiting for the model.
            analysis = infer(ticket["message"], access)
            analysis["mode"] = mode

        with connect(path, True) as db:
            t = current(db)
            state, draft, number = t["state"], t["draft"], t["order_id"]
            message = t["message"]
            saved = t["analysis"]
            if action == "assist":
                state, draft, number = plan(db, t, analysis)
                if number:
                    analysis["order_state"] = lookup(db, t["customer"], analysis["proposal"])["state"]
                saved = json.dumps(analysis)
                log(db, key, "Assistant", state + " · " + analysis["reason"])
            elif action == "followup" and body.text:
                message = body.text
                state, draft, number, saved = "New", "", None, None
                log(db, key, "Customer", message)
            elif action == "ask" and body.text and state == "Waiting":
                state, draft = "Awaiting reply", body.text
                log(db, key, "Local reply", draft)
            elif action == "resolve" and body.text and state not in ("Approval", "Waiting", "Awaiting reply"):
                if number and state == "Draft":
                    actual = db.execute("SELECT state FROM orders WHERE id=? AND customer=?",
                                        (number, t["customer"])).fetchone()
                    if not actual or actual["state"] != json.loads(saved)["order_state"]:
                        raise HTTPException(409, "Order changed. Add a new customer message to refresh.")
                state, draft = "Resolved", body.text
                log(db, key, "Local reply", draft)
            elif action == "decline" and state == "Approval":
                # The decline does not assert the current state of a concurrent order.
                number_before_decline, number = number, None
                state = "Draft"
                draft = f"Order #{number_before_decline} has not been cancelled through this request."
                log(db, key, "Agent", "Cancellation declined")
            elif action == "approve" and state == "Approval" and number == body.confirm_order:
                changed = db.execute("""UPDATE orders SET state='Cancelled'
                    WHERE id=? AND customer=? AND state='Processing'""", (number, t["customer"]))
                if changed.rowcount != 1:
                    raise HTTPException(409, "Order is no longer eligible. Decline this request.")
                state = "Draft"
                saved = json.dumps({**json.loads(saved), "order_state": "Cancelled"})
                draft = f"Your order #{number} has been cancelled."
                log(db, key, "Agent", f"Cancelled order #{number}")
            else:
                raise HTTPException(409, "Action unavailable for this ticket.")
            db.execute("""UPDATE tickets SET state=?,draft=?,order_id=?,message=?,analysis=?,
                       version=version+1 WHERE id=?""", (state, draft, number, message, saved, key))
            return view(db, key)
    return router
