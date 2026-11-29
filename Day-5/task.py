#SET UP
!pip install -q -U langchain langchain-core langchain-groq gspread chromadb

import os
from google.colab import userdata, auth
os.environ["GROQ_API_KEY"] = userdata.get("AIagentsession2")

from langchain_groq import ChatGroq
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

auth.authenticate_user()
import gspread
from google.auth import default
creds, _ = default()
gc = gspread.authorize(creds)

# Run once to create; next time use: sh = gc.open("SwiftRoute Travel Bookings")
sh = gc.create("SwiftRoute Travel Bookings")
ws = sh.sheet1
ws.append_row(["name", "destination", "seats", "travel_date", "ac_sleeper", "total"])
print("Sheet ready:", sh.url)

#OUTPUT
#Sheet ready: https://docs.google.com/spreadsheets/d/1RpeXPbJykFbVBDlAlI7aYkZGOuuir0i28dl7ct_bqTs

#Install and create chromabd
import chromadb

POLICIES = {
    "luggage":      "Each passenger may carry up to 15 kg of luggage plus one small cabin bag.",
    "cancellation": "Tickets can be cancelled or rescheduled up to 6 hours before departure with a 10% fee.",
    "id_proof":     "Every passenger must carry a valid government-issued photo ID during boarding.",
    "sleeper_fare": "Semi-Sleeper is the base fare; AC Sleeper costs Rs 300 extra per seat.",
    "boarding":     "Passengers should reach the boarding point at least 20 minutes before departure.",
    "ladies_seats": "Designated seats are reserved for solo female travellers on every bus.",
    "payment":      "We accept UPI, debit/credit cards, and net banking for confirmed bookings.",
    "refund":       "Refunds for eligible cancellations are processed within 3 to 5 working days.",
    "children":     "Children aged 5 and above require a separate ticket; infants under 5 travel free on lap.",
    "tracking":     "Live bus tracking links are shared 2 hours prior to departure.",
}

client = chromadb.Client()
faq = client.get_or_create_collection(name="swiftroute_policies")
faq.upsert(ids=list(POLICIES.keys()), documents=list(POLICIES.values()))
print(faq.count(), "policies stored")
print(faq.query(query_texts=["Can I cancel my ticket and get a refund?"], n_results=2)["documents"][0])
# root/.cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz: 100%|██████████| 79.3M/79.3M [00:01<00:00, 43.9MiB/s]
# 10 policies stored
# ['Tickets can be cancelled or rescheduled up to 6 hours before departure with a 10% fee.', 'Refunds for eligible cancellations are processed within 3 to 5 working days.']
from typing import Literal
from pydantic import BaseModel, Field
from langchain.tools import tool

FARES = {
    "hyderabad": 850,
    "bangalore": 1200,
    "chennai": 1100,
    "vijayawada": 450,
    "tirupati": 950,
}

TIMINGS = {
    "hyderabad": "8:00 PM & 10:30 PM",
    "bangalore": "6:30 PM & 9:00 PM",
    "chennai": "7:15 PM & 10:00 PM",
    "vijayawada": "7:00 AM, 2:00 PM & 9:30 PM",
    "tirupati": "7:30 PM & 9:45 PM",
}

class TicketBooking(BaseModel):
    """A bus ticket booking taken from a passenger's chat message."""
    name: str = Field(description="Passenger's first name")
    destination: Literal["hyderabad", "bangalore", "chennai", "vijayawada", "tirupati"] = Field(
        description="Destination city"
    )
    seats: int = Field(description="Number of seats", ge=1)
    travel_date: str = Field(description="Travel date as the passenger said it")
    ac_sleeper: bool = Field(
        default=False,
        description="True if the passenger asked for AC Sleeper; False for Semi-Sleeper"
    )

@tool
def get_ticket_fare(destination: str, seats: int = 1) -> str:
    """Get the base Semi-Sleeper ticket fare in rupees for a destination and seat count.

    Args:
        destination: Destination city, e.g. "hyderabad", "bangalore", "chennai", "vijayawada", or "tirupati"
        seats: Number of seats the passenger wants to book
    """
    fare = FARES.get(destination.lower().strip())
    if fare is None:
        return f"We don't operate buses to '{destination}'. Available routes: {', '.join(FARES)}."
    return f"{seats} x {destination.title()} (Semi-Sleeper) = Rs {fare * seats}"

@tool
def get_bus_timings(destination: str) -> str:
    """Check daily bus departure timings for a destination city, e.g. "hyderabad"."""
    schedule = TIMINGS.get(destination.lower().strip())
    return (
        f"Buses to {destination.title()} depart daily at {schedule}."
        if schedule
        else f"No scheduled buses found for '{destination}'."
    )

