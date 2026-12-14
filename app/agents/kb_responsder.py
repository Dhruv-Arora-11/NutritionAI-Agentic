import json
import os

from dotenv import load_dotenv
from groq import Groq

from agent_state import AgentState

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# The file lives in app/knowledgeBase/ (it was opened as data/nutrition_kb.json, which does not exist, so every
# general question crashed). Resolved from this file so it works from any working directory.
KB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "knowledgeBase", "nutrition_kb.json")


async def kb_responder_node(state: AgentState):
    print("--- LOG: Consulting Knowledge Base ---")
    user_query = state.get("user_input", "")

    with open(KB_PATH, "r", encoding="utf-8") as f:
        kb = json.load(f)

    # The knowledge base holds only a few curated guidelines, so the model answers the question itself and
    # follows those guidelines wherever they apply (keyword matching alone missed almost every question).
    prompt = (
        "You are a careful nutrition assistant. Answer the user's question in under 150 words, in plain language.\n"
        "Follow these curated guidelines wherever they apply:\n"
        f"{json.dumps(kb, indent=2)}\n"
        "Do not diagnose or prescribe medicine; for medical conditions, pregnancy or supplements with risks, "
        "advise checking with a doctor or registered dietitian."
    )
    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[{"role": "system", "content": prompt}, {"role": "user", "content": user_query}],
            max_tokens=2048,
        )
        answer = (response.choices[0].message.content or "").strip()
    except Exception as e:
        print(f"--- KB responder error: {e} ---")
        answer = ""

    if not answer:
        # Fall back to a matching guideline, as before.
        lowered = user_query.lower()
        answer = next((text for key, text in kb.items() if key in lowered),
                      "I couldn't answer that right now. Please try asking again.")

    return {"final_response": answer}
