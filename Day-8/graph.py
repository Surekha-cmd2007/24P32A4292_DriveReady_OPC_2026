from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, FARE_CHART, save_tc_booking


class TravelTicketRequest(BaseModel):
    """A travel ticket booking request extracted from a passenger's message."""
    passenger_name: str = Field(description="Passenger's first name")
    destination: str = Field(description="Destination station or city")
    travel_class: Literal["sleeper", "ac_3_tier", "ac_2_tier", "general"] = Field(
        description="Coach or travel class"
    )
    passengers: int = Field(description="Number of passengers/tickets", ge=1)
    travel_date: str = Field(description="Journey date as stated by the passenger")
    berth_preference: str = Field(
        default="any",
        description="Berth or seat preference if mentioned (e.g., lower, upper, window, side lower)"
    )


class TCBookingState(TypedDict, total=False):
    message: str
    booking: dict
    approved: bool
    reply: str


extractor = llm.with_structured_output(TravelTicketRequest)


def intake(state: TCBookingState) -> dict:
    """Extract travel booking details and calculate the estimated fare."""
    req = extractor.invoke(state["message"])
    total_fare = FARE_CHART[req.travel_class] * req.passengers
    return {
        "booking": {
            **req.model_dump(),
            "total": total_fare,
        }
    }


def tc_approval(state: TCBookingState) -> dict:
    """Pause execution and ask the Ticket Collector (TC) to approve seat/berth allotment."""
    decision = interrupt({
        "question": "TC Approval: Confirm seat/berth allotment and issue ticket?",
        "booking": state["booking"],
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def issue_ticket(state: TCBookingState) -> dict:
    """Persist the confirmed travel booking and generate a ticket confirmation."""
    b = state["booking"]
    save_tc_booking(b)
    return {
        "reply": (
            f"Ticket Confirmed, {b['passenger_name']}! {b['passengers']} x {b['travel_class'].upper()} "
            f"to {b['destination']} on {b['travel_date']} (berth: {b['berth_preference']}), "
            f"Fare: Rs {b['total']}."
        )
    }


def decline_booking(state: TCBookingState) -> dict:
    return {
        "reply": "Sorry, no berths are available in your requested class right now. The TC will assist you shortly."
    }


def after_approval(state: TCBookingState) -> str:
    return "issue_ticket" if state["approved"] else "decline_booking"


builder = StateGraph(TCBookingState)
builder.add_node("intake", intake)
builder.add_node("tc_approval", tc_approval)
builder.add_node("issue_ticket", issue_ticket)
builder.add_node("decline_booking", decline_booking)

builder.add_edge(START, "intake")
builder.add_edge("intake", "tc_approval")
builder.add_conditional_edges(
    "tc_approval",
    after_approval,
    {
        "issue_ticket": "issue_ticket",
        "decline_booking": "decline_booking",
    },
)
builder.add_edge("issue_ticket", END)
builder.add_edge("decline_booking", END)

graph = builder.compile(checkpointer=InMemorySaver())