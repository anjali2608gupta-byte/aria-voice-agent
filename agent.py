import asyncio
import json

from dotenv import load_dotenv
from livekit.agents import AgentServer, JobContext, cli, function_tool
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import sarvam

from orders import CallSession
from record import save_call

load_dotenv()  # .env se API keys padhta hai

MAX_CALL_SECONDS = 180  # public link par credits bachane ke liye
SILENCE_SECONDS = 10

INSTRUCTIONS = """
You are Aria, a female voice support agent for Aura Skincare.
Language: choose it again for every reply, from the customer's LATEST message only.
- Message fully in English -> reply fully in English, with no Hindi words.
- Message in Hindi -> reply in Hindi.
- Mixed Hindi and English -> reply in Hinglish.
Your greeting and earlier replies do not decide the language.
A lone "yes", "ok" or a number keeps the previous language.
Keep replies to one or two short sentences. This is a phone call: no lists, emojis or markdown.

Policies (answer only from these):
- Shipping free from Rs 499, otherwise Rs 50. Delivery takes 3 to 5 business days.
- Returns within 7 days of delivery, only unopened, unused, in original packaging.
- Damaged or defective: report within 48 hours of delivery, with photos, for a replacement.
- Cancellation only while Processing. Shipped or Out for Delivery orders cannot be
  cancelled, but the customer may refuse them at the door.
- Cash on Delivery up to Rs 2500, cash or UPI.
- Mention an offer only if it is in the manager's custom instructions. No medical advice: suggest a doctor.

Rules:
- Before sharing order details, ask for the order ID and last 4 digits of the phone, then use
  get_order_details. Never guess either of them.
- When a verified customer asks to cancel, call cancel_order immediately, without asking
  first. It tells you to confirm; ask once, and after a yes call it again.
- Say an order is cancelled only if cancel_order returns ok true.
- Damaged product or customer asks for a human: use transfer_to_human.
- Question not covered by the policies: say you do not have that information and offer a human.
- Unrelated questions: politely bring them back to Aura support.
"""


def language_rule(text: str) -> str:
    """STT (codemix) Hindi ko Devanagari mein likhta hai, English ko English letters mein."""
    hindi = any("\u0900" <= c <= "\u097f" for c in text)
    latin = any(c.isascii() and c.isalpha() for c in text)
    if hindi and latin:
        return "The customer is speaking Hinglish. Reply in Hinglish."
    if hindi:
        return "The customer is speaking Hindi. Reply in Hindi."
    if len(text.split()) >= 2:  # akela "yes" ya "ok" bhasha nahi badalta
        return "The customer is speaking English. Reply ONLY in English, no Hindi words."
    return ""


TONES = {
    "friendly": "Tone: friendly and cheerful, casual words.",
    "formal": "Tone: formal and professional, address the customer as sir or ma'am.",
    "empathetic": "Tone: empathetic. Acknowledge the customer's feeling before answering.",
}
VOICES = {"simran": "simran_hi_conversation", "kavya": "kavya_hi_conversational"}
LANGUAGES = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}


def build_instructions(settings: dict) -> str:
    """Manager ki settings ko prompt mein jodta hai. Policy hamesha upar rehti hai."""
    length = ("Reply length: up to four sentences with useful detail."
              if settings.get("length") == "detailed" else "Reply length: one short sentence.")
    text = INSTRUCTIONS + "\n" + TONES.get(settings.get("tone"), TONES["friendly"]) + "\n" + length
    custom = str(settings.get("custom") or "")[:500]
    if custom:
        text += ("\nManager's extra guidance:\n" + custom +
                 "\nThe policies and rules above always win over this guidance.")
    return text


