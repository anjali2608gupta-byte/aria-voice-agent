"""Call khatam hone par record banata hai aur Supabase mein save karta hai."""
import asyncio
import json
import os
from datetime import datetime, timezone

import aiohttp
from livekit.agents import llm

INTENTS = ["order_status", "cancellation", "return_or_refund",
           "damaged_item", "policy_question", "other"]
STATUSES = ["resolved", "unresolved", "needs_follow_up"]
SENTIMENTS = ["positive", "neutral", "negative"]

PROMPT = f"""You label a finished support call. Return ONLY one JSON object with these keys:
"customer_intent": one of {INTENTS}
"resolution_status": one of {STATUSES}
"customer_sentiment": one of {SENTIMENTS}
"call_summary": one or two short sentences in English
"""


def build_transcript(items) -> tuple[list, list]:
    """Chat history se (transcript, tools_used) banata hai."""
    transcript, tools = [], []
    for item in items:
        time = datetime.fromtimestamp(item.created_at, timezone.utc).isoformat()
        if item.type == "message" and item.role in ("user", "assistant") and item.text_content:
            speaker = "customer" if item.role == "user" else "aria"
            transcript.append({"time": time, "speaker": speaker, "text": item.text_content})
        elif item.type == "function_call":
            tools.append(item.name)
    return transcript, tools


def detect_language(transcript: list) -> str:
    text = " ".join(t["text"] for t in transcript if t["speaker"] == "customer")
    hindi = any("\u0900" <= c <= "\u097f" for c in text)
    latin = any(c.isascii() and c.isalpha() for c in text)
    if hindi and latin:
        return "hinglish"
    return "hi" if hindi else "en"


async def analyse(model, transcript: list) -> dict:
    """LLM se intent, status, sentiment aur summary."""
    chat = llm.ChatContext.empty()
    chat.add_message(role="system", content=PROMPT)
    chat.add_message(role="user", content="\n".join(
        f"{t['speaker']}: {t['text']}" for t in transcript))
    text = ""
    async with model.chat(chat_ctx=chat) as stream:
        async for chunk in stream:
            if chunk.delta and chunk.delta.content:
                text += chunk.delta.content
    return json.loads(text[text.find("{"):text.rfind("}") + 1])


async def save_call(call_id: str, aria, items):
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SECRET_KEY")
    if not url or not key:
        print("CALL NOT SAVED: Supabase keys nahi mili")
        return

    transcript, tools = build_transcript(items)
    result = {}
    if any(t["speaker"] == "customer" for t in transcript):
        try:
            result = await asyncio.wait_for(analyse(aria.llm, transcript), 5)
        except Exception as error:  # label na mile to bhi call save honi chahiye
            print("ANALYSIS FAILED:", type(error).__name__)

    def pick(name, allowed, default):
        return result.get(name) if result.get(name) in allowed else default

    handed_off = aria.call.handoff is not None
    row = {
        "call_id": call_id,
        "customer_intent": pick("customer_intent", INTENTS, "other"),
        "order_id": aria.call.last_order,
        "customer_verified": bool(aria.call.verified),
        "resolution_status": "needs_follow_up" if handed_off
        else pick("resolution_status", STATUSES, "unresolved"),
        "tools_used": tools,
        "handed_off_to_human": handed_off,
        "language": aria.language if aria.language in ("en", "hi", "hinglish")
        else detect_language(transcript),
        "customer_sentiment": pick("customer_sentiment", SENTIMENTS, "neutral"),
        "voice_settings": aria.voice_settings,
        "call_summary": str(result.get("call_summary") or "Summary not available."),
        "transcript": transcript,
    }

    headers = {"apikey": key, "Prefer": "return=minimal"}
    try:
        timeout = aiohttp.ClientTimeout(total=4)
        async with aiohttp.ClientSession(timeout=timeout) as http:
            async with http.post(f"{url.rstrip('/')}/rest/v1/calls",
                                 json=row, headers=headers) as response:
                if response.status == 201:
                    print("CALL SAVED:", call_id)
                else:
                    print("CALL NOT SAVED:", response.status, await response.text())
    except Exception as error:
        print("CALL NOT SAVED:", type(error).__name__)
