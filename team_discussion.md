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
