import csv
import os
import chromadb
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool

load_dotenv()  # reads GROQ_API_KEY from .env
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)

PRICES = {"standard": 250, "vip": 500}

SHOWTIMES = {
    "Interstellar": ["10:30 AM", "2:30 PM", "6:30 PM", "10:00 PM"],
    "Dune: Part Two": ["11:00 AM", "3:00 PM", "7:00 PM", "10:30 PM"],
    "Inception": ["12:00 PM", "4:00 PM", "8:00 PM"],
}

FAQS = {
    "payment":      "We accept UPI, credit/debit cards, and cash at the box office. Group bookings above 6 tickets need a 50% advance via UPI.",
    "cancellation": "Tickets can be cancelled up to 2 hours before showtime for a full refund. No refunds within 2 hours of the show.",
    "seating":      "Standard seats are located in rows A to K. VIP recliner seats are in rows L and M with extra legroom.",
    "outside_food": "Outside food and beverages are not permitted inside the auditoriums.",
    "children":     "Children aged 3 and above require a separate ticket. Children under 3 enter free if seated on a lap.",
    "3d_glasses":   "3D glasses are provided at the auditorium entrance for Rs 50 rental, or you may bring your own.",
    "parking":      "Basement parking is available at Rs 40 for 4 hours for cinema guests.",
    "arrival":      "Please arrive at least 15 minutes before showtime for security check and ticket scanning.",
    "discounts":    "Student and corporate bulk discounts require box office manager approval.",
    "accessibility": "Wheelchair-accessible seating and elevator access are available in all screens.",
    "lost_found":   "Contact the box office desk immediately for any lost items left inside the theater.",
    "box_office":   "The box office opens daily at 9:30 AM and closes 30 minutes after the last show starts.",
}


def save_booking(booking: dict, path: str = "data/bookings.csv") -> None:
    """Append one approved ticket booking to the bookings CSV file."""
    os.makedirs("data", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = ["name", "movie", "seats", "date", "showtime", "ticket_type", "total"]
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(booking)


client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="starlight_cinemas_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


@tool
def get_ticket_price(ticket_type: str, seats: int = 1) -> str:
    """Get the total ticket price in rupees for a number of seats.

    Args:
        ticket_type: Ticket category, either "standard" or "vip"
        seats: Number of tickets/seats the customer wants
    """
    price = PRICES.get(ticket_type.lower().strip())
    if price is None:
        return f"'{ticket_type}' is not a valid ticket type. Available types: {', '.join(PRICES)}."
    return f"{seats} x {ticket_type} ticket(s) = Rs {price * seats}"


@tool
def check_availability(movie: str, date: str = "today") -> str:
    """Check available showtimes and seat status for a movie on a given date."""
    for title, times in SHOWTIMES.items():
        if title.lower() == movie.lower().strip():
            return f"Available showtimes for {title} on {date}: {', '.join(times)} (Standard & VIP seats available)."
    return f"'{movie}' is not currently showing. Now playing: {', '.join(SHOWTIMES.keys())}."


@tool
def search_faq(question: str) -> str:
    """Search Starlight Cinemas' policies and FAQs: payment, cancellation, seating,
    outside food, children, parking, arrival time, and discounts.
    Use for any question about rules or policies, not for ticket prices or showtimes."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])