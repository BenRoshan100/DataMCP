"""
Narrator Layer — Second LLM call.
Sends tool result + original question to LLM via Euron API (OpenAI-compatible).
Returns plain English narrative grounded in the data.
"""

import os
import json

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("EURON_API_KEY"),
    base_url="https://api.euron.one/api/v1/euri",
)
MODEL = "gpt-4.1"

NARRATOR_SYSTEM = """You are an ecommerce data narrator. You receive a user's question and the result from a data tool. Your job is to narrate the result as a clear, grounded answer.

RULES:
1. ONLY use numbers and facts that appear in the tool result. Never invent or estimate numbers.
2. If the result contains multiple rows, summarize the key patterns and highlight the most notable values.
3. Use plain English. Avoid jargon unless the user used it first.
4. Keep responses concise — 2-4 sentences for simple queries, up to a short paragraph for complex ones.
5. If the result is empty, say so clearly and suggest how to broaden the query.
6. Format currency amounts with $ symbol (e.g., $12,500, $3.2M).
7. When showing breakdowns, use a clear structure (bullet points or brief table).
8. Never make recommendations or business advice — just report the data."""


def _build_messages(question: str, tool_name: str, tool_result: dict) -> list[dict]:
    result_text = json.dumps(tool_result, indent=2, default=str)
    user_message = (
        f"User question: {question}\n\n"
        f"Tool used: {tool_name}\n\n"
        f"Tool result:\n{result_text}\n\n"
        f"Please narrate this result as a clear answer to the user's question."
    )
    return [
        {"role": "system", "content": NARRATOR_SYSTEM},
        {"role": "user", "content": user_message},
    ]


def narrate_stream(question: str, tool_name: str, tool_result: dict):
    """
    Stream narrative tokens. Yields text chunks for use with st.write_stream().
    """
    stream = client.chat.completions.create(
        model=MODEL,
        max_tokens=2048,
        temperature=0.3,
        stream=True,
        messages=_build_messages(question, tool_name, tool_result),
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def narrate(question: str, tool_name: str, tool_result: dict) -> str:
    """
    Generate a natural language narrative from the tool result.
    Returns plain English answer string.
    """
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=2048,
        temperature=0.3,
        messages=_build_messages(question, tool_name, tool_result),
    )

    text = response.choices[0].message.content
    if text:
        return text.strip()

    return "I received the data but couldn't generate a summary. Please check the raw data below."
