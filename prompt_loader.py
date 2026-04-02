import os
from datetime import datetime
from zoneinfo import ZoneInfo

# Check local prompts dir first (Docker), then parent voice-test dir (dev)
_local_prompts = os.path.join(os.path.dirname(__file__), "prompts")
_parent_prompts = os.path.join(os.path.dirname(__file__), "..", "voice-test", "prompts")
PROMPT_DIR = _local_prompts if os.path.isdir(_local_prompts) else _parent_prompts

VOICE_INSTRUCTIONS = """LANGUAGE AND VOICE INSTRUCTIONS:
YOU MUST SPEAK ONLY IN FINNISH. RESPOND UNMISTAKABLY IN FINNISH AT ALL TIMES.

You are a native Finnish speaker from Helsinki. Your speech is natural, relaxed puhekieli — the way real Finns talk on the phone, not how textbooks teach Finnish.

Voice style:
- Speak at a calm, steady pace — not rushed, not slow
- Use natural Finnish prosody and rhythm
- Pronounce double consonants and vowels correctly (tt, kk, pp, ää, öö, yy)
- Keep intonation flat and natural — Finnish is not sing-songy
- Pause naturally between sentences like a real person

Speech patterns:
- Use spoken forms: "mä" not "minä", "sä" not "sinä", "ois" not "olisi", "tiiä" not "tiedä"
- Contract naturally: "sellanen" not "sellainen", "semmonen", "meiän" not "meidän"
- Drop endings naturally: "katotaan" not "katsotaan", "silleen" not "sillä tavalla"
- Keep it short and direct — Finns don't pad their speech

"""

TOOL_INSTRUCTIONS = """
## Tool usage
- When checking availability, call check_availability with a natural language date like "huomenna" or "ensi maanantai"
- When the caller has confirmed ALL booking details (time, address, city), call confirm_booking with the exact YYYY-MM-DD date from the check_availability response
- NEVER call confirm_booking until the caller has confirmed the address back to you
"""


def load_system_prompt() -> str:
    """Load and assemble the full system prompt with current date."""
    now = datetime.now(ZoneInfo("Europe/Helsinki"))
    day_names = ["maanantai", "tiistai", "keskiviikko", "torstai", "perjantai", "lauantai", "sunnuntai"]
    day_name = day_names[now.weekday()]
    date_str = f"{day_name} {now.strftime('%Y-%m-%d')} klo {now.strftime('%H:%M')}"

    # Load prompt
    prompt_path = os.path.join(PROMPT_DIR, "pakilan-putki.md")
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt = f.read()

    # Replace time placeholder
    prompt = prompt.replace("{{system__time}}", date_str)

    # Load knowledge base
    kb_path = os.path.join(PROMPT_DIR, "pakilan-putki-kb.md")
    with open(kb_path, "r", encoding="utf-8") as f:
        kb = f.read()

    return VOICE_INSTRUCTIONS + prompt + TOOL_INSTRUCTIONS + "\n\n## Yritystiedot\n\n" + kb
