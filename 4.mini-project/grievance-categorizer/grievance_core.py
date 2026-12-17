"""Core logic for the Public Grievance Categorizer.

This module has NO Streamlit code so it can be tested on its own.

Rules from the assignment that live here:
* all counts / ageing / filters are computed with pandas (never by the LLM)
* names and phone numbers are removed BEFORE any text is sent to the API
* URGENT = Python keyword check OR the AI flag (either one triggers it)
* API errors, empty results and invalid AI output never crash the app
"""
from __future__ import annotations

import io
import json
import re
import time
import warnings
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

try:  # the app shows a friendly message if the package is missing
    import groq
except ImportError:  # pragma: no cover
    groq = None

BASE_DIR = Path(__file__).resolve().parent
PROMPT_DIR = BASE_DIR / "prompts"
SAMPLE_CSV = BASE_DIR / "data" / "grievances.csv"

REQUIRED_COLUMNS = [
    "grievance_id",
    "ward",
    "submitted_on",
    "language",
    "complaint_text",
    "status",
]
CATEGORIES = ["Water", "Roads", "Sanitation", "Electricity", "Others"]
DEPARTMENTS = {
    "Water": "Water Supply & Sewerage Department",
    "Roads": "Roads & Highways Department",
    "Sanitation": "Solid Waste Management & Sanitation Department",
    "Electricity": "Electricity Board (Distribution)",
    "Others": "General Administration / Grievance Cell",
}
DEFAULT_MODEL = "openai/gpt-oss-20b"
FALLBACK_MODELS = ["openai/gpt-oss-120b"]
AGE_LABELS = ["0-7 days", "8-14 days", "15-30 days", "30+ days"]


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
class DataError(Exception):
    """The uploaded CSV is wrong / empty (message is shown to the user)."""


class AIError(Exception):
    """Base class for AI problems."""


class AIConfigError(AIError):
    """Bad / missing API key or permissions - retrying will not help."""


class AIModelError(AIError):
    """The chosen model is not available."""


class AIServiceError(AIError):
    """Network / rate-limit / server problem after retries."""


class AIOutputError(AIError):
    """The AI answered, but not with usable JSON."""


# --------------------------------------------------------------------------
# 1. CSV loading + validation (pandas)
# --------------------------------------------------------------------------
def _read_bytes(source) -> bytes:
    if isinstance(source, (str, Path)):
        try:
            return Path(source).read_bytes()
        except FileNotFoundError:
            raise DataError(f"File not found: {source}")
    if hasattr(source, "getvalue"):
        return source.getvalue()
    if hasattr(source, "read"):
        data = source.read()
        return data.encode("utf-8") if isinstance(data, str) else data
    raise DataError("Unsupported file input.")


def load_and_validate(source) -> tuple[pd.DataFrame, list[str]]:
    """Read a grievance CSV, validate it, return (clean_df, warnings).

    Raises DataError with a clear message for an empty / wrong file.
    """
    notes: list[str] = []
    raw = _read_bytes(source)
    if not raw or not raw.strip():
        raise DataError("The file is empty. Please upload a CSV with grievance data.")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
        notes.append(
            "The file is not UTF-8 encoded, so Tamil/Hindi text may look garbled. "
            "Save the CSV as UTF-8 and upload again."
        )

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError:
        raise DataError("The file has no columns. Please upload a valid grievances CSV.")
    except (pd.errors.ParserError, ValueError) as exc:
        raise DataError("This does not look like a valid CSV file (" + " ".join(str(exc).split()) + ").")

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataError(
            "Wrong file: missing required column(s): "
            + ", ".join(missing)
            + ". Columns found: "
            + (", ".join(df.columns) or "none")
            + ". Required: "
            + ", ".join(REQUIRED_COLUMNS)
            + "."
        )
    if df.empty:
        raise DataError("The file has the right headers but no rows.")

    df = df[REQUIRED_COLUMNS].copy()
    start_rows = len(df)

    # grievance_id
    df["grievance_id"] = df["grievance_id"].str.strip()
    df = df[df["grievance_id"] != ""]
    dup = int(df["grievance_id"].duplicated().sum())
    if dup:
        notes.append(f"{dup} duplicate grievance_id row(s) were removed (first one kept).")
        df = df.drop_duplicates(subset="grievance_id", keep="first")

    # complaint text
    df["complaint_text"] = df["complaint_text"].str.strip()
    blank = int((df["complaint_text"] == "").sum())
    if blank:
        notes.append(f"{blank} row(s) with an empty complaint_text were removed.")
        df = df[df["complaint_text"] != ""]

    # ward -> integer (accepts "5" or "Ward 5")
    ward = pd.to_numeric(df["ward"].str.extract(r"(\d+)")[0], errors="coerce")
    bad_ward = int(ward.isna().sum())
    if bad_ward:
        notes.append(f"{bad_ward} row(s) with an invalid ward number were removed.")
    df = df.assign(ward=ward)[ward.notna()]
    df["ward"] = df["ward"].astype(int)

    # date
    s = df["submitted_on"].str.strip()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dates = pd.to_datetime(s, errors="coerce", format="mixed")
    except (ValueError, TypeError):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dates = pd.to_datetime(s, errors="coerce")
    bad_date = int(dates.isna().sum())
    if bad_date:
        notes.append(f"{bad_date} row(s) with an invalid submitted_on date were removed.")
    df = df.assign(submitted_on=dates)[dates.notna()]

    # language / status
    df["language"] = df["language"].str.strip().str.title().replace("", "Unknown")
    df["status"] = df["status"].str.strip().str.title()
    odd = df.loc[~df["status"].isin(["Open", "Closed"]), "status"]
    if len(odd):
        notes.append(
            f"{len(odd)} row(s) have a status other than Open/Closed "
            f"({', '.join(sorted(set(odd))[:5])}). They are treated as not open."
        )

    df = df.reset_index(drop=True)
    if df.empty:
        raise DataError("No usable rows were left after validation. Check the column values.")
    removed = start_rows - len(df)
    if removed and not notes:
        notes.append(f"{removed} invalid row(s) were removed.")
    return df, notes


