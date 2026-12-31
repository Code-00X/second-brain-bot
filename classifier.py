"""3-layer classifier for Marie's smart inbox.

Layer 1: Fixed rules and explicit English hashtags (zero API cost, high confidence).
Layer 2: Classification with Gemini Flash-Lite (`gemini-3.5-flash-lite`) via
         `google-genai` (no Google Search Grounding tools). For text-only inputs,
         uses a two-step flow: if the first call returns low confidence or flags
         an unfamiliar term, it runs a quick free DuckDuckGo search and makes a
         second Gemini call with the retrieved snippets for context.
Layer 3: Safe fallback to `unclassified` (low confidence) on API errors or
         ambiguous / captionless image input (confirmed with inline buttons in Telegram).

Note: User text and image captions may be written in English or Spanish, while
generated titles and summaries are always returned in English.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import os
import re
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field, ValidationError

load_dotenv()

logger = logging.getLogger(__name__)

# Configurable via environment; defaults to the free-tier Flash-Lite model (500 RPD / 15 RPM).
DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# DuckDuckGo fallback search settings (text-only Step 2).
MAX_SEARCH_RESULTS = 3
MAX_SEARCH_QUERY_LENGTH = 200

# Signals in Gemini's output that it did not recognize a term.
UNKNOWN_TERM_PATTERN = re.compile(
    r"\b("
    r"unknown|unfamiliar|unrecognized|unclear|ambiguous|"
    r"not sure|cannot identify|can't identify|no context|without context|"
    r"desconocid\w*|no s[eé]|sin contexto|ambigu\w*|no reconoc\w*"
    r")\b",
    re.IGNORECASE,
)

# Layer 1 explicit hashtags (English only).
PREFIX_CATEGORY_MAP = {
    "music": "music",
    "todo": "todo",
    "shopping": "shopping",
    "general": "general",
}

PREFIX_PATTERN = re.compile(
    r"^\s*#(music|todo|shopping|general)(?:\b|(?=\s|$))[\s:\-]*",
    re.IGNORECASE,
)

# Spotify links are always routed directly to music.
SPOTIFY_URL_PATTERN = re.compile(
    r"(?:https?://)?(?:open\.|play\.)?spotify\.com/\S+",
    re.IGNORECASE,
)

SYSTEM_PROMPT = """\
You are a personal note classification assistant for a "second brain" inbox.
The user may write notes, links, or image captions in English OR Spanish—understand both languages fluently.
Always write your output fields (`short_title` and `summary`) in clear, natural English.
Analyze the provided text and/or image (plus any web search snippets if included in the prompt).
Return strictly a JSON object (with no markdown fences or extra commentary) matching these exact keys:
{
  "category": "music" | "todo" | "shopping" | "general" | "unclassified",
  "short_title": "3 to 6 words, clear and descriptive (in English)",
  "summary": "1 to 2 concise sentences (in English)",
  "confidence": "high" | "low"
}

Allowed categories:
- "music": songs, albums, artists, music recommendations, playlists, concerts, or lyrics.
- "todo": tasks, reminders, deadlines, or concrete actions the user needs to do (other than buying items).
- "shopping": groceries, products, supplies, or things to buy / pick up at a store.
- "general": informative notes, ideas, reading links, references, quotes, or useful memories.
- "unclassified": overly ambiguous, incomplete, unfamiliar, or contextless content.

Confidence rules:
- Use confidence "high" ONLY when you recognize the content and the category is unmistakably clear.
- Use confidence "low" (and prefer category="unclassified") if:
  - you do not recognize a proper noun, artist, song, album, movie, brand, product, or specific term (do NOT guess),
  - the message is ambiguous, very short/generic, or a single word without context
    (for example: "screws", "call", "water", "check", "tornillos", "llamar", "agua"), or
  - it is an image without any caption explaining the user's intent.

