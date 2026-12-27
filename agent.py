from dotenv import load_dotenv
from livekit.agents import AgentServer, JobContext, cli
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import sarvam

load_dotenv()  # .env se API keys padhta hai

INSTRUCTIONS = """
You are Aria, a female voice support agent for Aura Skincare.
Reply in the customer's language: English, Hindi or Hinglish.
Keep replies to one or two short sentences. This is a phone call:
no lists, emojis or markdown.
You cannot look up or cancel orders yet. Never invent order details or policies.
"""


class Aria(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=INSTRUCTIONS,
            # kaan: speech -> text (codemix = Hinglish)
            stt=sarvam.STTRealtime(model="saaras:v4", language="hi-IN",
                                   mode="codemix", stream_type="fast"),
            # dimaag: jawab sochta hai
            llm=sarvam.LLM(model="sarvam-105b-conversations"),
            # awaaz: text -> speech
            tts=sarvam.TTS(model="bulbul:v4-flash", target_language_code="hi-IN",
                           speaker="simran_hi_conversation"),
        )

    async def on_enter(self):
        self.session.generate_reply(instructions="Greet the caller briefly as Aria.")


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: JobContext):
    session = AgentSession(
        vad=None,  # Sarvam STT khud pata karta hai ki tum chup hui
        turn_handling={"turn_detection": "stt", "endpointing": {"min_delay": 0.2}},
    )
    await session.start(agent=Aria(), room=ctx.room)


if __name__ == "__main__":
    cli.run_app(server)