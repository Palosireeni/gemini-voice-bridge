import httpx
from twilio.rest import Client as TwilioClient
import config

TOOL_DECLARATIONS = [
    {
        "function_declarations": [
            {
                "name": "check_availability",
                "description": "Tarkista vapaat ajat putkimiehen käynnille. Kutsu tätä kun soittaja haluaa varata ajan.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "Päivämäärä luonnollisella kielellä, esim. 'huomenna', 'ensi maanantai', 'torstai', 'mahdollisimman nopeasti'"
                        }
                    },
                    "required": ["date"]
                }
            },
            {
                "name": "confirm_booking",
                "description": "Varaa aika kun soittaja on vahvistanut ajan JA osoitteen. Kutsu VASTA kun kaikki tiedot on vahvistettu.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "Päivämäärä YYYY-MM-DD muodossa (käytä check_availability-vastauksen päivämäärää)"
                        },
                        "time": {
                            "type": "string",
                            "description": "Kellonaika, esim. '10:00'"
                        },
                        "problem": {
                            "type": "string",
                            "description": "Lyhyt kuvaus ongelmasta"
                        },
                        "address": {
                            "type": "string",
                            "description": "Katuosoite ja kaupunki, esim. 'Nuolitie 7, Espoo'"
                        }
                    },
                    "required": ["date", "time", "address"]
                }
            }
        ]
    }
]


async def execute_tool(name: str, args: dict, caller_number: str = "") -> str:
    """Execute a tool call and return the result as text."""
    if name == "check_availability":
        return await _check_availability(args)
    elif name == "confirm_booking":
        return await _confirm_booking(args, caller_number)
    else:
        return f"Tuntematon työkalu: {name}"


async def _check_availability(args: dict) -> str:
    """Call the Vercel check-availability endpoint."""
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(
                f"{config.VERCEL_BASE_URL}/api/check-availability",
                json={"date": args.get("date", "huomenna")}
            )
            return resp.text
        except Exception as e:
            return f"Virhe saatavuuden tarkistuksessa: {e}"


async def _confirm_booking(args: dict, caller_number: str) -> str:
    """Book slot, notify plumber, send SMS confirmation."""
    date = args.get("date", "")
    time = args.get("time", "")
    problem = args.get("problem", "")
    address = args.get("address", "")

    results = []

    # 1. Book calendar slot
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(
                f"{config.VERCEL_BASE_URL}/api/book-slot",
                json={"date": date, "time": time, "problem": problem, "address": address}
            )
            if resp.status_code == 200:
                results.append("Kalenteri varattu")
            else:
                results.append(f"Kalenterivaraus epäonnistui: {resp.text}")
        except Exception as e:
            results.append(f"Kalenterivaraus virhe: {e}")

    # 2. Notify plumber via WhatsApp
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(
                f"{config.VERCEL_BASE_URL}/api/notify-plumber",
                json={
                    "problem": problem,
                    "address": address,
                    "preferred_time": f"{date} klo {time}"
                }
            )
            if resp.status_code == 200:
                results.append("Putkimiehelle ilmoitettu")
        except Exception as e:
            results.append(f"WhatsApp virhe: {e}")

    # 3. Send SMS confirmation to caller
    if caller_number:
        try:
            twilio_client = TwilioClient(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)

            day_names = ["maanantai", "tiistai", "keskiviikko", "torstai", "perjantai", "lauantai", "sunnuntai"]
            from datetime import datetime
            d = datetime.strptime(date, "%Y-%m-%d")
            day_name = day_names[d.weekday()]

            sms = (
                f"Pakilan Putki — varausvahvistus\n\n"
                f"Putkimies tulee {day_name}na {date} klo {time}\n"
                f"Osoite: {address}\n\n"
                f"Jos osoite on väärin, vastaa tähän viestiin oikealla osoitteella."
            )

            twilio_client.messages.create(
                body=sms,
                from_=config.TWILIO_SMS_FROM,
                to=caller_number
            )
            results.append("Tekstiviestivahvistus lähetetty")
        except Exception as e:
            results.append(f"SMS virhe: {e}")

    return "Varaus vahvistettu. " + ", ".join(results)
