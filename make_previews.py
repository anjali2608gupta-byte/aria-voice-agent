"""Dono voices ke preview audio ek baar banata hai: python make_previews.py"""
import asyncio
from pathlib import Path

import aiohttp
from dotenv import load_dotenv
from livekit.plugins import sarvam

from agent import VOICES

load_dotenv()  # .env se Sarvam key

TEXT = "Hi, I am Aria from Aura Skincare."
FOLDER = Path("web/public/previews")


async def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    async with aiohttp.ClientSession() as http:
        for name, speaker in VOICES.items():
            file = FOLDER / f"{name}.wav"
            if file.exists():  # dobara paise kharch na hon
                print("Pehle se hai:", file)
                continue
            tts = sarvam.TTS(model="bulbul:v4-flash", target_language_code="en-IN",
                             speaker=speaker, http_session=http)
            audio = await tts.synthesize(TEXT).collect()
            file.write_bytes(audio.to_wav_bytes())
            print("Ban gaya:", file)


asyncio.run(main())