# --------------------------------------------------------------------------
# 2. Responsible AI: remove names + phone numbers before any API call
# --------------------------------------------------------------------------
_PHONE_CANDIDATE = re.compile(r"\+?\d[\d\s\-().]{6,}\d")
_PHONE_WITH_LABEL = re.compile(
    r"(?i)\b(?:ph|phone|mob|mobile|call|contact|cell|whatsapp|tel)[a-z]*\.?\s*"
    r"(?:no\.?|number)?\s*[:\-]?\s*\+?\d[\d\s\-]{5,}\d"
)
_DATE_LIKE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}$")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TITLE_NAME = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Shree|Smt|Thiru|Tmt|Sri)\.?\s+"
    r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"
)
_INTRO_NAME = re.compile(
    r"(?i:my name is|myself|i am|name\s*[:\-])\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"
)
_HI_NAME = re.compile(r"मेरा नाम\s+\S+(?:\s+\S+)?\s+है")
_TA_NAME = re.compile(r"(?:என் பெயர்|எனது பெயர்)\s+[^\s,.।]+")
_NAME_STOP = {"Resident", "Ward", "Very", "Sure", "Writing", "Calling", "Complaining",
              "Concerned", "Facing", "Unable", "Not", "Having", "Reporting", "Here", "Ok"}


def _phone_sub(match: re.Match) -> str:
    token = match.group(0)
    digits = re.sub(r"\D", "", token)
    if _DATE_LIKE.match(token.strip()):
        return token
    if token.strip().startswith("+"):
        ok = 8 <= len(digits) <= 15
    else:
        ok = 10 <= len(digits) <= 15
    return "[PHONE]" if ok else token


def _intro_sub(match: re.Match) -> str:
    first = match.group(1).split()[0]
    if first in _NAME_STOP:
        return match.group(0)
    return match.group(0).replace(match.group(1), "[NAME]")


def redact_pii(text: str) -> str:
    """Replace phone numbers, e-mails and (pattern-based) names with tags."""
    if not isinstance(text, str):
        return ""
    out = _PHONE_WITH_LABEL.sub(lambda m: re.sub(r"\+?\d[\d\s\-]{5,}\d", "[PHONE]", m.group(0)), text)
    out = _EMAIL.sub("[EMAIL]", out)
    out = _PHONE_CANDIDATE.sub(_phone_sub, out)
    out = _TITLE_NAME.sub("[NAME]", out)
    out = _INTRO_NAME.sub(_intro_sub, out)
    out = _HI_NAME.sub("मेरा नाम [NAME] है", out)
    out = _TA_NAME.sub(lambda m: m.group(0).split()[0] + " " + m.group(0).split()[1] + " [NAME]", out)
    return out


