# Decisions

## Who uses this

Customers call Aria when they need help with an order, a refund or another problem. The support team watches calls and call summaries on the Aura dashboard.

## Three choices

1. **LiveKit for real-time voice calling.** I did not take a speech-to-speech model such as Gemini Live or OpenAI Realtime, because a clearly audible speed control was required and Sarvam's voice has a direct pace setting. A managed platform such as Vapi was the fallback if LiveKit did not work on the first day.
2. **Sarvam AI for speech and the language model.** It handles Hindi and Hinglish. I first planned to use Groq for the language model and dropped it, so there was one account and one key less to manage.
3. **Verification and cancellation rules in Python, not only in the prompt,** so that these actions are properly controlled. The other policies are still in the prompt.

## One thing the AI got wrong

While testing I noticed that the AI sometimes asked to confirm the same thing again and again. In one test I had to confirm a cancellation three times. I found this by testing different conversations and checking the call logs. The fix was to have Aria call the cancel tool straight away and ask for confirmation only once.

## What breaks first with 50 calls at once

My guess is that API rate limits or the available credits would be the first problem, because more calls at the same time mean more AI processing requests.