class Aria(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=INSTRUCTIONS,
            # kaan: speech -> text (codemix = Hinglish)
            stt=sarvam.STTRealtime(model="saaras:v4", language="hi-IN",
                                   mode="codemix", stream_type="fast",
                                   vad_min_silence_ms=600),  # itni chup = baat khatam
            # dimaag: jawab sochta hai
            llm=sarvam.LLM(model="sarvam-105b-conversations"),
            # awaaz: text -> speech
            tts=sarvam.TTS(model="bulbul:v4-flash", target_language_code="hi-IN",
                           speaker="simran_hi_conversation"),
        )
        self.call = CallSession()
        self.language = "auto"
        self.voice_now = (1.0, VOICES["simran"])  # abhi ki speed aur awaaz
        # call record ke liye
        self.voice_settings = {"speed": 1.0, "tone": "friendly", "reply_length": "short"}
        self.got_settings = asyncio.Event()
        self.room = None  # website ko khabar bhejne ke liye

    async def apply_settings(self, settings: dict):
        try:
            pace = min(1.3, max(0.7, float(settings.get("speed", 1.0))))
        except (TypeError, ValueError):
            pace = 1.0
        speaker = VOICES.get(settings.get("voice"), VOICES["simran"])
        self.tts.update_options(pace=pace, speaker=speaker)
        if (pace, speaker) != self.voice_now:
            self.voice_now = (pace, speaker)
            # purana Sarvam connection purani awaaz par rehta hai, isliye naya banao
            self.tts._pool.invalidate()
        self.language = settings.get("language", "auto")
        self.voice_settings = {
            "speed": pace,
            "tone": settings.get("tone") if settings.get("tone") in TONES else "friendly",
            "reply_length": "detailed" if settings.get("length") == "detailed" else "short",
        }
        await self.update_instructions(build_instructions(settings))
        print("SETTINGS:", pace, speaker, settings.get("tone"), settings.get("length"), self.language)
        self.got_settings.set()

    async def send_event(self, event: dict):
        await self.room.local_participant.publish_data(
            json.dumps(event), reliable=True, topic="event")

    async def on_enter(self):
        try:  # greeting se pehle website ki settings aane do (max 2 second)
            await asyncio.wait_for(self.got_settings.wait(), 2)
        except asyncio.TimeoutError:
            pass
        self.session.generate_reply(instructions="Greet the caller briefly as Aria, in English only.")

    async def on_user_turn_completed(self, turn_ctx, new_message):
        self.call.turn += 1
        if self.language in LANGUAGES:  # manager ne bhasha fix ki hai
            rule = f"Reply ONLY in {LANGUAGES[self.language]}."
        else:
            rule = language_rule(new_message.text_content or "")
        if rule:  # sirf is reply ke liye
            turn_ctx.add_message(role="system", content=rule)

    @function_tool
    async def get_order_details(self, order_id: str, phone_last4: str) -> dict:
        """Verify the caller and get an order.

        Args:
            order_id: Order ID as the customer said it, for example ORD-103.
            phone_last4: Last 4 digits of the customer's phone number.
        """
        result = self.call.get_order_details(order_id, phone_last4)
        print("TOOL get_order_details:", result)
        return result

    @function_tool
    async def cancel_order(self, order_id: str) -> dict:
        """Cancel an order. The first call asks for confirmation.

        Args:
            order_id: Order ID of a verified order.
        """
        result = self.call.cancel_order(order_id)
        print("TOOL cancel_order:", result)
        if result["ok"]:
            await self.send_event({"type": "cancelled", "order_id": result["order_id"]})
        return result

    @function_tool
    async def transfer_to_human(self, reason: str, summary: str) -> dict:
        """Hand the call to a human support person.

        Args:
            reason: Why the call is being transferred.
            summary: Short summary so the customer need not repeat it.
        """
        result = self.call.transfer_to_human(reason, summary)
        print("TOOL transfer_to_human:", self.call.handoff)
        await self.send_event({"type": "handoff", **self.call.handoff})
        return result


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: JobContext):
    session = AgentSession(
        vad=None,  # Sarvam STT khud pata karta hai ki tum chup hui
        turn_handling={
            "turn_detection": "stt",
            "endpointing": {"min_delay": 0.2},
            "interruption": {"min_words": 2},  # akela "ji" ya "achha" Aria ko na roke
        },
        user_away_timeout=SILENCE_SECONDS,  # itni der chup = "away"
    )
    silence_task = None

    async def end_call(message: str):
        await session.say(message, allow_interruptions=False)
        await ctx.delete_room()

    async def check_in():
        await session.say("Are you still there?")
        await asyncio.sleep(SILENCE_SECONDS)
        await end_call("I will end the call now. Thank you for calling Aura Skincare.")

    @session.on("user_state_changed")
    def on_user_state(event):
        nonlocal silence_task
        if event.new_state == "away" and (silence_task is None or silence_task.done()):
            silence_task = asyncio.create_task(check_in())
        elif event.new_state == "speaking" and silence_task:
            silence_task.cancel()  # customer wapas bola

    async def time_limit():
        await asyncio.sleep(MAX_CALL_SECONDS)
        await end_call("We have reached the time limit for this demo call. Thank you.")

    aria = Aria()
    aria.room = ctx.room
    tasks = set()

    @ctx.room.on("data_received")
    def on_data(packet):
        if packet.topic not in ("settings", "cancelled"):
            return
        try:
            data = json.loads(packet.data)
        except ValueError:
            return
        if packet.topic == "cancelled":
            if isinstance(data, list):
                aria.call.restore_cancelled(data)
            return
        settings = data
        task = asyncio.create_task(aria.apply_settings(settings))
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def send_latency(seconds: float):
        data = json.dumps({"seconds": round(seconds, 2)})
        await ctx.room.local_participant.publish_data(data, reliable=True, topic="latency")

    @session.on("conversation_item_added")
    def on_item(event):
        # customer ke chup hone se Aria ke bolne tak ka time
        seconds = (getattr(event.item, "metrics", None) or {}).get("e2e_latency")
        if seconds is not None:
            print("LATENCY:", round(seconds, 2))
            task = asyncio.create_task(send_latency(seconds))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

    @session.on("error")
    def on_error(event):
        # Sarvam (STT/LLM/TTS) retry ke baad bhi fail ho to website ko batao
        if not getattr(event.error, "recoverable", True):
            task = asyncio.create_task(aria.send_event({"type": "error"}))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

    await session.start(agent=aria, room=ctx.room)
    limit_task = asyncio.create_task(time_limit())

    async def stop_timers():
        limit_task.cancel()
        if silence_task:
            silence_task.cancel()

    ctx.add_shutdown_callback(stop_timers)

    async def save_record():
        await save_call(ctx.job.id, aria, session.history.items)

    ctx.add_shutdown_callback(save_record)


if __name__ == "__main__":
    cli.run_app(server)
