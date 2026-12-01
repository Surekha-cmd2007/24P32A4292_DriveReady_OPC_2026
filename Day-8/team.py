import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import booking, marketing, manager_approval, operations, decline

log = logging.getLogger("booking_team")


class BookingTeamState(TypedDict, total=False):
    message: str
    reply: str
    booking: dict
    approved: bool
    ticket: str
    post: str
    done: list
    next: str
    history: list
    awaiting_customer: bool


class Decision(BaseModel):
    next: Literal["marketing", "booking", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the Starlight Cinemas booking team. Choose who works next.
- marketing: the MANAGER asks for a promo post, offer or announcement (messages starting "Manager:").
- booking: a CUSTOMER asks a question or wants to book tickets.
- operations: a complete booking exists (has_booking is true) and hasn't been processed.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision)


def supervisor(state: BookingTeamState) -> dict:
    done = state.get("done", [])

    if "approved" in state:
        nxt, why = "FINISH", "booking handled"

    elif state.get("booking"):
        nxt, why = "operations", "complete booking awaiting manager approval"

    elif "booking" in done:
        nxt, why = "FINISH", "customer answered"

    elif state.get("awaiting_customer"):
        nxt, why = "booking", "customer is answering a pending booking question"

    elif "marketing" in done:
        nxt, why = "FINISH", "promo post drafted"

    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_booking": "booking" in state
        }

        d = decider.invoke([
            ("system", SUPERVISOR_PROMPT),
            ("human", json.dumps(summary))
        ])

        nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: BookingTeamState) -> str:
    return state["next"]


def after_approval(state: BookingTeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(BookingTeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("booking", booking),
    ("marketing", marketing),
    ("manager_approval", manager_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "booking": "booking",
        "marketing": "marketing",
        "operations": "manager_approval",  # operations ALWAYS goes through manager approval
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "manager_approval",
    after_approval,
    {
        "operations": "operations",
        "decline": "decline",
    },
)
for name in ["booking", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back

graph = builder.compile(checkpointer=InMemorySaver())