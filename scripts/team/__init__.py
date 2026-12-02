"""The AI team. Claude (in chat) is the manager; each member below has one job and its own tool.

  ai.py        - phone lines to the outside AIs (Gemini, Groq)
  casting.py   - "Casting director": speechbrain ECAPA finds who speaks each line, male/female, and a voice sample per character
  listener.py  - "Emotion coach" (Gemini, listens to audio): emotion + intensity of every original line
  writer.py    - "Script writer" (Gemini text, Groq for joke drafts): localized, funny EN/VI lines that fit the timing
  voices.py    - "Voice actors": VieNeu-TTS (Vietnamese), Chatterbox (English), Gemini TTS for big emotional peaks
  reviewer.py  - "Audience panel" (Gemini, listens to the finished dub): viewers of many ages score it and list fixes
"""
