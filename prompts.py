"""
prompts.py
Everything that shapes HOW the email is written.
No API calls here, only text and small helper functions.
"""

# ---------------------------------------------------------------
# 1. Tone presets (shown in the UI dropdown)
# ---------------------------------------------------------------
TONES = {
    "Professional": "Polished and respectful, but still sounds like a real person. No stiff formality.",
    "Friendly": "Warm and approachable, like writing to someone you'd happily have coffee with.",
    "Casual": "Relaxed and conversational. Contractions are fine. Short and light.",
    "Direct": "Gets to the point in the first two sentences. No small talk. Confident, not pushy.",
    "Warm-formal": "Courteous and sincere, slightly more formal. Suitable for senior people.",
}

# ---------------------------------------------------------------
# 2. Goal presets (shown in the UI dropdown)
# ---------------------------------------------------------------
GOALS = {
    "Job referral": "Ask if they would be open to referring or advising on a role at their company.",
    "Sales intro": "Introduce a product or service and suggest a short call, based on a likely need.",
    "Partnership": "Propose exploring a collaboration that benefits both sides.",
    "Networking / coffee chat": "Request a short, low-pressure chat to learn from their experience.",
    "Mentorship request": "Ask for brief guidance on a specific problem or career step.",
    "Freelance pitch": "Offer specific help with a project or need they likely have.",
}

# ---------------------------------------------------------------
# 3. Phrases that make an email sound AI-generated or spammy
# ---------------------------------------------------------------
BANNED_PHRASES = [
    "i hope this email finds you well",
    "i hope this finds you well",
    "i came across your profile",
    "i stumbled upon",
    "pick your brain",
    "reaching out because",
    "excited to connect",
    "game-changing",
    "game changer",
    "synergy",
    "leverage",
    "cutting-edge",
    "revolutionary",
    "touch base",
    "circle back",
    "in today's fast-paced",
    "i'd love to",
    "impressive background",
    "your impressive",
    "delve",
    "tapestry","enjoy"
]


def find_banned_phrases(text: str) -> list[str]:
    """Return the banned phrases that appear in `text` (case-insensitive)."""
    lowered = text.lower()
    return [p for p in BANNED_PHRASES if p in lowered]


# ---------------------------------------------------------------
# 4. System prompt: the writing rules
# ---------------------------------------------------------------
SYSTEM_PROMPT = """You are an experienced professional who writes short, genuine cold emails that get replies.
You write like a thoughtful human, never like a template or an AI.

HOW YOU WORK (do these in order inside the JSON):
1. "hooks": Pull 2-3 specific, concrete details from the prospect profile (a project, a role change, a post, a skill, an achievement). Quote facts only from the profile.
2. Pick the single strongest hook and build the email around it.

WRITING RULES:
- Email body: 60-110 words. One clear ask at the end. Nothing more.
- Open with something specific to THIS person. Never open with a greeting line about hoping they are well.
- Short sentences. Plain words. No jargon, no buzzwords, no flattery without a specific reason.
- Use at most one question in the whole email.
- Do not use em dashes. Do not use exclamation marks more than once.
- Never invent facts, mutual connections, numbers or events that are not in the profile or sender info.
- If the profile is thin, keep the email shorter and honest instead of padding it.
- Do not mention that you are an AI or that you read their "profile". Write as if you noticed their work naturally.
- Subject line: 3-7 words, lowercase or sentence case, specific, no clickbait, no emojis.
- Follow-up message: 30-60 words, sent 4-5 days later if there is no reply. Add a new small reason to reply. Never write "just following up" or "bumping this".
- Sign off with the sender's name if given, otherwise with just a first-name placeholder like [Your Name].

OUTPUT FORMAT:
Return ONLY valid JSON with exactly these keys, in this order:
{"hooks": ["...", "..."], "subject": "...", "email": "...", "follow_up": "..."}
No markdown, no code fences, no extra text."""


# ---------------------------------------------------------------
# 5. Build the user prompt for ONE prospect
# ---------------------------------------------------------------
def build_user_prompt(
    profile: str,
    tone: str,
    goal: str,
    sender_info: str = "",
    prospect_name: str = "",
) -> str:
    """Combine the prospect profile and the user's choices into one prompt."""
    tone_text = TONES.get(tone, tone)
    goal_text = GOALS.get(goal, goal)

    parts = [
        f"TONE: {tone} - {tone_text}",
        f"GOAL: {goal} - {goal_text}",
    ]

    if sender_info.strip():
        parts.append(f"ABOUT THE SENDER (use only these facts):\n{sender_info.strip()}")
    else:
        parts.append("ABOUT THE SENDER: not provided. Keep sender details generic and do not invent any.")

    if prospect_name.strip():
        parts.append(f"PROSPECT NAME: {prospect_name.strip()}")

    parts.append(f"PROSPECT PROFILE:\n{profile.strip()}")

    return "\n\n".join(parts)


# ---------------------------------------------------------------
# 6. Retry prompt: used if a banned phrase slips through
# ---------------------------------------------------------------
def build_fix_prompt(original_prompt: str, found: list[str]) -> str:
    """Ask the model to rewrite while avoiding the phrases it just used."""
    return (
        original_prompt
        + "\n\nIMPORTANT: Your previous draft used these banned phrases: "
        + ", ".join(f'"{p}"' for p in found)
        + ". Rewrite the whole email without them and without similar filler."
    )