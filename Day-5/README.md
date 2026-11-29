# SwiftRoute Travels — AI Ticket Booking Agent

An AI-powered conversational bus ticket booking agent built in Google Colab using **LangChain**, **Groq (`openai/gpt-oss-20b`)**, **ChromaDB**, **Pydantic**, and **Google Sheets (`gspread`)**. The agent answers route schedules, ticket fares, and travel policy queries using RAG, maintains per-user conversation memory via thread checkpointers, and logs confirmed reservations directly to Google Sheets.



## Agent Architecture & Notebook Structure

The notebook is organized into four sequential cells:

1. **Setup, LLM & Google Sheets Initialization (Cell 1):**
   * Installs dependencies (`langchain`, `langchain-core`, `langchain-groq`, `gspread`, `chromadb`).
   * Loads the Groq API key from Colab secrets (`AIagentsession2`) and initializes `ChatGroq(model="openai/gpt-oss-20b", temperature=0.2)`.
   * Authenticates Google Colab credentials and creates the `SwiftRoute Travel Bookings` Google Sheet with columns: `name`, `destination`, `seats`, `travel_date`, `ac_sleeper`, and `total`.

2. **Travel Policies Vector Store (Cell 2):**
   * Stores 10 travel policies (luggage limits, cancellation rules, ID proof, AC sleeper pricing, boarding time, ladies' seats, payment options, refunds, child tickets, and live tracking) inside an in-memory **ChromaDB** collection (`swiftroute_policies`) for semantic search.

3. **Data, Pydantic Validation & Custom Tools (Cell 3):**
   * Defines base Semi-Sleeper fares and daily departure timings for five routes: **Hyderabad**, **Bangalore**, **Chennai**, **Vijayawada**, and **Tirupati**.
   * Uses a Pydantic `BaseModel` (`TicketBooking`) to validate passenger details (`name`, `destination`, `seats >= 1`, `travel_date`, and `ac_sleeper` defaulting to `False`).
   * Exposes four `@tool` functions to the agent:
     * `get_ticket_fare(destination, seats)`: Calculates base Semi-Sleeper fares in rupees.
     * `get_bus_timings(destination)`: Fetches daily bus departure times.
     * `book_ticket(name, destination, seats, travel_date, ac_sleeper)`: Validates inputs via `TicketBooking`, adds the Rs 300/seat AC Sleeper surcharge when applicable, and appends the booking row to Google Sheets.
     * `search_policy(question)`: Queries ChromaDB (`n_results=3`) to ground policy answers strictly in stored documents.

4. **Stateful Multi-Thread Agent (Cell 4):**
   * Builds the agent using `create_agent` with `InMemorySaver()` as a checkpointer so each passenger (`thread_id` such as `"karthik"`, `"ananya"`, `"rama"`, `"kohli"`, `"rohit"`) maintains an isolated conversation history.
   * Enforces concise responses (under 60 words) in English or Telugu matching the passenger's language.



## Supported Routes & Pricing

| Destination | Base Semi-Sleeper Fare | AC Sleeper Fare (+Rs 300) | Daily Departure Timings |
| :--- | :---: | :---: | :--- |
| **Hyderabad** | Rs 850 | Rs 1,150 | 8:00 PM & 10:30 PM |
| **Bangalore** | Rs 1,200 | Rs 1,500 | 6:30 PM & 9:00 PM |
| **Chennai** | Rs 1,100 | Rs 1,400 | 7:15 PM & 10:00 PM |
| **Vijayawada** | Rs 450 | Rs 750 | 7:00 AM, 2:00 PM & 9:30 PM |
| **Tirupati** | Rs 950 | Rs 1,250 | 7:30 PM & 9:45 PM |



## Key Capabilities Demonstrated

* **Policy Grounding (RAG):** Answers luggage, cancellation (up to 6 hours before departure with a 10% fee), and refund (3–5 working days) questions strictly from ChromaDB rather than guessing.
* **Multi-Turn Thread Memory:** Remembers passenger context across turns within the same `thread_id` (e.g., recalling Karthik's name and booked seat count in a follow-up turn).
* **Domain Guardrails & Clarifications:** Politely clarifies when a user asks about unsupported transport (such as trains to Bangalore) and asks follow-up questions when required booking details (like seat count) are missing.
* **Automated Sheet Logging:** Writes confirmed bookings (such as Karthik's 2 AC Sleeper seats to Hyderabad for Rs 2,300, Rama's 3 Semi-Sleeper seats to Bangalore for Rs 3,600, and Rohit's 3 Semi-Sleeper seats to Chennai for Rs 3,300) directly to Google Sheets.



## How to Run in Google Colab

1. Add your Groq API key to Google Colab **Secrets** under the name `AIagentsession2`.
2. Run **Cell 1** to install packages, connect to Groq, authenticate Google, and generate the booking spreadsheet.
3. Run **Cell 2** to populate the `swiftroute_policies` ChromaDB vector collection.
4. Run **Cell 3** to load route data, the `TicketBooking` schema, and the four agent tools.
5. Run **Cell 4** to initialize the checkpointed agent and test multi-user booking conversations.
