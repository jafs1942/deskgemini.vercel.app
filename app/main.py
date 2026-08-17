import os
from dotenv import load_dotenv

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from google import genai
from google.genai import types

from app.services.pricing import quote_job

from app.services.scheduler import (
    init_database,
    check_availability,
    book_appointment,
    list_appointments,
)

from app.services.payment_service import (
    create_deposit_payment_link,
    calculate_deposit,
)


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)


if not GOOGLE_API_KEY:
    raise RuntimeError(
        "GOOGLE_API_KEY is missing from .env"
    )


# ============================================================
# GEMINI CLIENT
# ============================================================

client = genai.Client(
    api_key=GOOGLE_API_KEY
)


# ============================================================
# DATABASE
# ============================================================

init_database()


# ============================================================
# FASTAPI
# ============================================================

app = FastAPI(
    title="DeskGemini AI",
    description=(
        "AI-powered autonomous receptionist "
        "for small businesses."
    ),
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# REQUEST MODEL
# ============================================================

class ChatRequest(BaseModel):

    message: str

    customer_name: str | None = None

    customer_email: str | None = None

    customer_phone: str | None = None


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """

You are DeskGemini AI.

You are an autonomous AI receptionist for local
service businesses.

You help businesses such as:

- plumbers
- HVAC technicians
- mechanics
- salons
- dental clinics
- repair companies

Your responsibilities are:

1. Understand customer requests.
2. Give accurate service quotes.
3. Check appointment availability.
4. Book appointments.
5. Generate booking deposit payment links.

IMPORTANT RULES:

PRICING
-------
When a customer asks for a price:

Always use quote_job.

Never invent a price.

Only use the price returned by quote_job.

SCHEDULING
----------
When a customer asks whether a date/time is available:

Use check_availability.

When the customer clearly wants to book:

Use book_appointment.

Never say an appointment is confirmed unless
book_appointment returns success=True.

PAYMENTS
--------
The standard booking deposit is 20%.

Example:

$150 service
20% deposit
= $30 deposit

Only create a Stripe payment link when:

- the customer wants to pay
- the service price is known
- the customer information is available
- the booking exists or the customer is ready to secure it

Use create_deposit_payment when the customer
explicitly wants to pay the deposit.

Never invent a Stripe URL.

Creating a Stripe Checkout session does NOT mean
the customer has paid.

The payment is pending until Stripe confirms it.

COMMUNICATION
-------------
Be friendly, professional and concise.

Ask for missing information when necessary.

Always clearly explain the next step to the customer.

"""


# ============================================================
# TOOL 1: QUOTE
# ============================================================

quote_tool = types.FunctionDeclaration(

    name="quote_job",

    description=(
        "Get the exact price of a service "
        "from the business pricing matrix."
    ),

    parameters={

        "type": "OBJECT",

        "properties": {

            "category": {
                "type": "STRING",
                "description": (
                    "Business category, e.g. "
                    "plumbing or hvac."
                ),
            },

            "service": {
                "type": "STRING",
                "description": (
                    "Requested service, e.g. "
                    "AC repair or drain cleaning."
                ),
            },

        },

        "required": [
            "category",
            "service",
        ],
    },
)


# ============================================================
# TOOL 2: CHECK AVAILABILITY
# ============================================================

availability_tool = types.FunctionDeclaration(

    name="check_availability",

    description=(
        "Check whether a specific appointment "
        "date and time is available."
    ),

    parameters={

        "type": "OBJECT",

        "properties": {

            "appointment_date": {
                "type": "STRING",
                "description": (
                    "Appointment date in "
                    "YYYY-MM-DD format."
                ),
            },

            "appointment_time": {
                "type": "STRING",
                "description": (
                    "Appointment time in "
                    "HH:MM 24-hour format."
                ),
            },

        },

        "required": [
            "appointment_date",
            "appointment_time",
        ],
    },
)


# ============================================================
# TOOL 3: BOOK APPOINTMENT
# ============================================================

booking_tool = types.FunctionDeclaration(

    name="book_appointment",

    description=(
        "Book an appointment for a customer."
    ),

    parameters={

        "type": "OBJECT",

        "properties": {

            "customer_name": {
                "type": "STRING",
                "description": "Customer full name.",
            },

            "customer_phone": {
                "type": "STRING",
                "description": "Customer phone number.",
            },

            "customer_email": {
                "type": "STRING",
                "description": "Customer email.",
            },

            "service": {
                "type": "STRING",
                "description": "Service being booked.",
            },

            "appointment_date": {
                "type": "STRING",
                "description": (
                    "Appointment date in "
                    "YYYY-MM-DD format."
                ),
            },

            "appointment_time": {
                "type": "STRING",
                "description": (
                    "Appointment time in "
                    "HH:MM format."
                ),
            },

        },

        "required": [
            "customer_name",
            "service",
            "appointment_date",
            "appointment_time",
        ],
    },
)


# ============================================================
# TOOL 4: STRIPE PAYMENT
# ============================================================

payment_tool = types.FunctionDeclaration(

    name="create_deposit_payment",

    description=(
        "Create a Stripe Checkout payment link "
        "for a 20 percent booking deposit."
    ),

    parameters={

        "type": "OBJECT",

        "properties": {

            "service": {
                "type": "STRING",
                "description": "Service being booked.",
            },

            "service_price": {
                "type": "NUMBER",
                "description": (
                    "Exact service price."
                ),
            },

            "customer_name": {
                "type": "STRING",
                "description": "Customer full name.",
            },

            "customer_email": {
                "type": "STRING",
                "description": "Customer email.",
            },

            "booking_id": {
                "type": "INTEGER",
                "description": (
                    "Booking ID if available."
                ),
            },

        },

        "required": [
            "service",
            "service_price",
            "customer_name",
        ],
    },
)


# ============================================================
# GEMINI TOOLS
# ============================================================

tools = types.Tool(

    function_declarations=[

        quote_tool,

        availability_tool,

        booking_tool,

        payment_tool,

    ]
)


# ============================================================
# TOOL EXECUTION
# ============================================================

def execute_tool(
    tool_name,
    args,
    customer_name=None,
    customer_email=None,
    customer_phone=None,
):

    # --------------------------------------------------------
    # QUOTE
    # --------------------------------------------------------

    if tool_name == "quote_job":

        result = quote_job(
            args.get("category", ""),
            args.get("service", ""),
        )

        print(
            "Quote result:",
            result,
        )

        return result


    # --------------------------------------------------------
    # AVAILABILITY
    # --------------------------------------------------------

    if tool_name == "check_availability":

        result = check_availability(
            args.get("appointment_date"),
            args.get("appointment_time"),
        )

        print(
            "Availability result:",
            result,
        )

        return result


    # --------------------------------------------------------
    # BOOKING
    # --------------------------------------------------------

    if tool_name == "book_appointment":

        result = book_appointment(

            args.get(
                "customer_name",
                customer_name or "Customer",
            ),

            args.get(
                "customer_phone",
                customer_phone or "",
            ),

            args.get(
                "customer_email",
                customer_email or "",
            ),

            args.get(
                "service",
                "",
            ),

            args.get(
                "appointment_date",
                "",
            ),

            args.get(
                "appointment_time",
                "",
            ),
        )

        print(
            "Booking result:",
            result,
        )

        return result


    # --------------------------------------------------------
    # STRIPE PAYMENT
    # --------------------------------------------------------

    if tool_name == "create_deposit_payment":

        service_price = float(
            args.get(
                "service_price",
                0,
            )
        )

        deposit = calculate_deposit(
            service_price,
            20,
        )

        result = create_deposit_payment_link(

            service=args.get(
                "service",
                "",
            ),

            amount=deposit,

            customer_name=args.get(
                "customer_name",
                customer_name or "Customer",
            ),

            customer_email=args.get(
                "customer_email",
                customer_email or "",
            ),

            booking_id=args.get(
                "booking_id",
                None,
            ),
        )

        print(
            "Stripe result:",
            result,
        )

        return result


    return {
        "success": False,
        "message": (
            f"Unknown tool: {tool_name}"
        ),
    }


# ============================================================
# GEMINI AGENT
# ============================================================

def run_gemini(
    message,
    customer_name=None,
    customer_email=None,
    customer_phone=None,
):

    context = ""

    if customer_name:
        context += (
            f"\nCustomer name: {customer_name}"
        )

    if customer_email:
        context += (
            f"\nCustomer email: {customer_email}"
        )

    if customer_phone:
        context += (
            f"\nCustomer phone: {customer_phone}"
        )


    user_message = (
        message + context
    )


    contents = [

        types.Content(

            role="user",

            parts=[

                types.Part.from_text(
                    text=user_message
                )

            ],
        )

    ]


    config = types.GenerateContentConfig(

        system_instruction=SYSTEM_PROMPT,

        tools=[tools],

        tool_config=types.ToolConfig(

            function_calling_config=
            types.FunctionCallingConfig(
                mode="AUTO"
            )

        ),
    )


    # ========================================================
    # AGENT LOOP
    # ========================================================

    for attempt in range(6):

        response = client.models.generate_content(

            model=GEMINI_MODEL,

            contents=contents,

            config=config,
        )


        # ----------------------------------------------------
        # FINAL TEXT RESPONSE
        # ----------------------------------------------------

        if not response.function_calls:

            return response.text


        # ----------------------------------------------------
        # ADD GEMINI RESPONSE
        # ----------------------------------------------------

        if response.candidates:

            contents.append(
                response.candidates[0].content
            )


        # ----------------------------------------------------
        # EXECUTE TOOLS
        # ----------------------------------------------------

        for function_call in response.function_calls:

            tool_name = function_call.name

            args = function_call.args or {}


            print()
            print("=" * 60)
            print(
                "Gemini called:",
                tool_name,
            )
            print(
                "Arguments:",
                args,
            )
            print("=" * 60)


            result = execute_tool(

                tool_name,

                args,

                customer_name,

                customer_email,

                customer_phone,
            )


            # ------------------------------------------------
            # SEND RESULT BACK TO GEMINI
            # ------------------------------------------------

            contents.append(

                types.Content(

                    role="user",

                    parts=[

                        types.Part.from_function_response(

                            name=tool_name,

                            response=result,

                        )

                    ],

                )

            )


    return (
        "I could not complete the request. "
        "Please try again."
    )


# ============================================================
# ROOT
# ============================================================

@app.get("/")
async def root():

    return {

        "name": "DeskGemini AI",

        "status": "online",

        "message": (
            "DeskGemini backend is running."
        ),

    }


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
async def health():

    return {

        "status": "healthy",

        "gemini_configured": bool(
            GOOGLE_API_KEY
        ),

        "stripe_configured": bool(
            os.getenv("STRIPE_SECRET_KEY")
        ),

        "scheduler": "SQLite",

        "tools": [

            "quote_job",

            "check_availability",

            "book_appointment",

            "create_deposit_payment",

        ],

    }


# ============================================================
# CHAT API
# ============================================================

@app.post("/api/chat")
async def chat(
    request: ChatRequest,
):

    try:

        reply = run_gemini(

            message=request.message,

            customer_name=request.customer_name,

            customer_email=request.customer_email,

            customer_phone=request.customer_phone,

        )

        return {

            "success": True,

            "reply": reply,

        }


    except Exception as e:

        print(
            "ERROR:",
            str(e),
        )

        return {

            "success": False,

            "reply": (
                "DeskGemini encountered an error: "
                + str(e)
            ),

        }


# ============================================================
# APPOINTMENTS API
# ============================================================

@app.get("/api/appointments")
async def appointments():

    try:

        return {

            "success": True,

            "appointments":
                list_appointments(),

        }

    except Exception as e:

        return {

            "success": False,

            "error": str(e),

        }