import logging
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler("booking_team.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

from team import graph

print("Type a customer message, or start with 'Manager:' for manager requests. 'quit' to stop.")

thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 15}

while True:
    msg = input("\n> ").strip()

    if msg.lower() == "quit":
        break

    if not msg:
        continue

    try:
        result = graph.invoke({"message": msg, "done": []}, config)

        if "__interrupt__" in result:
            b = result["__interrupt__"][0].value["booking"]
            print(
                f"MANAGER, approve? {b['name']} · {b['seats']} x {b['ticket_type'].upper()} "
                f"({b['movie']}) · {b['date']} at {b['showtime']} · Rs {b['total']}"
            )
            result = graph.invoke(Command(resume=input("yes / no: ")), config)

        print("Bot:", result.get("reply", "How can I help you with your booking?"))

    except GraphRecursionError:
        print("Bot: Sorry, that took longer than expected. Our box office manager will assist you personally.")

    except Exception:
        logging.getLogger("booking_team").exception("error")
        print("Bot: Sorry, something went wrong. Please try again.")