# --------------------------------------------------------------------------
# 3. URGENT keyword check (Python side of the critical AI rule)
# --------------------------------------------------------------------------
_URGENT_REGEX = [
    r"\blive\s+wires?\b",
    r"\b(?:fallen|snapped|broken|hanging|dangling|exposed|naked|loose|sparking)\s+"
    r"(?:electric(?:al)?\s+|power\s+|overhead\s+|high[- ]?tension\s+)?wires?\b",
    r"\b(?:wires?|cables?|power\s+lines?|electric\s+lines?)\s+(?:has\s+|have\s+|is\s+|are\s+)?"
    r"(?:fallen|snapped|broken|hanging|dangling|lying|came\s+down)\b",
    r"\belectric(?:al)?\s+shocks?\b",
    r"\belectrocut\w*",
    r"\bshort[- ]?circuit\w*",
    r"\bsparking\b",
    r"\btransformer\s+(?:blast|explo\w*|fire|caught\s+fire|burst\s+into)",
    r"\b(?:electric|electricity|power|transformer|ht|tension)\s+poles?\s+(?:is\s+|are\s+|has\s+|have\s+)?"
    r"(?:leaning|tilted|bent|fallen|broken|collapsed|about\s+to\s+fall)",
    r"\b(?:open|uncovered|missing|broken)\s+(?:\w+\s+){0,2}manholes?\b",
    r"\bmanholes?\b[^.\n]{0,40}\b(?:open|uncovered|missing|without|broken|no\s+cover|no\s+lid)\b",
    r"\bwithout\s+(?:a\s+|any\s+)?(?:cover|lid)\b",
    r"\b(?:open|uncovered)\s+(?:borewell|bore\s+well|pit|well|sump|trench)\b",
    r"\bgas\s+leak\w*",
    r"\bleaking\s+(?:lpg|gas)\b",
    r"\b(?:caught|catching)\s+fire\b",
    r"\bon\s+fire\b",
    r"\bfire\s+(?:broke\s+out|accident|outbreak)\b",
    r"\bcollaps(?:e|ed|es|ing)\b",
    r"\babout\s+to\s+(?:fall|collapse)\b",
    r"\b(?:may|might|will)\s+(?:fall|collapse)\b[^.\n]{0,25}\b(?:any|at\s+any)\s+(?:moment|time|minute)\b",
    r"\b(?:danger|risk|threat)\s+(?:to|of)\s+(?:human\s+)?(?:life|lives|death)\b",
    r"\bdanger(?:ous)?\s+to\s+(?:life|lives)\b",
    r"\blife[- ]?threatening\b",
    r"\bfatal\b",
    r"\b(?:died|killed)\b",
    r"\bdrown(?:ed|ing|s)?\b",
    r"\bsinkhole\b",
    r"\bshock\s+(?:adikk\w*|adichu\w*)\b",
]
_URGENT_PLAIN = [
    # Tamil
    "உயிருக்கு ஆபத்து", "உயிருக்கு அச்சுறுத்தல்", "உயிர் ஆபத்து",
    "மின்கம்பி அறுந்து", "மின் கம்பி அறுந்து", "மின்கம்பி அறுந்த", "மின்கம்பி தொங்க",
    "மின்சாரம் தாக்கி", "மின் அதிர்ச்சி", "மூடி இல்லாத", "மூடியில்லாத",
    "திறந்த பாதாள", "திறந்த மேன்ஹோல்", "எரிவாயு கசிவு", "கேஸ் கசிவு",
    "தீ விபத்து", "தீப்பிடித்", "கட்டிடம் இடிந்து", "இடிந்து விழ",
    "மின்கம்பம் சாய்ந்து", "மின்கம்பம் முறிந்து", "மின்மாற்றி வெடித்து", "விழும் நிலையில்",
    # Hindi
    "जान को खतरा", "जान का खतरा", "जानलेवा", "जान जोखिम", "जीवन को खतरा",
    "बिजली का तार टूट", "बिजली का तार गिर", "बिजली के तार टूट", "बिजली के तार गिर",
    "खुला मैनहोल", "खुले मैनहोल", "मैनहोल खुला", "मैनहोल का ढक्कन", "बिना ढक्कन",
    "खुला बोरवेल", "करंट", "गैस लीक", "गैस रिसाव", "आग लग", "इमारत गिर",
    "मकान गिर", "दीवार गिर", "गिरने का खतरा", "डूब", "ट्रांसफॉर्मर में आग",
    "ट्रांसफार्मर फट", "खंभा गिर", "खंभा झुक",
]
_URGENT_COMPILED = [re.compile(p, re.IGNORECASE) for p in _URGENT_REGEX]


