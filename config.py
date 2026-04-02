import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL = "gemini-3.1-flash-live-preview"

VERCEL_BASE_URL = os.environ.get("VERCEL_BASE_URL", "https://voice-test-zgcj.vercel.app")

TWILIO_ACCOUNT_SID = os.environ["TWILIO_ACCOUNT_SID"]
TWILIO_AUTH_TOKEN = os.environ["TWILIO_AUTH_TOKEN"]
TWILIO_SMS_FROM = os.environ["TWILIO_SMS_FROM"]
TWILIO_WHATSAPP_FROM = os.environ.get("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
PLUMBER_WHATSAPP = os.environ.get("PLUMBER_WHATSAPP", "whatsapp:+358402448552")

PORT = int(os.environ.get("PORT", "8080"))

# Gemini voice — test different ones for best Finnish
GEMINI_VOICE = os.environ.get("GEMINI_VOICE", "Aoede")
