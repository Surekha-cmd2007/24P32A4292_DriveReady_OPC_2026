import uuid
from langgraph.types import Command
from graph import graph

while True:
    msg = input("\nCustomer (or 'quit'): ").strip()
    if msg.lower() == "quit":
        break

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}  # one thread per booking
    try:
        result = graph.invoke({"message": msg}, config)
        if "__interrupt__" in result:
            booking = result["__interrupt__"][0].value["booking"]
            print(
                f"AGENT, approve? {booking['name']} · {booking['qty']} x {booking['ticket_type']} · "
                f"{booking['event_date']} · seat={booking['seat_preference']} · Rs {booking['total']}"
            )
            answer = input("yes / no: ")
            result = graph.invoke(Command(resume=answer), config)
        print("Bot:", result["reply"])
    except Exception as e:
        print(
            "Bot: Sorry, I couldn't read that booking request. "
            "Please send your name, ticket type (standard/vip/student), quantity, and date."
        )
        print("   (error:", e, ")")