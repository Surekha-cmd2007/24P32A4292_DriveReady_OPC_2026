import csv
import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()  # reads GROQ_API_KEY from .env
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)

TICKET_PRICES = {
    "standard": 500,
    "vip": 1200,
    "student": 300,
}

BOOKING_FIELDS = [
    "name",
    "ticket_type",
    "qty",
    "event_date",
    "seat_preference",
    "total",
]


def save_booking(booking: dict, path: str = "data/bookings.csv") -> None:
    """Append one approved ticket booking to the bookings CSV file."""
    parent_dir = os.path.dirname(path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=BOOKING_FIELDS,
            extrasaction="ignore",
        )
        if is_new:
            writer.writeheader()
        writer.writerow(booking)