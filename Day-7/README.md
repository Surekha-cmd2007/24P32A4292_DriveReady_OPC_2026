Ticket Booking Assistant

A human-in-the-loop ticket booking assistant built with LangGraph, Pydantic, and Groq (ChatGroq). The assistant extracts structured booking details from natural-language customer messages, pauses execution for agent approval before confirming the reservation, and saves approved bookings to a CSV file.

Features

Natural-Language Intake: Uses structured LLM outputs (TicketRequest) to parse the customer's name, ticket tier (standard, vip, or student), ticket quantity, event date, and optional seat preference.

Automatic Fare Calculation: Computes the total cost using predefined ticket rates in TICKET_PRICES.

Human-in-the-Loop Approval: Pauses the workflow via LangGraph's interrupt() primitive and InMemorySaver checkpointer so a booking agent can review and approve or decline each request.

Persistent Storage: Appends approved bookings to data/bookings.csv with automatic directory and header creation.

Project Structure

├── graph.py          # LangGraph state definition, nodes, conditional routing, and compiled graph
├── tools.py          # LLM configuration, ticket pricing table, and CSV persistence helper
├── main.py           # Interactive CLI runner handling customer input and agent approval prompts
├── .env              # Environment variables (GROQ_API_KEY)
└── data/
    └── bookings.csv  # Generated automatically upon the first approved booking


Prerequisites

Python 3.10+

A Groq API Key

Installation

Clone or download the project files into a working directory.

Create and activate a virtual environment (recommended):

python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate


Install required dependencies:

pip install langgraph langchain-groq pydantic python-dotenv typing-extensions


Configure your environment variables:
Create a .env file in the root directory and add your Groq API key:

GROQ_API_KEY=your_groq_api_key_here


Usage

Run the interactive CLI application:

python main.py


Example Session

Customer (or 'quit'): Hi, I'm Aarav. I need 2 VIP tickets for Dec 15, preferably front row.
AGENT, approve? Aarav · 2 x vip · Dec 15 · seat=front row · Rs 2400
yes / no: yes
Bot: Booked, Aarav! 2 x vip ticket(s) for Dec 15 (seat: front row), Rs 2400.

Customer (or 'quit'): quit


When approved, the booking is saved to data/bookings.csv:

name,ticket_type,qty,event_date,seat_preference,total
Aarav,vip,2,Dec 15,front row,2400


Workflow Overview

intake: Extracts structured TicketRequest fields from the customer message and calculates total.

agent_approval: Triggers interrupt() with the extracted booking summary and waits for Command(resume=...).

Conditional Routing (after_approval):

issue_tickets (if yes / y): Calls save_booking() to write to data/bookings.csv and returns a confirmation message.

decline_booking (otherwise): Returns a polite apology letting the customer know an agent will follow up.

Customization

Ticket Tiers & Pricing: Update the Literal options in TicketRequest (graph.py) and the corresponding prices in TICKET_PRICES (tools.py).

Model Selection: Change the model parameter in ChatGroq(...) inside tools.py if you want to use a different Groq-hosted model.

Production Persistence: Replace InMemorySaver() in graph.py with a persistent checkpointer (such as SqliteSaver or PostgresSaver) if you need thread states to survive process restarts.