def find_urgent_keywords(text: str) -> list[str]:
    """Return the danger-to-life phrases found in the text (empty list = none)."""
    if not isinstance(text, str) or not text.strip():
        return []
    hits: list[str] = []
    for rx in _URGENT_COMPILED:
        m = rx.search(text)
        if m:
            hits.append(m.group(0).strip())
    for phrase in _URGENT_PLAIN:
        if phrase in text:
            hits.append(phrase)
    seen, unique = set(), []
    for h in hits:
        if h.lower() not in seen:
            seen.add(h.lower())
            unique.append(h)
    return unique


# --------------------------------------------------------------------------
# 4. Offline keyword classifier (only used when the AI is unavailable / invalid)
# --------------------------------------------------------------------------
_CATEGORY_KEYWORDS = {
    "Water": ["water", "tap", "pipeline", "pipe", "borewell", "tanker", "paani", "thanni",
              "தண்ணீர்", "குடிநீர்", "குழாய்", "பானி", "पानी", "नल", "पाइपलाइन", "टैंकर"],
    "Roads": ["road", "pothole", "potholes", "footpath", "pavement", "speed breaker", "bridge",
              "gravel", "சாலை", "குழி", "நடைபாதை", "வேகத்தடை", "सड़क", "गड्ढ", "फुटपाथ", "रोड", "स्पीड ब्रेकर"],
    "Sanitation": ["garbage", "waste", "trash", "dustbin", "drain", "sewage", "sewer", "toilet",
                   "mosquito", "mosquitoes", "fogging", "kuppai", "kachra", "stench",
                   "குப்பை", "கழிவுநீர்", "கால்வாய்", "கழிப்பறை", "கொசு",
                   "कूड़ा", "कचरा", "नाली", "शौचालय", "मच्छर", "सफाई", "गंदगी", "सीवर", "कूड़ेदान"],
    "Electricity": ["street light", "streetlight", "power cut", "power supply", "electricity",
                    "transformer", "voltage", "meter", "wire", "current", "light",
                    "மின்", "விளக்கு", "மின்வெட்டு", "மின்மாற்றி",
                    "बिजली", "स्ट्रीट लाइट", "ट्रांसफॉर्मर", "लाइट", "मीटर"],
}


def _kw_regex(words: list[str]) -> re.Pattern:
    parts = []
    for w in words:
        parts.append(r"\b" + re.escape(w) + r"s?\b" if w.isascii() else re.escape(w))
    return re.compile("|".join(parts), re.IGNORECASE)


_CATEGORY_REGEX = {cat: _kw_regex(words) for cat, words in _CATEGORY_KEYWORDS.items()}


def fallback_category(text: str) -> str:
    """Very simple multilingual keyword classifier (backup only)."""
    scores = {cat: len(rx.findall(text or "")) for cat, rx in _CATEGORY_REGEX.items()}
    best = max(scores, key=lambda c: scores[c])
    return best if scores[best] > 0 else "Others"


# --------------------------------------------------------------------------
# 5. Prompts
# --------------------------------------------------------------------------
def list_prompt_versions() -> list[str]:
    versions = sorted(p.stem.replace("classify_", "") for p in PROMPT_DIR.glob("classify_v*.txt"))
    return versions or ["v2"]


def load_prompt(name: str) -> str:
    path = PROMPT_DIR / f"{name}.txt"
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        raise AIConfigError(f"Prompt file missing: prompts/{name}.txt")


# --------------------------------------------------------------------------
# 6. Groq client wrapper (retries, model fallback, clear errors)
# --------------------------------------------------------------------------
def make_client(api_key: str):
    if groq is None:
        raise AIConfigError("The 'groq' package is not installed. Run: pip install -r requirements.txt")
    return groq.Groq(api_key=api_key, timeout=60.0, max_retries=1)


def parse_json_loose(content: str):
    """Parse model output as JSON, tolerating ```json fences and extra text."""
    if not isinstance(content, str) or not content.strip():
        raise AIOutputError("The AI returned an empty answer.")
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    raise AIOutputError("The AI answer was not valid JSON.")


def _exc_names(exc: Exception) -> set[str]:
    return {c.__name__ for c in type(exc).__mro__}


