EXTRA_TOOLS entry:
{
  "name": "fare_rules",
  "description": "Looks up the text of Larkspur's handbook and returns the rule that explains why a customer does or does not get something: a free change, a refund, a hotel, a meal. Use it when the customer asks 'why', disputes a decision, or wants the rule behind an answer.",
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {"type": "string", "description": "2-4 keywords naming the rule using words likely to appear in the handbook (e.g. 'free change delay' , 'hotel overnight' , 'refund cancellation'.) Not a full sentence, leave out the customer's feelings or names."},
      "booking_code": {"type": "string", "description": "The booking code (PNR) of the reservation to look up."}
    },
    "required": ["topic", "booking_code"]
  }
}

Function:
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

Probe (build2_probe.txt):
M3XR8T
Whitaker
Why can't I change my flight for free?


#---------------------
EXTRA_TOOLS: List[Dict[str, Any]] = [   # ✏️ Build 2, step 2.1: schemas for the tools you add
    {   
        #Nilesh Ghadshi
        "name": "departures_in_window",
        "description": (
            "find flights departing from an airport during specified time "
            "window on a given date. The assistant should resolve natural "
            "language preiod such as 'morning',a'fternoon' or 'evening' "
            "into concrete time before calling the tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": ("Airport code,e.g. SMF,DEN") },
                "date": {"type": "string", "description": ("Flight Date in YYYY-MM-DD fromat") },
                "departure_after": {"type": "string", "description": ("Start time of departure in HH:MM") },
                "departure_before": {"type": "string", "description": ("End time of departure in HH:MM") }
            },
            "required": ["origin", "date","departure_after","departure_before"],
        },
    },
]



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
        return {"message": "No flights found for selected time window", "flights": []}

    return {"flights": matches}