Always generate (in English):
- short_title: 3 to 6 words, clear and descriptive.
- summary: 1 to 2 concise sentences describing the content (or what is visible in the image).
"""

# Reusable Gemini client to avoid reinitializing per message.
_cached_client: genai.Client | None = None
_cached_api_key: str | None = None


class GeminiClassification(BaseModel):
    """Strict JSON schema returned by Gemini."""

    category: Literal["music", "todo", "shopping", "general", "unclassified"] = Field(
        description="Category assigned to the content."
    )
    short_title: str = Field(
        description="Brief descriptive title (3 to 6 words) in English."
    )
    summary: str = Field(
        description="Concise summary (1 to 2 sentences) in English."
    )
    confidence: Literal["high", "low"] = Field(
        description="Confidence level for the classification."
    )


def _get_gemini_client() -> genai.Client | None:
    """Return a reusable `google-genai` client instance."""
    global _cached_client, _cached_api_key

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        logger.warning("GEMINI_API_KEY is not configured; using safe fallback.")
        return None

    if _cached_client is None or _cached_api_key != api_key:
        # Disable SDK automatic retries (default is 5 attempts including HTTP 429)
        # so a rate limit error does not burn through the free 15 RPM quota.
        _cached_client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )
        _cached_api_key = api_key

    return _cached_client


def _make_short_title(text: str, default: str = "Untitled note") -> str:
    """Generate a readable short title from raw text without calling AI."""
    clean = " ".join(text.split())
    if not clean:
        return default
    if len(clean) <= 50:
        return clean
    return clean[:47].rstrip() + "..."


def _detect_image_mime_type(image_path: Path) -> str:
    """Detect the real MIME type of an image using Pillow (with extension fallback)."""
    try:
        with Image.open(image_path) as img:
            if img.format:
                detected = Image.MIME.get(img.format.upper())
                if detected:
                    return detected
    except (UnidentifiedImageError, OSError):
        pass

    guessed, _ = mimetypes.guess_type(str(image_path))
    return guessed if guessed and guessed.startswith("image/") else "image/jpeg"


def _apply_layer1_rules(text: str) -> dict[str, Any] | None:
    """Layer 1: evaluate explicit English hashtags and Spotify links."""
    if not text or not text.strip():
        return None

    # 1. Explicit English hashtag at the start of the message.
    prefix_match = PREFIX_PATTERN.match(text)
    if prefix_match:
        raw_tag = prefix_match.group(1).lower()
        category = PREFIX_CATEGORY_MAP[raw_tag]
        clean_content = text[prefix_match.end():].strip()

        return {
            "category": category,
            "short_title": _make_short_title(
                clean_content, default=f"Entry in {category.title()}"
            ),
            "summary": (
                clean_content[:180]
                if clean_content
                else f"Saved manually using #{raw_tag}."
            ),
            "confidence": "high",
            "clean_content": clean_content,
            "layer": 1,
        }

    # 2. Spotify links always go straight to Music.
    if SPOTIFY_URL_PATTERN.search(text):
        clean_content = text.strip()
        return {
            "category": "music",
            "short_title": _make_short_title(clean_content, default="Spotify link"),
            "summary": "Spotify link automatically filed under Music.",
            "confidence": "high",
            "clean_content": clean_content,
            "layer": 1,
        }

    return None


def _apply_layer3_fallback(text: str, has_image: bool, reason: str) -> dict[str, Any]:
    """Layer 3: safe fallback so no message is ever lost on errors or doubts."""
    clean_content = text.strip()
    if clean_content:
        title = _make_short_title(clean_content)
        summary = f"Pending manual classification ({reason})."
    elif has_image:
        title = "Untitled image"
        summary = f"Image saved pending manual classification ({reason})."
    else:
        title = "Unclassified entry"
        summary = f"Pending manual classification ({reason})."

    return {
        "category": "unclassified",
        "short_title": title,
        "summary": summary,
        "confidence": "low",
        "clean_content": clean_content,
        "layer": 3,
    }


def _is_rate_limit_error(exc: Exception) -> bool:
    """Return True when Gemini responds with HTTP 429 / RESOURCE_EXHAUSTED."""
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        status = (getattr(exc, "status", None) or "").upper()
        message = (getattr(exc, "message", None) or "").upper()
        return (
            code == 429
            or status == "RESOURCE_EXHAUSTED"
            or "RESOURCE_EXHAUSTED" in message
            or "RATE LIMIT" in message
        )
    return False


def _needs_web_search(
    parsed: GeminiClassification,
    clean_content: str,
    has_image: bool,
) -> bool:
    """Return True when a text-only classification should be enriched via DuckDuckGo."""
    if has_image or not clean_content:
        return False
    if parsed.confidence == "low" or parsed.category == "unclassified":
        return True
    combined_output = f"{parsed.short_title} {parsed.summary}"
    return bool(UNKNOWN_TERM_PATTERN.search(combined_output))


def _search_duckduckgo(query: str, max_results: int = MAX_SEARCH_RESULTS) -> str:
    """Run a quick free DuckDuckGo search and return formatted snippets."""
    normalized_query = " ".join(query.split())[:MAX_SEARCH_QUERY_LENGTH]
    if not normalized_query:
        return ""

    try:
        from duckduckgo_search import DDGS
    except ImportError:
        logger.warning(
            "duckduckgo-search is not installed; skipping Step 2 web lookup."
        )
        return ""

    try:
        with DDGS() as ddgs:
            raw_results = list(ddgs.text(normalized_query, max_results=max_results))
    except Exception as exc:
        logger.warning(
            "DuckDuckGo search failed for %r (%s); keeping initial classification.",
            normalized_query,
            exc,
        )
        return ""

    lines: list[str] = []
    for item in raw_results[:max_results]:
        if not isinstance(item, dict):
            continue
        title = " ".join(str(item.get("title") or "").split())
        snippet = " ".join(str(item.get("body") or "").split())
        href = str(item.get("href") or "").strip()
        if not title and not snippet:
            continue
        if len(snippet) > 300:
            snippet = snippet[:297].rstrip() + "..."
        entry = f"{len(lines) + 1}. {title}" if title else f"{len(lines) + 1}."
        if snippet:
            entry = f"{entry} — {snippet}" if title else f"{entry} {snippet}"
        if href:
            entry = f"{entry} ({href})"
        lines.append(entry)

    return "\n".join(lines)


def _extract_json_object(raw_text: str) -> GeminiClassification:
    """Safely extract and validate a GeminiClassification JSON object from text."""
    text = raw_text.strip()
    if not text:
        raise ValueError("Empty response from Gemini.")

    # 1. Direct JSON validation.
    try:
        return GeminiClassification.model_validate_json(text)
    except ValidationError:
        pass

    # 2. Markdown code block extraction (e.g., ```json { ... } ```).
    for match in re.finditer(
        r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE
    ):
        try:
            return GeminiClassification.model_validate_json(match.group(1))
        except ValidationError:
            continue

    # 3. Scan for any embedded JSON object matching the schema.
    decoder = json.JSONDecoder()
    last_error: Exception | None = None
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError as exc:
            last_error = exc
            continue
        if isinstance(obj, dict):
            try:
                return GeminiClassification.model_validate(obj)
            except ValidationError as exc:
                last_error = exc

    if last_error is not None:
        raise ValueError(
            f"Could not validate JSON from Gemini response: {last_error}"
        ) from last_error
    raise ValueError("No valid JSON object found in Gemini response.")


def _parse_classification_response(response: Any) -> GeminiClassification:
    """Parse GeminiClassification from `response.parsed` or safely from `response.text`."""
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, GeminiClassification):
        return parsed
    if isinstance(parsed, dict):
        return GeminiClassification.model_validate(parsed)

    raw_text = getattr(response, "text", None) or ""
    return _extract_json_object(raw_text)


def _generate_classification(
    client: genai.Client,
    model_name: str,
    contents: list[Any],
) -> GeminiClassification:
    """Call Gemini without built-in tools using strict JSON schema output."""
    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=GeminiClassification,
            temperature=0.1,
        ),
    )
    return _parse_classification_response(response)


def _apply_layer2_gemini(text: str, image_path: Path | None) -> dict[str, Any]:
    """Layer 2: classification via `gemini-3.5-flash-lite` (with Step 2 DDG for text)."""
    client = _get_gemini_client()
    if client is None:
        return _apply_layer3_fallback(
            text, has_image=image_path is not None, reason="API key not configured"
        )

    clean_content = text.strip()
    has_image = image_path is not None
    contents: list[Any] = []

    if clean_content:
        contents.append(f"User text (may be English or Spanish):\n{clean_content}")
    elif has_image:
        contents.append(
            "The user sent this image without any caption. "
            "Briefly describe what it shows in English in short_title and summary, "
            "and assign confidence 'low' so the user can confirm the category."
        )

    if image_path is not None:
        if not image_path.is_file():
            logger.error("Provided image path does not exist: %s", image_path)
            return _apply_layer3_fallback(
                clean_content, has_image=True, reason="image file not found"
            )
        mime_type = _detect_image_mime_type(image_path)
        image_bytes = image_path.read_bytes()
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))

    model_name = (
        os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    )

    try:
        # Step 1: plain Gemini call with structured JSON output (no Google Search tool).
        parsed = _generate_classification(client, model_name, contents)
    except Exception as exc:
        if _is_rate_limit_error(exc):
            logger.warning(
                "Gemini rate limit (429) on %s; skipping retries and using Layer 3 fallback.",
                model_name,
            )
            return _apply_layer3_fallback(
                clean_content,
                has_image=has_image,
                reason="rate limit reached (429)",
            )
        logger.exception("Gemini classification failed (%s): %s", model_name, exc)
        return _apply_layer3_fallback(
            clean_content,
            has_image=has_image,
            reason="temporary API error",
        )

    # Step 2 (text-only): if low confidence or unfamiliar term, look it up on DuckDuckGo
    # and make one second Gemini call with the real-world snippets.
    if _needs_web_search(parsed, clean_content, has_image=has_image):
        search_context = _search_duckduckgo(clean_content, max_results=MAX_SEARCH_RESULTS)
        if search_context:
            enriched_contents = [
                (
                    f"User text (may be English or Spanish):\n{clean_content}\n\n"
                    "Web search results (DuckDuckGo snippets) for context:\n"
                    f"{search_context}\n\n"
                    "Classify the user text using the real-world context from these search results. "
                    "If the search results clearly identify the term (e.g., an artist, song, album, "
                    "product, brand, movie, or concept), assign the appropriate category with "
                    "confidence 'high' and write an accurate short_title and summary in English. "
                    "If the user text is still a generic/ambiguous word without clear intent "
                    "(for example: 'screws', 'call', 'water', 'tornillos', 'llamar', 'agua') "
                    "or the results do not resolve the ambiguity, keep category='unclassified' "
                    "and confidence='low'."
                )
            ]
            try:
                parsed = _generate_classification(client, model_name, enriched_contents)
            except Exception as exc:
                if _is_rate_limit_error(exc):
                    logger.warning(
                        "Gemini rate limit (429) during Step 2 on %s; "
                        "skipping retries and keeping Step 1 classification.",
                        model_name,
                    )
                else:
                    logger.warning(
                        "Gemini Step 2 classification failed on %s (%s); "
                        "keeping Step 1 classification.",
                        model_name,
                        exc,
                    )

    category = parsed.category
    confidence = parsed.confidence
    short_title = parsed.short_title.strip() or _make_short_title(clean_content)
    summary = parsed.summary.strip() or "No summary available."

    # Safety consistency: unclassified entries always request confirmation.
    if category == "unclassified":
        confidence = "low"

    # Captionless images keep Gemini's description but require manual category confirmation.
    if has_image and not clean_content:
        category = "unclassified"
        confidence = "low"

    return {
        "category": category,
        "short_title": short_title,
        "summary": summary,
        "confidence": confidence,
        "clean_content": clean_content,
        "layer": 2,
    }


def classify_item(
    text: str = "",
    image_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run the 3-layer classification pipeline.

    Returns a dictionary containing:
    - `category`: `music`, `todo`, `shopping`, `general`, or `unclassified`
    - `short_title`: brief descriptive title in English
    - `summary`: concise summary in English
    - `confidence`: `high` or `low`
    - `clean_content`: original text without a Layer 1 hashtag prefix (if matched)
    - `layer`: pipeline layer that handled the item (1, 2, or 3)
    """
    safe_text = text or ""
    resolved_image = Path(image_path) if image_path else None

    # Layer 1: deterministic rules and explicit English hashtags.
    layer1_result = _apply_layer1_rules(safe_text)
    if layer1_result is not None:
        return layer1_result

    # Skip AI if neither text nor image was provided.
    if not safe_text.strip() and resolved_image is None:
        return _apply_layer3_fallback("", has_image=False, reason="empty content")

    # Layer 2 (with internal Layer 3 fallback on errors or invalid output).
    return _apply_layer2_gemini(safe_text, resolved_image)