class LLMRunner:
    """Calls Groq with retries, rate-limit back-off and model fallback."""

    def __init__(self, client, model: str, fallback_models: Optional[list[str]] = None,
                 max_retries: int = 4, sleep: Callable[[float], None] = time.sleep):
        self.client = client
        self.models = [model] + [m for m in (fallback_models or FALLBACK_MODELS) if m != model]
        self.idx = 0
        self.max_retries = max_retries
        self.sleep = sleep
        self.disabled = False
        self.service_failures = 0
        self.notes: list[str] = []

    @property
    def model(self) -> str:
        return self.models[self.idx]

    def chat(self, system: str, user: str, json_mode: bool = True, max_tokens: int = 3000) -> str:
        while True:
            try:
                return self._call(system, user, json_mode, max_tokens)
            except AIModelError as exc:
                if self.idx + 1 < len(self.models):
                    self.notes.append(
                        f"Model '{self.model}' is not available; switched to '{self.models[self.idx + 1]}'."
                    )
                    self.idx += 1
                    continue
                raise AIConfigError(
                    f"No working Groq model found ({exc}). Set GROQ_MODEL to a current model "
                    "name from https://console.groq.com/docs/models"
                )

    def _call(self, system: str, user: str, json_mode: bool, max_tokens: int) -> str:
        last_msg = ""
        for attempt in range(self.max_retries):
            try:
                kwargs = dict(
                    model=self.model,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                    temperature=0,
                    max_tokens=max_tokens,
                )
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = self.client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content if getattr(resp, "choices", None) else None
                if not content or not str(content).strip():
                    raise AIOutputError("The AI returned an empty answer.")
                self.service_failures = 0
                return content
            except AIError:
                raise
            except Exception as exc:  # noqa: BLE001 - mapped to friendly errors below
                names = _exc_names(exc)
                msg = str(exc)
                low = msg.lower()
                last_msg = msg
                if names & {"AuthenticationError", "PermissionDeniedError"}:
                    raise AIConfigError(
                        "Groq rejected the API key (invalid or no permission). "
                        "Check GROQ_API_KEY in .env or Streamlit secrets."
                    )
                if "NotFoundError" in names or (
                    "BadRequestError" in names
                    and "model" in low
                    and any(w in low for w in ("decommission", "not found", "does not exist",
                                               "no longer supported", "not supported"))
                ):
                    raise AIModelError(msg[:200])
                if "BadRequestError" in names:
                    raise AIOutputError(f"The AI could not produce valid JSON ({msg[:120]}).")
                if "RateLimitError" in names:
                    wait = min(45.0, 6.0 * (2 ** attempt))
                    try:
                        ra = exc.response.headers.get("retry-after")  # type: ignore[attr-defined]
                        if ra:
                            wait = min(45.0, max(1.0, float(ra)))
                    except Exception:  # noqa: BLE001
                        pass
                    self.sleep(wait)
                    continue
                if names & {"APIConnectionError", "APITimeoutError", "InternalServerError"}:
                    self.sleep(2.0 * (attempt + 1))
                    continue
                status = getattr(exc, "status_code", None)
                if isinstance(status, int) and status >= 500:
                    self.sleep(2.0 * (attempt + 1))
                    continue
                raise AIServiceError(f"Groq API error: {msg[:200]}")
        raise AIServiceError(
            "Groq is busy or unreachable (rate limit / network). Wait a minute and try again, "
            "or choose 'openai/gpt-oss-20b' in the sidebar. "
            f"Last message: {last_msg[:120]}"
        )

    def classify_items(self, system: str, items: list[dict]) -> dict[int, dict]:
        user = json.dumps({"complaints": items}, ensure_ascii=False)
        last: Exception = AIOutputError("No answer.")
        for _ in range(2):
            try:
                content = self.chat(system, user, json_mode=True, max_tokens=3000)
                data = parse_json_loose(content)
            except AIOutputError as exc:
                last = exc
                continue
            results = data.get("results") if isinstance(data, dict) else data
            if not isinstance(results, list):
                last = AIOutputError("The AI answer did not contain a 'results' list.")
                continue
            out: dict[int, dict] = {}
            for it in results:
                if not isinstance(it, dict):
                    continue
                try:
                    out[int(it.get("n"))] = it
                except (TypeError, ValueError):
                    continue
            if out:
                return out
            last = AIOutputError("The AI returned no usable results.")
        raise last


