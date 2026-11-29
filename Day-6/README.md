# SwiftRoute Travels — AI Ticket Booking Agent
A conversational bus ticket booking agent built in Google Colab using **LangChain**, **LangGraph**, **Groq (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`)**, **ChromaDB**, **Pydantic**, and **Google Sheets (`gspread`)**[cite: 5]. The agent combines semantic policy retrieval (RAG), tool-based fare and schedule lookups, live Google Sheets booking logging, and a `StateGraph` intent router that directs incoming passenger messages to specialized `faq`, `booking`, or `other` handlers[cite: 5].



## Agent Architecture & Notebook Flow

The notebook sets up the shared travel booking resources and then builds a LangGraph routing workflow[cite: 5]:

* **Setup, LLM & Google Sheets Initialization:** Installs `langchain`, `langchain-core`, `langchain-groq`, `gspread`, and `chromadb`; loads the Groq API key from Colab secrets (`AIagentsession2`); authenticates Google credentials; and creates the `SwiftRoute Travel Bookings` spreadsheet with headers `name`, `destination`, `seats`, `travel_date`, `ac_sleeper`, and `total`[cite: 5].
* **Policy Knowledge Base (ChromaDB):** Stores 10 travel policies (luggage limits, cancellation/rescheduling rules, ID proof, AC sleeper pricing, boarding time, ladies' seats, payment methods, refund timelines, child ticket rules, and live tracking) in the `swiftroute_policies` ChromaDB collection[cite: 5].
* **Data, `TicketBooking` Schema & Custom Tools:** Defines route fares and daily departure timings for **Hyderabad**, **Bangalore**, **Chennai**, **Vijayawada**, and **Tirupati**; validates bookings with the Pydantic `TicketBooking` model (`seats >= 1`, `ac_sleeper` defaulting to `False`); and exposes `get_ticket_fare`, `get_bus_timings`, `book_ticket` (adding Rs 300/seat for AC Sleeper and appending rows to Google Sheets), and `search_policy`[cite: 5].
* **Checkpointed Multi-Thread Agent:** Creates a stateful agent with `InMemorySaver()` to handle multi-turn conversations across separate `thread_id` sessions (`karthik`, `ananya`, `rama`, `kohli`, `rohit`)[cite: 5].
* **LangGraph Intent Router (`StateGraph`):** Defines `BookingState` (`message`, `intent`, `reply`) and uses `Intent` (`Literal["booking", "faq", "other"]`) via `llm.with_structured_output(Intent)` to classify messages and route them conditionally to `faq_agent`, `booking_agent`, or a fallback `other` node, with Mermaid graph visualization and streaming updates[cite: 5].



## Supported Routes & Pricing

| Destination | Base Semi-Sleeper Fare | AC Sleeper Fare (+Rs 300/seat) | Daily Departure Timings |

| **Hyderabad** | Rs 850 | Rs 1,150 | 8:00 PM & 10:30 PM |
| **Bangalore** | Rs 1,200 | Rs 1,500 | 6:30 PM & 9:00 PM |
| **Chennai** | Rs 1,100 | Rs 1,400 | 7:15 PM & 10:00 PM |
| **Vijayawada** | Rs 450 | Rs 750 | 7:00 AM, 2:00 PM & 9:30 PM |
| **Tirupati** | Rs 950 | Rs 1,250 | 7:30 PM & 9:45 PM[cite: 5] |



## Key Capabilities Demonstrated

* **Policy RAG & Schedule/Fare Lookups:** Answers luggage limits (15 kg plus one small cabin bag), cancellation rules (up to 6 hours before departure with a 10% fee), and daily bus timings accurately[cite: 5].
* **Per-User Memory via `thread_id`:** Preserves context across turns within a thread (such as recalling Karthik's name and booked seat count) while isolating separate passenger threads[cite: 5].
* **Intent Classification & Conditional Routing:** Classifies passenger messages into `booking`, `faq`, or `other` before executing the matching subgraph/agent and streaming node updates (`classify` -> `faq` / `booking` / `other`)[cite: 5].
* **Live Booking Persistence:** Logs confirmed bookings (including 2 AC Sleeper seats to Hyderabad for Karthik at Rs 2,300, 3 Semi-Sleeper seats to Bangalore for Rama at Rs 3,600, and 3 Semi-Sleeper seats to Chennai for Rohit at Rs 3,300) to Google Sheets[cite: 5].



## How to Run in Google Colab

1. Add your Groq API key to Google Colab **Secrets** under `AIagentsession2`[cite: 5].
2. Run the setup, ChromaDB policy, route/tool definitions, and checkpointed agent cells to initialize `llm`, `ws`, `faq`, and the booking/policy tools[cite: 5].
3. Run the `StateGraph` cells (`BookingState`, `Intent`, `faq_agent`, `booking_agent`, `classify`, `route`, and `graph.compile()`)[cite: 5].
4. Inspect the compiled graph diagram with `graph.get_graph().draw_mermaid_png()` and test routing with `graph.stream(..., stream_mode="updates")`[cite: 5].