@tool
def book_ticket(name: str, destination: str, seats: int, travel_date: str, ac_sleeper: bool = False) -> str:
    """Save a confirmed travel ticket booking to the Bookings sheet.
    Use only when the passenger has given their name, destination, seat count, and travel date."""
    try:
        booking = TicketBooking(
            name=name,
            destination=destination.lower().strip(),
            seats=seats,
            travel_date=travel_date,
            ac_sleeper=ac_sleeper,
        )
    except Exception as e:
        return f"Could not complete booking: {e}. Ask the passenger to correct it."

    ac_upgrade = 300 * booking.seats if booking.ac_sleeper else 0
    total = (FARES[booking.destination] * booking.seats) + ac_upgrade

    ws.append_row([
        booking.name,
        booking.destination,
        booking.seats,
        booking.travel_date,
        "yes" if booking.ac_sleeper else "no",
        total,
    ])
    coach = "AC Sleeper" if booking.ac_sleeper else "Semi-Sleeper"
    return (
        f"Booked: {booking.seats} {coach} seat(s) to {booking.destination.title()} "
        f"for {booking.name} on {booking.travel_date}, Total: Rs {total}."
    )

@tool
def search_policy(question: str) -> str:
    """Search SwiftRoute Travels policies and FAQs: luggage, cancellation, refund,
    ID proof, boarding time, ladies seats, payment, children, and live tracking.
    Use for any policy question, not for fares or bus timings."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])









#THE AGENT WITH MEMORY


from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents import create_agent

SYSTEM = """ROLE:   You are the friendly ticket booking assistant for SwiftRoute Travels.
RULES:  Use get_ticket_fare for prices and get_bus_timings for schedules; never guess them.
        For any policy or rule question, use search_policy and answer ONLY from what it returns.
        If the answer isn't there, say "I'll check with the travel desk."
        Before calling book_ticket, ensure you have name, destination, seats, and travel date; ask if missing.
        After booking, read the ticket details back with the total fare.
FORMAT: Under 60 words, friendly, English or Telugu matching the passenger."""

agent = create_agent(
    model=llm,
    tools=[get_ticket_fare, get_bus_timings, book_ticket, search_policy],
    system_prompt=SYSTEM,
    checkpointer=InMemorySaver(),
)

def chat(thread_id: str, text: str) -> str:
    config = {"configurable": {"thread_id": thread_id}}
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": text}]}, config)
        return result["messages"][-1].content
    except Exception as e:
        print("Agent error:", e)
        return "Sorry, our booking server is a little busy. Please try again in a minute."

print(chat("karthik", "Hi, I'm Karthik. What is the luggage limit and when do buses to Hyderabad leave?"))
print(chat("karthik", "Book 2 AC sleeper seats to Hyderabad for 28 Nov."))
print(chat("ananya", "What is the cancellation policy and refund time?"))
print(chat("karthik", "What's my name, and how many seats did I book?"))
print(chat("rama","hello i am rama.can i get 3 tickets for bangalore on 30 nov"))
print(chat("kohli","hello i am kohli.may i know is there any train for bangalore on dec 31 ?"))
print(chat("rohit","hello my name is rohit.book 3 tickets for chennai on 30 dec"))
print(chat("kohli","i like to book a seat for banglore on dec 31"))
#OUTPUT
# Hi Karthik! You can bring up to 15 kg of luggage plus one small cabin bag. Buses to Hyderabad leave daily at 8:00 PM and 10:30 PM. Let me know if you’d like to book a seat!
# ✅ 2 AC Sleeper seats booked to Hyderabad for Karthik on 28 Nov.  
# Total fare: ₹2,300. Enjoy your trip!
# Sure! You can cancel or reschedule your ticket up to **6 hours before departure**—just a 10 % fee applies. Eligible refunds are processed within **3 to 5 working days**. Let me know if you’d like to cancel or need anything else!
# You’re Karthik, and you booked 2 seats. Enjoy your journey!
# Hi Rama! Your 3 Semi‑Sleeper seats to Bangalore on 30 Nov are booked. Total fare: Rs 3600. Have a safe journey!
# Hi Kohli! I’m here to help with SwiftRoute bus bookings. I don’t have train schedules, but if you’d like a bus to Bangalore on Dec 31, just let me know the number of seats and I’ll check the timings for you.
# Hi Rohit! Your 3 Semi‑Sleeper seats to Chennai on 30 Dec are booked. Total fare: Rs 3300. Have a safe trip!
# Sure thing, Kohli! How many seats would you like to book for the Bangalore trip on Dec 31?










