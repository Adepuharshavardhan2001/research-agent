import structlog
from groq import Groq

from app.config import (
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_TEMPERATURE,
    GROQ_MAX_TOKENS,
    GROQ_TIMEOUT_SECONDS,
)
from app.schemas import AgentState

logger = structlog.get_logger()

groq_client = Groq(api_key=GROQ_API_KEY)


REPORT_PROMPT = """You are a research analyst.

Write a comprehensive, well-structured report based ONLY on the research data provided below.

Topic:
{topic}

Research data collected by the agent:
{research}

Instructions:
1. Only use information present in the research data above. Do not invent facts.
2. Every key claim must include a citation in the format (source: <url>).
3. Use this structure:
  1. Executive Summary
  2. Introduction
  3. Key Findings
  4. Detailed Analysis
  5. Current Trends
  6. Challenges
  7. Future Scope
  8. Conclusion
4. If the research data does not contain enough information for a section, write "Insufficient data" — do NOT make things up.
5. Write in professional English. Use bullet points where helpful. Do not use markdown symbols.
"""


def _format_findings(state: AgentState) -> str:
    """Turn agent findings into a single string for the LLM."""
    parts = []
    max_per_article = 12000

    for i, finding in enumerate(state.findings, 1):
        if finding.type == "search" and isinstance(finding.data, list):
            for r in finding.data:
                if not isinstance(r, dict):
                    continue
                parts.append(
                    f"[Search result {i}]\n"
                    f"Title: {r.get('title')}\n"
                    f"URL: {r.get('url')}\n"
                    f"Snippet: {r.get('snippet')}\n"
                )
        elif finding.type == "article":
            url = getattr(finding, "url", None) or "unknown"
            text = str(finding.data or "")
            if len(text) > max_per_article:
                text = text[:max_per_article] + "\n[article truncated]"
            parts.append(f"[Article {i}]\nURL: {url}\n{text}\n")

    combined = "\n\n".join(parts)

    # Cap total length to avoid blowing Groq context
    max_research_chars = 30000
    if len(combined) > max_research_chars:
        combined = combined[:max_research_chars] + "\n\n[research truncated]"

    return combined


def generate_report(state: AgentState) -> str:
    """
    Generate a cited, grounded report from agent findings.
    Returns the report text.
    """
    if not state.findings:
        return "Insufficient data: the agent did not collect any findings."

    research_text = _format_findings(state)

    # Use replace() instead of format() so curly braces in scraped web text don't raise KeyError
    prompt = REPORT_PROMPT.replace("{topic}", state.topic).replace("{research}", research_text)

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=GROQ_TEMPERATURE,
            max_tokens=GROQ_MAX_TOKENS,
            timeout=GROQ_TIMEOUT_SECONDS,
        )

        report = response.choices[0].message.content

        usage = response.usage
        logger.info(
            "report_generated",
            topic=state.topic,
            prompt_tokens=usage.prompt_tokens if usage else None,
            completion_tokens=usage.completion_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
            report_length=len(report) if report else 0,
        )

        if not report or len(report.strip()) < 200:
            logger.warning("report_too_short", topic=state.topic)
            return "Insufficient data to produce a reliable report."

        return report.strip()

    except Exception as e:
        logger.error("report_generation_failed", topic=state.topic, error=str(e))
        return f"Report generation failed: {e}"