# --------------------------------------------------------------------------
# 7. Classification pipeline
# --------------------------------------------------------------------------
_CAT_ALIASES = {
    "water": "Water", "water supply": "Water", "drinking water": "Water",
    "road": "Roads", "roads": "Roads", "road & transport": "Roads",
    "sanitation": "Sanitation", "garbage": "Sanitation", "waste": "Sanitation",
    "solid waste": "Sanitation", "drainage": "Sanitation", "sewage": "Sanitation",
    "electricity": "Electricity", "electric": "Electricity", "power": "Electricity",
    "street light": "Electricity", "streetlight": "Electricity",
    "others": "Others", "other": "Others", "misc": "Others", "general": "Others",
}


def normalize_category(value) -> Optional[str]:
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if v in _CAT_ALIASES:
        return _CAT_ALIASES[v]
    for c in CATEGORIES:
        if v == c.lower():
            return c
    return None


def to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "y", "1", "urgent"}
    return False


def _short(text: str, n: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def build_result_row(rec: dict, redacted: str, ai: Optional[dict]) -> dict:
    """Combine the AI answer with the Python rules for one complaint."""
    original = rec["complaint_text"]
    keyword_hits = find_urgent_keywords(original)
    urgent_kw = bool(keyword_hits)

    category = secondary = None
    urgent_ai = False
    summary = ""
    status = "Fallback (keywords)"

    if ai:
        urgent_ai = to_bool(ai.get("urgent"))
        category = normalize_category(ai.get("category"))
        secondary = normalize_category(ai.get("secondary_category")) if ai.get("secondary_category") else None
        s = ai.get("english_summary")
        summary = s.strip() if isinstance(s, str) else ""
        status = "AI" if category else "Fallback (invalid AI output)"
    if category is None:
        category = fallback_category(original)
    if secondary == category:
        secondary = None
    if not summary:
        is_english = str(rec.get("language", "")).strip().lower() == "english"
        summary = _short(redacted) if is_english else "(Translation unavailable - AI not used for this row)"

    urgent = urgent_ai or urgent_kw
    return {
        "grievance_id": rec["grievance_id"],
        "category": category,
        "secondary_category": secondary or "",
        "department": DEPARTMENTS[category],
        "also_route_to": DEPARTMENTS[secondary] if secondary else "",
        "urgent": urgent,
        "priority": "🚨 URGENT" if urgent else "Normal",
        "urgent_ai": urgent_ai,
        "urgent_keyword": urgent_kw,
        "keyword_hits": "; ".join(keyword_hits),
        "english_summary": _short(summary, 220),
        "complaint_text_redacted": redacted,
        "ai_status": status,
    }


def classify_dataframe(df: pd.DataFrame, runner: Optional[LLMRunner], system_prompt: str,
                       batch_size: int = 10,
                       progress_cb: Optional[Callable[[float, str], None]] = None
                       ) -> tuple[pd.DataFrame, list[str]]:
    """Classify every row. Returns (results_df, error_messages). Never raises for API problems."""
    records = df[["grievance_id", "language", "complaint_text"]].to_dict("records")
    rows: list[dict] = []
    errors: list[str] = []
    total = len(records)
    batch_size = max(1, int(batch_size))
    consecutive_failures = 0

    for start in range(0, total, batch_size):
        chunk = records[start:start + batch_size]
        redacted = [redact_pii(r["complaint_text"]) for r in chunk]
        ai_map: dict[int, dict] = {}
        if runner is not None and not runner.disabled:
            items = [{"n": i + 1, "language": r["language"], "text": redacted[i]}
                     for i, r in enumerate(chunk)]
            try:
                ai_map = runner.classify_items(system_prompt, items)
            except AIConfigError as exc:
                errors.append(str(exc))
                runner.disabled = True
            except AIError as exc:
                errors.append(str(exc))
                consecutive_failures += 1
                if consecutive_failures >= 2:
                    runner.disabled = True
                    errors.append("Stopped calling the AI after repeated failures; "
                                  "remaining rows use the offline keyword fallback.")
            else:
                consecutive_failures = 0
        for i, r in enumerate(chunk):
            rows.append(build_result_row(r, redacted[i], ai_map.get(i + 1)))
        if progress_cb:
            progress_cb(min(1.0, (start + len(chunk)) / total),
                        f"Classified {min(total, start + len(chunk))} of {total} complaints")

    if runner is not None:
        errors = list(runner.notes) + errors
    unique_errors = list(dict.fromkeys(errors))
    return pd.DataFrame(rows), unique_errors


# --------------------------------------------------------------------------
# 8. pandas analytics (counts, heatmap, ageing, weekly hotspots)
# --------------------------------------------------------------------------
def add_age_days(df: pd.DataFrame, as_of) -> pd.DataFrame:
    out = df.copy()
    as_of = pd.Timestamp(as_of).normalize()
    out["age_days"] = (as_of - out["submitted_on"].dt.normalize()).dt.days.clip(lower=0)
    return out


def ward_category_matrix(df: pd.DataFrame) -> pd.DataFrame:
    m = pd.crosstab(df["ward"], df["category"])
    m = m.reindex(columns=CATEGORIES, fill_value=0).sort_index()
    return m


def ageing_table(df_with_age: pd.DataFrame) -> pd.DataFrame:
    """Open-case ageing per ward (expects an age_days column)."""
    open_df = df_with_age[df_with_age["status"] == "Open"].copy()
    if open_df.empty:
        return pd.DataFrame()
    open_df["bucket"] = pd.cut(open_df["age_days"], bins=[-1, 7, 14, 30, 10**6],
                               labels=AGE_LABELS)
    t = pd.crosstab(open_df["ward"], open_df["bucket"]).reindex(columns=AGE_LABELS, fill_value=0)
    t["Open total"] = t.sum(axis=1)
    g = open_df.groupby("ward")["age_days"]
    t["Avg age (days)"] = g.mean().round(1)
    t["Oldest (days)"] = g.max().astype(int)
    return t.sort_values(["Open total", "Oldest (days)"], ascending=False)


def weekly_stats(df: pd.DataFrame, as_of) -> Optional[dict]:
    """All numbers for the weekly hotspot report, computed with pandas.

    df needs: ward, category, status, submitted_on, urgent, english_summary.
    The 'week' is the 7 days ending on the latest complaint date in the data.
    """
    if df.empty or "category" not in df.columns:
        return None
    d = add_age_days(df, as_of)
    d["day"] = d["submitted_on"].dt.normalize()
    end = d["day"].max()
    start = end - pd.Timedelta(days=6)
    prev_start = start - pd.Timedelta(days=7)
    cur = d[(d["day"] >= start) & (d["day"] <= end)]
    prev = d[(d["day"] >= prev_start) & (d["day"] < start)]
    open_all = d[d["status"] == "Open"]

    key = ["ward", "category"]
    hot = cur.groupby(key).agg(
        this_week=("grievance_id", "count"),
        urgent=("urgent", "sum"),
        open_cases=("status", lambda s: int((s == "Open").sum())),
    ).reset_index()
    prev_c = prev.groupby(key).size().rename("last_week").reset_index()
    age = open_all.groupby(key)["age_days"].mean().round(1).rename("avg_open_age_days").reset_index()
    hot = hot.merge(prev_c, on=key, how="left").merge(age, on=key, how="left")
    hot["last_week"] = hot["last_week"].fillna(0).astype(int)
    hot["avg_open_age_days"] = hot["avg_open_age_days"].fillna(0.0)
    hot["urgent"] = hot["urgent"].astype(int)
    hot["change_vs_last_week"] = hot["this_week"] - hot["last_week"]
    hot = hot.sort_values(["this_week", "urgent", "open_cases"], ascending=False).head(5).reset_index(drop=True)

    cat_cur = cur.groupby("category").size().reindex(CATEGORIES, fill_value=0)
    cat_prev = prev.groupby("category").size().reindex(CATEGORIES, fill_value=0)
    cats = pd.DataFrame({"category": CATEGORIES, "this_week": cat_cur.values,
                         "last_week": cat_prev.values})
    cats["change"] = cats["this_week"] - cats["last_week"]

    wards = (cur.groupby("ward").agg(this_week=("grievance_id", "count"), urgent=("urgent", "sum"))
             .reset_index().sort_values(["this_week", "urgent"], ascending=False).head(3))
    wards["urgent"] = wards["urgent"].astype(int)

    urg = cur[cur["urgent"]].sort_values("submitted_on", ascending=False).head(10)
    urgent_df = urg[["grievance_id", "ward", "category", "status", "english_summary"]].reset_index(drop=True)

    return {
        "window_start": start.date().isoformat(),
        "window_end": end.date().isoformat(),
        "as_of": pd.Timestamp(as_of).date().isoformat(),
        "totals": {
            "complaints_this_week": int(len(cur)),
            "complaints_last_week": int(len(prev)),
            "urgent_this_week": int(cur["urgent"].sum()),
            "open_cases_all_time": int(len(open_all)),
            "open_older_than_30_days": int((open_all["age_days"] > 30).sum()),
        },
        "hotspots": hot,
        "categories": cats,
        "top_wards": wards.reset_index(drop=True),
        "urgent_cases": urgent_df,
    }


def _records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", force_ascii=False))


def stats_payload(stats: dict) -> str:
    """Compact JSON of the pandas-computed numbers (this is all the LLM sees)."""
    payload = {
        "week": f"{stats['window_start']} to {stats['window_end']}",
        "totals": stats["totals"],
        "top_hotspots_ward_x_category": _records(stats["hotspots"]),
        "category_counts": _records(stats["categories"]),
        "busiest_wards": _records(stats["top_wards"]),
        "urgent_cases": _records(stats["urgent_cases"]),
        "department_for_category": DEPARTMENTS,
    }
    return json.dumps(payload, ensure_ascii=False)


def md_table(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "_None_"
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |",
             "| " + " | ".join("---" for _ in cols) + " |"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(v).replace("|", "/").replace("\n", " ") for v in r) + " |")
    return "\n".join(lines)


