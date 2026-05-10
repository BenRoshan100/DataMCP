"""
Evaluation layer — three scorers for every conversation turn.
1. Tool selection accuracy (against benchmark ground truth)
2. Answer groundedness (numeric overlap between tool result and narrative)
3. Response completeness (LLM-as-Judge)
"""

import os
import re
import json

from dotenv import load_dotenv
from openai import OpenAI

from eval.benchmark_queries import get_expected_tool

load_dotenv()

client = OpenAI(
    api_key=os.getenv("EURON_API_KEY"),
    base_url="https://api.euron.one/api/v1/euri",
)
JUDGE_MODEL = "gpt-4.1"


# ─── Scorer 1: Tool Selection Accuracy ───────────────────────────────────────

def score_tool_selection(query: str, selected_tool: str) -> dict:
    """
    Compare selected tool against ground truth.
    Returns {"score": 1.0|0.0|None, "expected": str|None, "selected": str}
    """
    expected = get_expected_tool(query)
    if expected is None:
        return {"score": None, "expected": None, "selected": selected_tool}
    return {
        "score": 1.0 if selected_tool == expected else 0.0,
        "expected": expected,
        "selected": selected_tool,
    }


# ─── Scorer 2: Answer Groundedness ───────────────────────────────────────────

def _extract_numbers(text: str) -> set[str]:
    """Extract numeric values from text, normalizing formatting."""
    if isinstance(text, dict):
        text = json.dumps(text, default=str)
    # Match integers and decimals, strip trailing zeros
    raw = re.findall(r'\b\d[\d,]*\.?\d*\b', str(text))
    cleaned = set()
    for n in raw:
        # Remove commas, strip trailing zeros after decimal
        n = n.replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        if n and n not in ("0", "1"):  # Skip trivially common numbers
            cleaned.add(n)
    return cleaned


def score_groundedness(tool_result: dict, narrative: str) -> dict:
    """
    Check if numbers in narrative appear in tool result.
    Returns {"score": float, "matched": int, "total": int, "confidence": str}
    """
    result_numbers = _extract_numbers(tool_result)
    narrative_numbers = _extract_numbers(narrative)

    if not result_numbers:
        return {"score": 1.0, "matched": 0, "total": 0, "confidence": "High"}

    # Check how many narrative numbers appear in the result
    matched = len(narrative_numbers & result_numbers)
    total = len(narrative_numbers) if narrative_numbers else 0

    if total == 0:
        # Narrative has no numbers — can't verify
        return {"score": 1.0, "matched": 0, "total": 0, "confidence": "High"}

    score = matched / total

    if score >= 0.8:
        confidence = "High"
    elif score >= 0.5:
        confidence = "Medium"
    else:
        confidence = "Low"

    return {
        "score": round(score, 2),
        "matched": matched,
        "total": total,
        "confidence": confidence,
    }


# ─── Scorer 3: Response Completeness (LLM-as-Judge) ──────────────────────────

COMPLETENESS_PROMPT = """You are an evaluator. A user asked: "{question}"
The system responded: "{narrative}"

Score the response on completeness from 0 to 3:
3 = Fully answers the question with all relevant context
2 = Answers the core question but misses secondary details
1 = Partially answers — some key information missing
0 = Does not answer the question

Return only a JSON object: {{"score": N, "reason": "one sentence"}}"""


def score_completeness(question: str, narrative: str) -> dict:
    """
    LLM-as-Judge completeness score.
    Returns {"score": int (0-3), "reason": str}
    """
    prompt = COMPLETENESS_PROMPT.format(
        question=question,
        narrative=narrative[:1000],  # Truncate to avoid token waste
    )

    try:
        response = client.chat.completions.create(
            model=JUDGE_MODEL,
            max_tokens=100,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        text = (response.choices[0].message.content or "").strip()

        # Parse JSON response
        # Handle cases where LLM wraps in markdown code blocks
        if "```" in text:
            text = re.search(r'\{.*\}', text, re.DOTALL)
            text = text.group(0) if text else "{}"

        parsed = json.loads(text)
        return {
            "score": int(parsed.get("score", 0)),
            "reason": parsed.get("reason", "No reason provided"),
        }
    except Exception:
        return {"score": -1, "reason": "Evaluation failed"}


# ─── Combined Evaluator ──────────────────────────────────────────────────────

def evaluate_response(
    question: str,
    tool_name,
    tool_result,
    narrative,
) -> dict:
    """
    Run all 3 scorers and return combined evaluation.
    """
    eval_result = {
        "tool_selection": None,
        "groundedness": None,
        "completeness": None,
    }

    # 1. Tool selection (only if a tool was called)
    if tool_name:
        eval_result["tool_selection"] = score_tool_selection(question, tool_name)

    # 2. Groundedness (only if we have both result and narrative)
    if tool_result and narrative:
        eval_result["groundedness"] = score_groundedness(tool_result, narrative)

    # 3. Completeness (only if we have a narrative)
    if narrative:
        eval_result["completeness"] = score_completeness(question, narrative)

    return eval_result
