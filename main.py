import os
import base64
import requests
import json
import hashlib
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from typing import Optional

# Load environment variables from a .env file
load_dotenv()

# --- Configuration ---
# Load credentials and configuration from environment variables
MIDTRANS_SERVER_KEY = os.getenv("MIDTRANS_SERVER_KEY")
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY")
MAIN_APP_UPDATE_URL = os.getenv("MAIN_APP_UPDATE_URL")
MAIN_APP_API_KEY = os.getenv("MAIN_APP_API_KEY")

# Midtrans API endpoint for the charge operation
MIDTRANS_CHARGE_URL = "https://api.sandbox.midtrans.com/v2/charge"

# --- Basic Authentication for Midtrans ---
# Encode the Midtrans Server Key for the Basic Authentication header
if MIDTRANS_SERVER_KEY:
    # The key must be concatenated with a colon before encoding
    server_key_b64 = base64.b64encode(f"{MIDTRANS_SERVER_KEY}:".encode("utf-8")).decode("utf-8")
else:
    server_key_b64 = ""
    print("Warning: MIDTRANS_SERVER_KEY is not set in the .env file.")

# --- FastAPI Application Initialization ---
app = FastAPI(
    title="Midtrans QRIS Payment Wrapper",
    description="A secure wrapper for generating and handling Midtrans QRIS payments.",
    version="1.0.0",
)

# --- Pydantic Models ---
# Pydantic models provide data validation and schema generation for requests and responses.

class QRGenerationRequest(BaseModel):
    """Request model for the QR code generation endpoint."""
    order_id: str = Field(..., example="order-12345-67890")
    amount: int = Field(..., gt=0, example=10000)

class QRGenerationResponse(BaseModel):
    """Response model after successfully generating a QR code."""
    order_id: str
    amount: int
    qr_code_url: str

class MidtransWebhookPayload(BaseModel):
    """
    Model for the incoming webhook payload from Midtrans.
    Only the fields required for verification and processing are defined.
    """
    transaction_status: str
    order_id: str
    status_code: str
    gross_amount: str
    signature_key: str

# --- API Key Security ---
# Defines the custom header for internal API key authentication.
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def get_api_key(x_api_key: str = Depends(api_key_header)):
    """
    Dependency function to validate the X-API-Key header.
    It checks for the presence and correctness of the internal API key.
    """
    if not INTERNAL_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Internal API key is not configured on the server."
        )
    if not x_api_key or x_api_key != INTERNAL_API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API Key."
        )
    return x_api_key

# --- API Endpoints ---

@app.post(
    "/api/v1/qris/generate",
    response_model=QRGenerationResponse,
    summary="Generate a Midtrans QRIS Code",
    tags=["QRIS Payments"],
)
async def generate_qris_code(
    request_data: QRGenerationRequest,
    api_key: str = Depends(get_api_key),
):
    """
    Creates a dynamic QRIS code via the Midtrans Core API.

    This endpoint is secured by an internal API key (`X-API-Key`). It requires a
    valid `order_id` and `amount` to generate a QR code for payment.
    """
    # Payload for the Midtrans charge API
    payload = {
        "payment_type": "qris",
        "transaction_details": {
            "order_id": request_data.order_id,
            "gross_amount": request_data.amount,
        },
    }

    # Headers for the Midtrans API request, including Basic Authentication
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Basic {server_key_b64}",
    }

    try:
        # Make the POST request to the Midtrans API
        response = requests.post(MIDTRANS_CHARGE_URL, json=payload, headers=headers)
        # Raise an exception for HTTP errors (e.g., 4xx or 5xx status codes)
        print(f"Midtrans API response status: {response.status_code}")
        response.raise_for_status()

        midtrans_data = response.json()
        print(f"Midtrans API response data: {json.dumps(midtrans_data, indent=2)}")
        # Find the action for generating the QR code URL from the response
        qr_action = next((action for action in midtrans_data.get("actions", []) if action.get("name") == "generate-qr-code"), None)

        if not qr_action or "url" not in qr_action:
            raise HTTPException(status_code=502, detail="QR code URL not found in Midtrans response.")

        # Return the structured response
        return QRGenerationResponse(
            order_id=request_data.order_id,
            amount=request_data.amount,
            qr_code_url=qr_action["url"],
        )

    except requests.exceptions.HTTPError as err:
        # Handle errors from the Midtrans API by returning a 502 Bad Gateway
        print(f"Error response from Midtrans: {err.response.text}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to generate QR code from Midtrans: {err.response.text}",
        )
    except Exception as e:
        # Handle other unexpected errors
        print(f"An unexpected error occurred: {e}")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )

@app.post(
    "/api/v1/webhook/midtrans",
    summary="Handle Midtrans Webhook Notifications",
    tags=["Webhooks"],
)
async def midtrans_webhook(request: Request):
    """
    Receives and processes HTTP notifications (webhooks) from Midtrans.

    This endpoint is secured by validating the `signature_key` from the payload.
    It processes payment settlement events to confirm successful transactions.
    """
    try:
        payload_data = await request.json()
        webhook_payload = MidtransWebhookPayload(**payload_data)

        print("\n--- MIDTRANS WEBHOOK RECEIVED ---")
        print(json.dumps(payload_data, indent=2))
        print("-------------------------------\n")

        # --- Signature Verification ---
        # The signature is a SHA-512 hash of: order_id + status_code + gross_amount + server_key
        signature_string = f"{webhook_payload.order_id}{webhook_payload.status_code}{webhook_payload.gross_amount}{MIDTRANS_SERVER_KEY}"
        
        # Calculate the hash
        calculated_signature = hashlib.sha512(signature_string.encode("utf-8")).hexdigest()

        # Compare the calculated signature with the one from the payload
        if calculated_signature != webhook_payload.signature_key:
            print(f"Signature mismatch for order {webhook_payload.order_id}. Calculated: {calculated_signature}, Received: {webhook_payload.signature_key}")
            raise HTTPException(status_code=401, detail="Invalid signature.")

        # --- Process Notification ---
        # If the signature is valid, process the payment status.
        # A "settlement" status indicates a successful payment.
        if webhook_payload.transaction_status == "settlement":
            print(f"SUCCESS: Payment for order '{webhook_payload.order_id}' has been settled.")
            # Notify the main application about the successful payment
            if MAIN_APP_UPDATE_URL and MAIN_APP_API_KEY:
                try:
                    headers = {"X-Internal-Api-Key": MAIN_APP_API_KEY}
                    # Send the full Midtrans payload to the main app
                    update_response = requests.post(MAIN_APP_UPDATE_URL, json=payload_data, headers=headers)
                    update_response.raise_for_status()
                    print(f"Successfully notified main app for order '{webhook_payload.order_id}'. Status: {update_response.status_code}")
                except requests.exceptions.RequestException as e:
                    print(f"ERROR: Failed to notify main app for order '{webhook_payload.order_id}'. Error: {e}")
            else:
                print("Skipping notification to main app: MAIN_APP_UPDATE_URL or MAIN_APP_API_KEY not set.")
        
        # Respond to Midtrans to acknowledge receipt of the notification
        return {"status": "ok"}

    except Exception as e:
        print(f"Error processing webhook: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload format or processing error.")

# --- Root Endpoint ---
@app.get("/", summary="Root Endpoint", include_in_schema=False)
async def read_root():
    """A simple root endpoint to confirm that the API is running."""
    return {"message": "Midtrans QRIS Payment Wrapper is running."}