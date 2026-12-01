import logging
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import llm, PRICES, get_ticket_price, check_availability, search_faq, save_booking

log = logging.getLogger("booking_team")


class Booking(BaseModel):
    name: str = Field(description="Customer's first name")
    movie: Literal["Interstellar", "Dune: Part Two", "Inception"] = Field(description="Movie title")
    seats: int = Field(description="Number of tickets/seats", ge=1)
    date: str = Field(description="Show date as the customer said it")
    showtime: str = Field(description="Showtime (e.g., 6:00 PM, evening, matinee)")
    ticket_type: Optional[Literal["standard", "vip"]] = Field(
        default=None,
        description="'vip' for VIP/recliner seats, 'standard' for regular seats, None if not specified"
    )


class BookingCheck(BaseModel):
    complete: bool = Field(
        description="True only if name, movie, seats, date, showtime, and ticket_type are ALL given"
    )
    booking: Optional[Booking] = Field(default=None, description="Fill only when complete is true")


BOOKING_PROMPT = """You are the Ticket Booking Assistant for Starlight Cinemas.

Use get_ticket_price, check_availability, and search_faq; never guess.

IMPORTANT BOOKING RULES:
- Remember all information from previous messages.
- Combine the customer's latest message with earlier messages.
- Never ask again for information the customer has already provided.
- If the customer says "regular" or "normal", set ticket_type to "standard".
- If the customer says "VIP" or "recliner", set ticket_type to "vip".
- Do not replace an already selected movie or seat count unless the customer changes it.
- For a booking, collect: name, movie, number of seats, date, showtime, and ticket type (standard or VIP).
- Ask only for the missing information.
- When all details are available, tell the customer the total price and that the box office manager will confirm the reservation.

Keep replies under 60 words."""

booking_agent = create_agent(
    model=llm, 
    tools=[get_ticket_price, check_availability, search_faq], 
    system_prompt=BOOKING_PROMPT
)

checker = llm.with_structured_output(
    BookingCheck,
    method="json_schema"
)


def booking(state: dict) -> dict:
    history = state.get("history", [])

    messages = history + [
        {"role": "user", "content": state["message"]}
    ]

    result = booking_agent.invoke({"messages": messages})
    reply = result["messages"][-1].content

    conversation = messages + [
        {"role": "assistant", "content": reply}
    ]

    conversation_text = "\n".join(
        msg["content"] for msg in conversation
    )

    check = checker.invoke(conversation_text)

    is_complete = bool(
        check.complete and check.booking and check.booking.ticket_type is not None
    )

    update = {
        "reply": reply,
        "history": conversation,
        "done": state.get("done", []) + ["booking"],
        "awaiting_customer": not is_complete
    }

    if is_complete:
        b = check.booking.model_dump()
        # Assuming PRICES is structured like {"standard": 250, "vip": 500}
        b["total"] = PRICES[b["ticket_type"]] * b["seats"]
        update["booking"] = b
        update["awaiting_customer"] = False

    log.info("booking: details=%s", update.get("booking"))

    return update


def marketing(state: dict) -> dict:
    post = llm.invoke([
        ("system", "You write short, exciting social media posts for Starlight Cinemas. "
                   "Under 40 words. Never invent ticket prices or discounts not provided."),
        ("human", state["message"])
    ]).content
    log.info("marketing: promo post written")
    return {
        "post": post, 
        "reply": "Draft promo post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"]
    }


def manager_approval(state: dict) -> dict:
    decision = interrupt({"question": "Approve this ticket reservation?", "booking": state["booking"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("manager_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    b = state["booking"]
    save_booking(b)
    ticket = (
        f"E-TICKET · Starlight Cinemas\n"
        f"Guest: {b['name']} · {b['seats']} x {b['ticket_type'].upper()} ({b['movie']})\n"
        f"Show: {b['date']} at {b['showtime']}\n"
        f"Total Paid: Rs {b['total']}"
    )
    log.info("operations: saved and issued ticket for Rs %s", b["total"])
    return {
        "ticket": ticket, 
        "reply": f"Booking Confirmed, {b['name']}!\n{ticket}",
        "done": state.get("done", []) + ["operations"]
    }


def decline(state: dict) -> dict:
    log.info("decline: manager declined booking")
    return {
        "reply": "Sorry, we can't confirm these seats right now (the show may be full). Our support team will contact you shortly."
    }