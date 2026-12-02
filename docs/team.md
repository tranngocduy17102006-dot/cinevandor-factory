# The AI team

Claude (in chat) is the manager. It takes the video, writes the job, starts the factory, checks the results and makes the final call. Every other job goes to the member that does it best, and each member works with its own open-source tool from GitHub.

| Role | AI / tool (GitHub) | Job |
|---|---|---|
| Sound engineer | BS-RoFormer via python-audio-separator (MIT); Demucs as backup | Removes the original voices more cleanly than Demucs |
| Casting director | speechbrain ECAPA (Apache-2.0) + inaSpeechSegmenter (MIT) + pitch | Who speaks each line, male or female, a clean voice sample per character |
| Emotion coach | Gemini (listens to the original voices) | Emotion, intensity, age and acting note for every line |
| Sound-event listener | SenseVoice (FunASR) | Finds real laughs and cries so they are kept without any Chinese words |
| Chinese expert | DeepSeek / Qwen via OpenRouter | Explains jokes, slang and puns in the Chinese lines before writing |
| Script writer | Gemini; OpenRouter and Groq as backups | Localized, funny EN/VI lines that fit each line's speaking time (docs/translation_style.md) |
| Vietnamese voice actor | VieNeu-TTS (Apache-2.0) | Speaks each line in the character's own voice |
| English voice actor | Chatterbox (MIT) | Speaks each line in the character's voice, emotion strength per line |
| Big-moment voice | Gemini TTS, then Chatterbox VC to the character's voice | Shouts, crying, fear, surprise |
| Quality checker | UTMOSv2 (MIT) | Scores how natural each line sounds; broken lines get a retake |
| Timing | ffmpeg rubberband | Speeds lines up or slows them down to fit the mouth, without the "chipmunk" sound |
| Audience panel | Gemini (listens to the finished dub) | 12 viewers aged 13 to 55 plus professionals score it; their top fixes feed the next episode's script writer |

Keys live only in GitHub Actions secrets: GEMINI_API_KEY, GROQ_AIP_KEY, OPENROUTER_AIP_KEY, HUGGINGFACE_API_KEY (the "AIP" spellings are accepted). Every member is optional: if a tool fails to install or an AI is busy, the job falls back to the next one and the video is still made.

To use the team on a job, add `"team": {}` and set `"engines": {"en": "team", "vi": "team"}` in its job.json. Options: `rewrite`, `separator`, `keep_laughs`, `quality_check`, `min_mos`, `peak_limit`.

A 90-second example job is parked in examples/teamtest (it is outside jobs/, so it does not run).
