#SETUP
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


#OUPUT
#Sheet ready: https://docs.google.com/spreadsheets/d/1RpeXPbJykFbVBDlAlI7aYkZGOuuir0i28dl7ct_bqTs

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



!pip install -q langchain langchain-groq


import os
from google.colab import userdata
os.environ["GROQ_API_KEY"] = userdata.get("AIagentsession2")   # LangChain reads it from here

from langchain_groq import ChatGroq
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.3)


from typing import Literal
from pydantic import BaseModel, Field

class Intent(BaseModel):
    intent: Literal["booking", "faq", "other"] = Field(
        description="booking = wants to book a ticket; faq = asks about fares, bus timings or travel policies; other = anything else"
    )

classifier = llm.with_structured_output(Intent)        # structured output router

def handle(message: str) -> str:
    intent = classifier.invoke(message).intent        # 1. sort
    if intent == "booking":                           # 2. route
        return take_booking(message)
    elif intent == "faq":
        return answer_faq(message)
    else:
        return "I can help with bus ticket bookings, fares, timings and travel policies. What would you like?"

from typing_extensions import TypedDict

class BookingState(TypedDict):
    message: str     # what the passenger wrote
    intent: str      # filled in by the classify step
    reply: str       # final response sent back to the passenger


from langgraph.graph import StateGraph, START, END

def classify(state: BookingState) -> dict:
    return {"intent": classifier.invoke(state["message"]).intent}

def answer_faq(state: BookingState) -> dict:
    return {"reply": search_policy.invoke(state["message"])}

builder = StateGraph(BookingState)          # 1. a new graph that uses our state
builder.add_node("classify", classify)     # 2. add the steps
builder.add_node("faq", answer_faq)
builder.add_edge(START, "classify")        # 3. connect them
builder.add_edge("classify", "faq")
builder.add_edge("faq", END)
graph = builder.compile()                  # 4. compile before running

result = graph.invoke({"message": "What is the luggage limit?"})
print(result["reply"])

#OUTPUT
# Each passenger may carry up to 15 kg of luggage plus one small cabin bag.
# Every passenger must carry a valid government-issued photo ID during boarding.
# Children aged 5 and above require a separate ticket; infants under 5 travel free on lap.


from IPython.display import Image, display
display(Image(graph.get_graph().draw_mermaid_png()))     # visual graph inside Colab

for step in graph.stream({"message": "What is the luggage limit?"}, stream_mode="updates"):
    print(step)       # {'classify': {'intent': 'faq'}} then {'faq': {'reply': '...'}}


!pip install -q langgraph


import os
from google.colab import userdata

# Retrieve the Groq API key from Colab Secrets (add it to the Secrets tab on the left sidebar)
try:
    os.environ["GROQ_API_KEY"] = userdata.get("AIagentsession2")
except Exception:
    print("Please add GROQ_API_KEY to your Colab Secrets.")

# Initialize the LLM with a valid Groq model
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)



from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langchain.agents import create_agent

class BookingState(TypedDict):
    message: str
    intent: str
    reply: str

class Intent(BaseModel):
    intent: Literal["booking", "faq", "other"] = Field(
        description="booking = wants to book bus tickets; faq = asks about fares, bus timings or "
                    "travel policies; other = greetings or anything unrelated to bus ticket booking"
    )

classifier = llm.with_structured_output(Intent)




FAQ_PROMPT = """You answer questions for SwiftRoute Travels.
Use get_ticket_fare for fares, get_bus_timings for schedules and search_policy for policies. Never guess.
If the answer isn't found, say "I'll check with the travel desk." Under 50 words."""

BOOKING_PROMPT = """You take bus ticket bookings for SwiftRoute Travels.
Use get_ticket_fare for totals. Before book_ticket, make sure you have name, destination, seats and
travel date; ask for anything missing. After booking, read the ticket details back. Under 60 words."""

faq_agent = create_agent(
    model=llm,
    tools=[search_policy, get_ticket_fare, get_bus_timings],
    system_prompt=FAQ_PROMPT,
)
booking_agent = create_agent(
    model=llm,
    tools=[get_ticket_fare, book_ticket],
    system_prompt=BOOKING_PROMPT,
)


def classify(state: BookingState) -> dict:
    return {"intent": classifier.invoke(state["message"]).intent}

def ask_agent(agent, message: str) -> str:
    result = agent.invoke({"messages": [{"role": "user", "content": message}]})
    return result["messages"][-1].content

def answer_faq(state: BookingState) -> dict:
    return {"reply": ask_agent(faq_agent, state["message"])}

def take_booking(state: BookingState) -> dict:
    return {"reply": ask_agent(booking_agent, state["message"])}

def other(state: BookingState) -> dict:
    return {"reply": "Hello from SwiftRoute Travels! I can help with bus ticket bookings, fares, timings and travel policies."}

def route(state: BookingState) -> str:
    return state["intent"]

builder = StateGraph(BookingState)
builder.add_node("classify", classify)
builder.add_node("faq", answer_faq)
builder.add_node("booking", take_booking)
builder.add_node("other", other)
builder.add_edge(START, "classify")
builder.add_conditional_edges("classify", route, {"booking": "booking", "faq": "faq", "other": "other"})
builder.add_edge("faq", END)
builder.add_edge("booking", END)
builder.add_edge("other", END)
graph = builder.compile()

from IPython.display import Image, display
display(Image(graph.get_graph().draw_mermaid_png()))



tests = [
    "What are the bus timings to Hyderabad?",
    "I'm Karthik, book 2 AC sleeper seats to Hyderabad for 28 Nov",
    "Good morning!",
    "What is the luggage limit and cancellation policy?",
]

for msg in tests:
    print("\nPassenger:", msg)
    for step in graph.stream({"message": msg}, stream_mode="updates"):
        print("  ", step)

#OUTPUT
# Passenger: What are the bus timings to Hyderabad?
#    {'classify': {'intent': 'faq'}}
#    {'faq': {'reply': 'Buses to Hyderabad depart daily at\u202f8:00\u202fPM and\u202f10:30\u202fPM.'}}

# Passenger: I'm Karthik, book 2 AC sleeper seats to Hyderabad for 28 Nov
#    {'classify': {'intent': 'booking'}}
#    {'booking': {'reply': 'Karthik, your 2 AC Sleeper seats to Hyderabad on 28\u202fNov are booked. Total: Rs\u202f2300.'}}

# Passenger: Good morning!
#    {'classify': {'intent': 'other'}}
#    {'other': {'reply': 'Hello from SwiftRoute Travels! I can help with bus ticket bookings, fares, timings and travel policies.'}}

# Passenger: What is the luggage limit and cancellation policy?
#    {'classify': {'intent': 'faq'}}
#    {'faq': {'reply': 'Each passenger may carry up to **15\u202fkg** of luggage plus one small cabin bag.  \n\nTickets can be **cancelled or rescheduled up to 6\u202fhours before departure** with a **10\u202f% cancellation fee**.'}}








