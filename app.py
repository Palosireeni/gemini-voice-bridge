import asyncio
import json
import logging
from quart import Quart, websocket, request, Response
from gemini_session import GeminiSession
from audio_converter import twilio_to_gemini, gemini_to_twilio
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = Quart(__name__)


@app.route("/incoming-call", methods=["POST"])
async def incoming_call():
    """TwiML endpoint — tells Twilio to open a media stream WebSocket."""
    host = request.headers.get("X-Forwarded-Host", request.host)
    scheme = "wss" if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https" else "ws"

    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Connect>
        <Stream url="{scheme}://{host}/media-stream" />
    </Connect>
</Response>"""

    return Response(twiml, content_type="application/xml")


@app.websocket("/media-stream")
async def media_stream():
    """WebSocket endpoint — bridges Twilio audio ↔ Gemini Live."""
    stream_sid = None
    caller_number = ""
    gemini = None

    async def send_audio_to_twilio(pcm_24k: bytes):
        """Convert Gemini audio and send to Twilio."""
        nonlocal stream_sid
        if not stream_sid:
            return
        try:
            payload = gemini_to_twilio(pcm_24k)
            msg = json.dumps({
                "event": "media",
                "streamSid": stream_sid,
                "media": {"payload": payload}
            })
            await websocket.send(msg)
        except Exception as e:
            logger.error("Error sending audio to Twilio: %s", e)

    async def on_interrupted():
        """Clear Twilio's audio buffer when user interrupts."""
        nonlocal stream_sid
        if stream_sid:
            try:
                await websocket.send(json.dumps({
                    "event": "clear",
                    "streamSid": stream_sid
                }))
            except Exception:
                pass

    try:
        # Read messages from Twilio
        gemini_receive_task = None

        while True:
            raw = await websocket.receive()
            msg = json.loads(raw)
            event = msg.get("event")

            if event == "connected":
                logger.info("Twilio WebSocket connected")

            elif event == "start":
                start_data = msg.get("start", {})
                stream_sid = start_data.get("streamSid")
                caller_number = start_data.get("customParameters", {}).get("from", "")

                # Try to get caller number from different places
                if not caller_number:
                    caller_number = start_data.get("from", "")

                logger.info("Stream started: sid=%s caller=%s", stream_sid, caller_number)

                # Create and connect Gemini session
                gemini = GeminiSession(caller_number=caller_number)
                await gemini.connect()

                # Start receiving from Gemini in background
                gemini_receive_task = asyncio.create_task(
                    gemini.receive_responses(send_audio_to_twilio, on_interrupted)
                )

                # Trigger greeting
                await gemini.trigger_greeting()

            elif event == "media":
                if gemini:
                    payload = msg.get("media", {}).get("payload", "")
                    if payload:
                        pcm_16k = twilio_to_gemini(payload)
                        await gemini.send_audio(pcm_16k)

            elif event == "stop":
                logger.info("Twilio stream stopped")
                break

    except asyncio.CancelledError:
        logger.info("WebSocket cancelled")
    except Exception as e:
        logger.error("WebSocket error: %s", e)
    finally:
        if gemini:
            await gemini.close()
        if gemini_receive_task:
            gemini_receive_task.cancel()
            try:
                await gemini_receive_task
            except (asyncio.CancelledError, Exception):
                pass
        logger.info("Call ended, cleanup complete")


@app.route("/health", methods=["GET"])
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT)
