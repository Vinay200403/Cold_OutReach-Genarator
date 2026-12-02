from prompts import build_user_prompt, find_banned_phrases, SYSTEM_PROMPT

prompt = build_user_prompt(
    profile="Anita Rao, ML Engineer at Acme AI. Recently shipped a RAG pipeline. Posts about LLM evaluation.",
    tone="Friendly",
    goal="Networking / coffee chat",
    sender_info="Vinay, final-year CS graduate building a RAG project.",
    prospect_name="Anita",
)

print(prompt)
print("\n--- banned phrase check ---")
print(find_banned_phrases("I hope this email finds you well. Let's leverage synergy."))