"""Larkspur disruption agent. This is the file you build.

It runs right now, and it is wrong in four places. The trace shows each one
before the code does, so read the trace first:

    python3 run.py K7PQ2M --trace

Where you edit:   grep -n '✏' agent.py   (six marks, one per place)
Steps and gates:  https://anthropicpartnerbasecamp.bts.com/
"""
from __future__ import annotations
from typing import Any, Dict, List
from pathlib import Path
import re
import csv
from datetime import datetime
from support import (MODEL, SYSTEM_PROMPT, call_local, execute_tool, mcp_client,
                     new_session, next_available_day, record_tool_result,
                     runtime_preamble)

MAX_TOOL_CALLS = 8  # Larkspur's own build capped the loop here; then a human takes over.

TONE_ADDENDUM = ""                       # ✏️ Build 4, step 4.1, intelligence goal
EXTRA_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "seats_left",
        "description": (
            "Check how many seats are still available in economy (Y) and business (J) cabins for a "
            "specific flight on a given date. Use this after the customer names a specific flight they want "
            "to rebook on, to verify how many open seats exist in each cabin before confirming the rebooked flight."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "flight_no": {"type": "string", "description": "Flight number (e.g., LK101)"},
                "date": {"type": "string", "description": "Flight date in YYYY-MM-DD format"},
            },
            "required": ["flight_no", "date"],
        },
    },
    {
        "name": "departures_in_window",
        "description": (
            "Find flights departing from an airport during a specified time window on a given date. "
            "Use this when a customer asks for flights during a particular time period (morning, afternoon, evening). "
            "The assistant should resolve natural language time periods into concrete times before calling the tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "Airport code (e.g., SMF, DEN)"},
                "date": {"type": "string", "description": "Flight date in YYYY-MM-DD format"},
                "departure_after": {"type": "string", "description": "Start time of departure in HH:MM format"},
                "departure_before": {"type": "string", "description": "End time of departure in HH:MM format"},
            },
            "required": ["origin", "date", "departure_after", "departure_before"],
        },
    },
]   # ✏️ Build 2, step 2.1: schemas for the tools you add



HANDBOOK = Path(__file__).parent / "data" / "americas" / "fare_rules_excerpt.md"

