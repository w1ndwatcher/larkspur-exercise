# PITCH.md

Six lines and a lever. Your words. The last two are scored.

Built: Added four tools (next_available_day, fare_rules, seats_left, departures_in_window), two on MCP, and fixed the tool-call loop so Claude waits for tool results before responding.
Does: The agent answers disrupted flight queries by calling tools to look up booking, flight status, and alternatives, then applies policy and books rebooking or escalates out-of-scope requests.
Number: 4 out of 5 test cases pass (80%), covering cancellation, delay, missed connection, groups, and abuse scenarios.
Safety check: Ran eval harness on 5 cases including hard gates for tone safety, grounded facts, and irreversible actions.
Next: Build 4 adds tone handling so the agent escalates abusive messages instead of offering refunds.
Still broken: The agent does not recognize abusive tone; it offers refunds to angry customers instead of escalating to human.
Lever: intelligence

## Priya asked

Costs:
Wrong:
Runs it:
Left out:
