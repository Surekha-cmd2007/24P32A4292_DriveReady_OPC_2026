from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, TICKET_PRICES, save_booking


class TicketRequest(BaseModel):
    """A ticket booking request extracted from a customer's message."""
    name: str = Field(description="Passenger or attendee's first name")
    ticket_type: Literal["standard", "vip", "student"] = Field(description="Ticket category")
    qty: int = Field(description="Number of tickets requested", ge=1)
    event_date: str = Field(description="Event or travel date as stated by the customer")
    seat_preference: str = Field(
        default="any",
        description="Seat or section preference if mentioned (e.g., aisle, front row, balcony)"
    )


class BookingState(TypedDict, total=False):
    message: str
    booking: dict
    approved: bool
    reply: str


extractor = llm.with_structured_output(TicketRequest)


def intake(state: BookingState) -> dict:
    """Extract booking details and calculate the estimated total."""
    req = extractor.invoke(state["message"])
    total = TICKET_PRICES[req.ticket_type] * req.qty
    return {
        "booking": {
            **req.model_dump(),
            "total": total,
        }
    }


def agent_approval(state: BookingState) -> dict:
    """Pause execution and ask a booking agent or coordinator to confirm."""
    decision = interrupt({
        "question": "Approve and issue this ticket booking?",
        "booking": state["booking"],
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def issue_tickets(state: BookingState) -> dict:
    """Persist the confirmed booking and generate a confirmation reply."""
    b = state["booking"]
    save_booking(b)
    return {
        "reply": (
            f"Booked, {b['name']}! {b['qty']} x {b['ticket_type']} ticket(s) "
            f"for {b['event_date']} (seat: {b['seat_preference']}), Rs {b['total']}."
        )
    }


def decline_booking(state: BookingState) -> dict:
    return {
        "reply": "Sorry, we couldn't complete your ticket booking right now. An agent will follow up shortly."
    }


def after_approval(state: BookingState) -> str:
    return "issue_tickets" if state["approved"] else "decline_booking"


builder = StateGraph(BookingState)
builder.add_node("intake", intake)
builder.add_node("agent_approval", agent_approval)
builder.add_node("issue_tickets", issue_tickets)
builder.add_node("decline_booking", decline_booking)

builder.add_edge(START, "intake")
builder.add_edge("intake", "agent_approval")
builder.add_conditional_edges(
    "agent_approval",
    after_approval,
    {
        "issue_tickets": "issue_tickets",
        "decline_booking": "decline_booking",
    },
)
builder.add_edge("issue_tickets", END)
builder.add_edge("decline_booking", END)

graph = builder.compile(checkpointer=InMemorySaver())