def fallback_narrative(stats: dict) -> str:
    t = stats["totals"]
    lines = [
        "## Summary",
        f"{t['complaints_this_week']} complaints were received this week "
        f"(last week: {t['complaints_last_week']}); {t['urgent_this_week']} were marked URGENT. "
        f"{t['open_cases_all_time']} cases are still open, {t['open_older_than_30_days']} of them older than 30 days.",
        "",
        "## Top hotspots",
    ]
    for r in _records(stats["hotspots"]):
        lines.append(f"- Ward {r['ward']} - {r['category']}: {r['this_week']} this week "
                     f"({r['change_vs_last_week']:+d} vs last week), {r['urgent']} urgent. "
                     f"Route to: {DEPARTMENTS.get(r['category'], '')}.")
    lines.append("")
    lines.append("_(This narrative was generated by Python because the AI report was not available.)_")
    return "\n".join(lines)


def assemble_report(narrative: str, stats: dict, source_note: str) -> str:
    t = stats["totals"]
    totals = pd.DataFrame([{
        "This week": t["complaints_this_week"], "Last week": t["complaints_last_week"],
        "Urgent this week": t["urgent_this_week"], "Open (all)": t["open_cases_all_time"],
        "Open > 30 days": t["open_older_than_30_days"],
    }])
    hot = stats["hotspots"].rename(columns={
        "ward": "Ward", "category": "Category", "this_week": "This week", "last_week": "Last week",
        "urgent": "Urgent", "open_cases": "Open", "avg_open_age_days": "Avg open age (d)",
        "change_vs_last_week": "Change"})
    cats = stats["categories"].rename(columns={
        "category": "Category", "this_week": "This week", "last_week": "Last week", "change": "Change"})
    return "\n".join([
        "# Weekly Hotspot Report",
        f"**Week:** {stats['window_start']} to {stats['window_end']}  ",
        f"**Generated:** {stats['as_of']}  ",
        f"**Source:** {source_note}",
        "",
        narrative.strip(),
        "",
        "---",
        "## Key figures (computed with pandas)",
        md_table(totals),
        "",
        "### Top ward x category hotspots",
        md_table(hot),
        "",
        "### Complaints by category",
        md_table(cats),
        "",
        "### Urgent cases this week",
        md_table(stats["urgent_cases"]),
        "",
    ])


def generate_report(runner: Optional[LLMRunner], stats: dict, system_prompt: str) -> tuple[str, str]:
    """Return (markdown_report, message). Falls back to a Python narrative on any AI problem."""
    if runner is None or runner.disabled:
        return assemble_report(fallback_narrative(stats), stats, "Python template (no AI)"), \
            "AI not available - a Python-generated report was created instead."
    try:
        text = runner.chat(system_prompt, stats_payload(stats), json_mode=False, max_tokens=1500)
        if len(text.strip()) < 40:
            raise AIOutputError("The AI report was too short to use.")
        return assemble_report(text, stats, f"AI narrative ({runner.model}) + pandas figures"), ""
    except AIError as exc:
        return assemble_report(fallback_narrative(stats), stats, "Python template (AI failed)"), \
            f"AI report failed ({exc}). A Python-generated report was created instead."
