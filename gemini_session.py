import asyncio
import logging
from google import genai
from google.genai import types
from prompt_loader import load_system_prompt
from tools import TOOL_DECLARATIONS, execute_tool
import config

logger = logging.getLogger(__name__)


class GeminiSession:
    """Manages a single Gemini Live API session for one phone call."""

    def __init__(self, caller_number: str = ""):
        self.caller_number = caller_number
        self.client = genai.Client(api_key=config.GEMINI_API_KEY)
        self.session = None
        self._closed = False

    async def connect(self):
        """Open a Gemini Live session."""
        system_prompt = load_system_prompt()

        live_config = types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            system_instruction=types.Content(
                parts=[types.Part(text=system_prompt)]
            ),
            tools=TOOL_DECLARATIONS,
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=config.GEMINI_VOICE
                    )
                )
            ),
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
        )

        self.session = await self.client.aio.live.connect(
            model=config.GEMINI_MODEL,
            config=live_config
        )
        logger.info("Gemini session connected (voice=%s, caller=%s)", config.GEMINI_VOICE, self.caller_number)

    async def send_audio(self, pcm_16k: bytes):
        """Send PCM 16kHz audio to Gemini."""
        if self._closed or not self.session:
            return
        try:
            await self.session.send_realtime_input(
                audio=types.Blob(data=pcm_16k, mime_type="audio/pcm;rate=16000")
            )
        except Exception as e:
            logger.error("Error sending audio to Gemini: %s", e)

    async def receive_responses(self, on_audio, on_interrupted):
        """
        Receive responses from Gemini and dispatch them.

        on_audio: async callback(pcm_24k_bytes) — called with audio chunks
        on_interrupted: async callback() — called when user interrupts
        """
        if not self.session:
            return

        try:
            async for response in self.session.receive():
                if self._closed:
                    break

                # Audio data
                if response.data is not None:
                    await on_audio(response.data)

                # Server content (transcriptions, interruptions)
                if response.server_content:
                    sc = response.server_content

                    if sc.interrupted:
                        logger.info("User interrupted agent")
                        await on_interrupted()

                    if sc.input_transcription and sc.input_transcription.text:
                        logger.info("User: %s", sc.input_transcription.text.strip())

                    if sc.output_transcription and sc.output_transcription.text:
                        logger.info("Agent: %s", sc.output_transcription.text.strip())

                # Tool calls
                if response.tool_call:
                    await self._handle_tool_calls(response.tool_call)

        except Exception as e:
            if not self._closed:
                logger.error("Error receiving from Gemini: %s", e)

    async def _handle_tool_calls(self, tool_call):
        """Execute tool calls and send results back to Gemini."""
        function_responses = []

        for fc in tool_call.function_calls:
            logger.info("Tool call: %s(%s)", fc.name, fc.args)

            result = await execute_tool(fc.name, fc.args, self.caller_number)
            logger.info("Tool result: %s", result[:200])

            function_responses.append(
                types.FunctionResponse(
                    id=fc.id,
                    name=fc.name,
                    response={"result": result}
                )
            )

        await self.session.send_tool_response(function_responses=function_responses)

    async def trigger_greeting(self):
        """Send an initial message to make Gemini speak first."""
        if self.session:
            await self.session.send_realtime_input(
                text="Puhelu alkaa nyt. Vastaa puheluun."
            )

    async def close(self):
        """Close the Gemini session."""
        self._closed = True
        if self.session:
            try:
                await self.session.close()
            except Exception:
                pass
            self.session = None
        logger.info("Gemini session closed")