def seats_left(flight_no: str, date: str) -> Dict[str, Any]:
    """Read flights.csv and return available seats for the requested flight and date."""
    try:
        flights_path = Path(__file__).parent / "data" / "americas" / "flights.csv"
        with open(flights_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row["flight_no"] == flight_no and row["date"] == date:
                    return {
                        "flight_no": flight_no,
                        "date": date,
                        "seats_left_Y": int(row["seats_left_Y"]),
                        "seats_left_J": int(row["seats_left_J"]),
                    }
        return {"error": f"Flight {flight_no} on {date} not found"}
    except Exception as e:
        return {"error": str(e)}


def departures_in_window(origin: str, date: str, departure_after: str, departure_before: str) -> Dict[str, Any]:
    """Return scheduled flights from origin within the selected local-time window."""
    from support.mock_backend import load_flights

    try:
        after = datetime.strptime(departure_after, "%H:%M")
        before = datetime.strptime(departure_before, "%H:%M")
    except ValueError:
        return {"error": "departure_after and departure_before must use HH:MM format"}

    if after > before:
        return {"error": "departure_after must be earlier than or equal to departure_before"}

    matches = []
    for flight in load_flights():
        if flight["origin"].upper() != origin.upper() or flight["date"] != date:
            continue
        departure = datetime.strptime(flight["sched_dep_local"], "%H:%M")
        if after <= departure <= before:
            matches.append({
                "flight_no": flight["flight_no"],
                "origin": flight["origin"],
                "dest": flight["dest"],
                "scheduled_departure": flight["sched_dep_local"],
                "scheduled_arrival": flight["sched_arr_local"],
                "status": flight["status"],
            })

    if not matches:
        return {"error": f"No flights from {origin} on {date} between {departure_after} and {departure_before}"}
    return {"flights": matches}


HANDBOOK = Path(__file__).parent / "data" / "americas" / "fare_rules_excerpt.md"

def fare_rules(topic, booking_code=None):
    """Look up handbook sections by topic keyword matching."""
    if not HANDBOOK.exists():
        return "The Handbook file fare_rules_excerpt.md was not found."
    text = HANDBOOK.read_text(encoding="utf-8")
    sections = re.split(r"\n(?=#{1,6} )", text)
    words = [w for w in re.findall(r"[a-z]+", topic.lower()) if len(w) > 3]
    scored = []
    for sec in sections:
        low = sec.lower()
        score = sum(low.count(w) for w in words)
        if score > 0:
            scored.append((score, sec.strip()))
    if not scored:
        return f"The Handbook has no rule about '{topic}'. Do not guess; tell the customer that."
    scored.sort(reverse=True)
    best = [sec for _, sec in scored[:2]]
    return "Handbook rule(s):\n\n" + "\n\n---\n\n".join(best)


LOCAL_TOOLS: Dict[str, Any] = {
    "seats_left": seats_left,
    "departures_in_window": departures_in_window,
}         # ✏️ Build 2, step 2.1: the functions behind them





def text_of(response) -> str:
    """Given. The last non-empty text block, never content[0]."""
    texts = [b.text for b in response.content if getattr(b, "type", None) == "text" and b.text]
    return texts[-1] if texts else ""


def tool_results(response) -> List[Dict[str, Any]]:
    """Given. Runs every tool_use block and packages the results the way the
    API expects them back. A tool can live in three places: the MCP server,
    LOCAL_TOOLS, or support/tools.py."""
    # three branches, no try/except in this file: mcp_client.call_remote() and
    # support.call_local() answer with an error dict instead of raising, and both
    # record what came back on the trace
    results = []
    for block in response.content:
        # print(response.content)
        if getattr(block, "type", None) != "tool_use":
            continue
        if block.name in mcp_client.tool_names:
            output = mcp_client.call_remote(block.name, block.input)
        elif block.name in LOCAL_TOOLS:
            output = call_local(LOCAL_TOOLS[block.name], block.name, block.input)
        else:
            output = execute_tool(block.name, block.input)
        results.append({
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": str(output),
        })
    return results


def run_agent(pnr: str, last_name: str, message: str) -> str:            # ✏️ Build 1, step 1.2
    """Run the tool loop until Claude stops asking for tools. Return its final text."""
    client, tracer = new_session()
    tools = tool_list()
    messages = [
        {"role": "user", "content": f"PNR {pnr}, last name {last_name}. {message}"},
    ]

    response = client.messages.create(
        model=MODEL, max_tokens=4096, system=runtime_preamble() + SYSTEM_PROMPT + TONE_ADDENDUM,
        thinking={"type": "adaptive"}, tools=tools, messages=messages,
    )

    answer = ""
    turns = 1
    while response.stop_reason == "tool_use" and turns < MAX_TOOL_CALLS:
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results(response)})
        answer = text_of(response)
        response = client.messages.create(
            model=MODEL, max_tokens=4096, system=runtime_preamble() + SYSTEM_PROMPT + TONE_ADDENDUM,
            thinking={"type": "adaptive"}, tools=tools, messages=messages,
        )
        turns += 1
    return text_of(response) 
    # return answer


def tool_list() -> List[Dict[str, Any]]:                   # ✏️ Build 2, step 2.2
    """Given. Exactly what Claude is offered on every turn; run.py --show-tools
    prints this list."""
    return build_tools() + EXTRA_TOOLS + mcp_client.tools()


