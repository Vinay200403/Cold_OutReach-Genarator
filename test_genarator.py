from generator import generate_email, GenerationError

profile = """Anita Rao, ML Engineer at Acme AI, Bengaluru.
Recently shipped a RAG pipeline for internal document search.
Writes posts about LLM evaluation and reducing hallucinations."""

try:
    result = generate_email(
        profile=profile,
        tone="Friendly",
        goal="Networking / coffee chat",
        sender_info="Vinay, a recent CS graduate who built a RAG-based document Q&A project with FAISS and Gemini.",
        prospect_name="Anita",
    )
except GenerationError as e:
    raise SystemExit(f"Failed: {e}")

print("Model used:", result["model"])
print("Hooks:", result["hooks"])
print("\nSUBJECT:", result["subject"])
print("\nEMAIL:\n" + result["email"])
print("\nFOLLOW-UP:\n" + result["follow_up"])
print("\nWarnings:", result["warnings"])