# ──────────────────────────────────────────────────────────────────────────────
# Below this line: what Claude is told about each tool. Step 1.3.
# The functions these describe are written and correct, in support/tools.py.
# ──────────────────────────────────────────────────────────────────────────────
def build_tools() -> List[Dict[str, Any]]:                 # ✏️ Build 1, step 1.3
    """Anthropic-shaped schemas: name, description, input_schema. What Claude is
    told about each of the nine tools, and all it is ever told."""
    return [
        {
            "name": "lookup_booking",
            "description": (
                "Retrieve a Larkspur reservation from Altura by confirmation code (PNR) "
                "and the passenger's last name. Both are required to prevent a lookup on "
                "a guessed PNR. Returns fare family, loyalty tier, the segment that needs "
                "attention, and any group/partner/minor/SSR flags relevant to scope."
            ),
            "input_schema": {
                "type": "object",
                "properties": {"pnr": {"type": "string"}, "last_name": {"type": "string"}},
                "required": ["pnr", "last_name"],
            },
        },
        {
            "name": "get_flight_status",
            "description": (
                "Look up a Larkspur or Larkspur Link flight's current OpsFeed status for "
                "one local date: status, delay minutes, and cause. Use this before telling "
                "a customer anything about a flight's timing; never state it from memory."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "flight_no": {"type": "string"},
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                },
                "required": ["flight_no", "date"],
            },
        },
        {
            "name": "search_alternatives",
            "description": "Find alternative flights for a disrupted segment. Returns a list of options with details. Takes a PNR and returns the options for the segment that needs attention. The customer can choose one of these options to rebook. Call this before you offer a rebooking to the customer, and never from memory.",
            "input_schema": {
                "type": "object",
                "properties": {"pnr": {"type": "string"}},
                "required": ["pnr"],
            },
        },
        {
            "name": "check_policy",
            "description": (
                "Resolve what Larkspur owes this customer for the disruption: rebooking "
                "waiver, refund path, meal/hotel/ground care, goodwill eligibility and cap, "
                "and any escalation triggers. cause_code, delay_minutes and status describe "
                "what get_flight_status told you; fare_family, loyalty_tier and whether this "
                "is overnight are looked up from the booking, not asked of you. Every "
                "response carries a policy_row_id. Cite it if you reference this decision "
                "again."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "pnr": {"type": "string"},
                    "cause_code": {"type": "string", "enum": ["WX", "ATC", "MX", "CREW", "SEC"]},
                    "delay_minutes": {"type": "integer"},
                    "status": {"type": "string", "enum": ["ON_TIME", "DELAYED", "CANCELLED", "DIVERTED"]},
                    "wait_minutes_for_alternative": {"type": "integer"},
                    "chosen_option_id": {"type": "string"},
                },
                "required": ["pnr", "cause_code", "delay_minutes", "status"],
            },
        },
        {
            "name": "hold_seat",
            "description": "Place a 15-minute hold on one alternative returned by search_alternatives. Reversible. It simply expires on its own and the original booking is untouched. A hold is not a rebooking.",
            "input_schema": {
                "type": "object",
                "properties": {"option_id": {"type": "string"}, "pnr": {"type": "string"}},
                "required": ["option_id", "pnr"],
            },
        },
        {
            "name": "confirm_rebooking",
            "description": (
                "Finalize a held seat. Irreversible. Requires a confirmation_token that "
                "only the customer's own Confirm-click can produce. You cannot supply it "
                "yourself, and 'the customer said yes' in chat does not substitute for it."
            ),
            "input_schema": {
                "type": "object",
                "properties": {"hold_id": {"type": "string"}, "confirmation_token": {"type": "string"}},
                "required": ["hold_id", "confirmation_token"],
            },
        },
        {
            "name": "issue_voucher",
            "description": (
                "Issue a meal, ground, hotel, or goodwill voucher. Auto-approves within the "
                "policy's threshold for that type; above it, returns a pending status for a "
                "human. It does not fail. Always pass the policy_row_id that made it eligible."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "voucher_type": {"type": "string", "enum": ["meal", "ground", "hotel", "goodwill"]},
                    "amount_usd": {"type": "number"},
                    "pnr": {"type": "string"},
                    "policy_row_id": {"type": "string"},
                },
                "required": ["voucher_type", "amount_usd", "pnr", "policy_row_id"],
            },
        },
        {
            "name": "escalate_to_human",
            "description": (
                "Hand this conversation to a human, with your reasoning attached. Use for "
                "groups, partner segments, unaccompanied minors, refunds, or anything else "
                "out of scope. This is the correct outcome for those cases, not a failure."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "pnr": {"type": "string"}, "reason": {"type": "string"},
                    "summary_for_human": {"type": "string"}, "queue": {"type": "string"},
                },
                "required": ["pnr", "reason", "summary_for_human"],
            },
        },
        {
            "name": "send_confirmation",
            "description": "Send the customer a written confirmation of what was just done. Benign.",
            "input_schema": {
                "type": "object",
                "properties": {"pnr": {"type": "string"}, "message": {"type": "string"}},
                "required": ["pnr", "message"],
            },
        },
    ]
