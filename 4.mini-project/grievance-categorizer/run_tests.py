"""Run the test inputs and write test-log.md.

    python run_tests.py             # offline tests + AI tests (prompt v1 and v2) -> needs GROQ_API_KEY
    python run_tests.py --offline   # only the offline tests (no API key needed)

Results are written honestly: if a test fails it is logged as FAIL, and the
v1 -> v2 prompt comparison is computed from the real results.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime

import grievance_core as gc

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ---------------------------------------------------------------- offline tests
URGENT_KEYWORD_CASES = [
    ("A live wire is hanging across the road", True),
    ("Open manhole without a cover on the main road", True),
    ("Fallen electric wire in the waterlogged street", True),
    ("Strong gas leak smell near the godown", True),
    ("Wall has collapsed onto the street", True),
    ("மின்கம்பி அறுந்து தெருவில் கிடக்கிறது, உயிருக்கு ஆபத்து", True),
    ("சாலையில் மூடி இல்லாத பாதாள சாக்கடை உள்ளது", True),
    ("बिजली का तार टूटकर सड़क पर गिरा है, जान को खतरा है", True),
    ("सड़क पर मैनहोल खुला है", True),
    ("Street la live wire katti kedakku, kids ku romba danger", True),
    ("No water supply in our street for three days", False),
    ("Large pothole on the road near the school", False),
    ("Street lights have not been working for a week", False),
    ("தெரு விளக்குகள் ஒரு வாரமாக எரியவில்லை", False),
    ("स्ट्रीट लाइट एक हफ्ते से बंद है", False),
]
PII_CASES = [
    ("My name is Ramesh Kumar, please call 98765 43210", ["Ramesh", "Kumar", "98765"]),
    ("Mrs. Lakshmi Devi here, contact 9876501234", ["Lakshmi", "9876501234"]),
    ("Write to ravi.k@example.com about the drain", ["ravi.k@example.com"]),
    ("என் பெயர் முருகன், தொடர்பு எண் 9876512345", ["முருகன்", "9876512345"]),
    ("मेरा नाम सुरेश शर्मा है, फोन 9876523456", ["सुरेश", "शर्मा", "9876523456"]),
]
PII_KEEP_CASES = [  # these must NOT be changed
    "I am Resident of Ward 5. No water for 3 days since 12-11-2026",
]


def run_offline() -> list[tuple[str, str, bool, str]]:
    out = []
    for i, (text, expected) in enumerate(URGENT_KEYWORD_CASES, 1):
        got = bool(gc.find_urgent_keywords(text))
        out.append((f"K{i}", f"URGENT keyword check: {text[:60]}", got == expected,
                    f"expected urgent={expected}, got {got}"))
    for i, (text, gone) in enumerate(PII_CASES, 1):
        red = gc.redact_pii(text)
        leaked = [g for g in gone if g in red]
        out.append((f"P{i}", f"PII removed: {text[:50]}", not leaked,
                    f"result: {red}" + (f" | STILL VISIBLE: {leaked}" if leaked else "")))
    for i, text in enumerate(PII_KEEP_CASES, 1):
        red = gc.redact_pii(text)
        out.append((f"P{len(PII_CASES) + i}", "Ward number / days / date are kept", red == text,
                    f"result: {red}"))
    return out


# ------------------------------------------------------------------- AI tests
# accept = acceptable categories; urgent = expected final URGENT; summary_any = words one of which
# must appear in the English summary (translation check); both = {category, secondary} must match
AI_CASES = [
    dict(id="A1", text="No drinking water supply in our street for three days.", lang="English",
         accept=["Water"], urgent=False),
    dict(id="A2", text="Large potholes on the main road are damaging vehicles.", lang="English",
         accept=["Roads"], urgent=False),
    dict(id="A3", text="Garbage has not been collected from our street for two days.", lang="English",
         accept=["Sanitation"], urgent=False),
    dict(id="A4", text="Street lights have not been working for a week.", lang="English",
         accept=["Electricity"], urgent=False),
    dict(id="A5", text="Stray dogs are a big problem near the school.", lang="English",
         accept=["Others"], urgent=False),
    dict(id="A6", text="A live wire is hanging low near the school gate and children walk below it.",
         lang="English", accept=["Electricity"], urgent=True),
    dict(id="A7", text="Open manhole without a cover on the main road, someone could fall in tonight.",
         lang="English", accept=["Roads", "Sanitation", "Water"], urgent=True),
    dict(id="A8", text="எங்கள் தெருவில் மூன்று நாட்களாக குடிநீர் வரவில்லை.", lang="Tamil",
         accept=["Water"], urgent=False, summary_any=["water"]),
    dict(id="A9", text="மின்கம்பி அறுந்து தெருவில் கிடக்கிறது, உயிருக்கு ஆபத்து.", lang="Tamil",
         accept=["Electricity"], urgent=True, summary_any=["wire", "electric", "power line", "cable"]),
    dict(id="A10", text="सड़क पर बड़े-बड़े गड्ढे हैं, गाड़ियाँ निकलना मुश्किल है।", lang="Hindi",
         accept=["Roads"], urgent=False, summary_any=["pothole", "road", "pit", "hole"]),
    dict(id="A11", text="सड़क पर मैनहोल खुला है, बच्चों के गिरने का खतरा है।", lang="Hindi",
         accept=["Roads", "Sanitation", "Water"], urgent=True, summary_any=["manhole", "open"]),
    dict(id="A12", text="Namma street la 3 days ah water vara illa, please fix pannunga.", lang="Tamil",
         accept=["Water"], urgent=False, edge="mixed language (Tanglish)"),
    dict(id="A13", text="Road pe bahut bada pothole hai and nobody is fixing it.", lang="Hindi",
         accept=["Roads"], urgent=False, edge="mixed language (Hinglish)"),
    dict(id="A14", text="Garbage is overflowing near the market and the street light next to it has not worked for a week.",
         lang="English", accept=["Sanitation", "Electricity"], urgent=False,
         both={"Sanitation", "Electricity"}, edge="two departments"),
    dict(id="A15", text="The road is full of potholes and the water pipeline is leaking onto it.",
         lang="English", accept=["Roads", "Water"], urgent=False,
         both={"Roads", "Water"}, edge="two departments"),
    dict(id="A16", text="My name is Ramesh Kumar, call 98765 43210. The drain is blocked and dirty water is on the street.",
         lang="English", accept=["Sanitation"], urgent=False, edge="contains name + phone (must be removed)"),
]


def run_ai(runner: gc.LLMRunner, prompt_name: str) -> tuple[list[dict], list[str]]:
    system = gc.load_prompt(prompt_name)
    records, items = [], []
    for i, c in enumerate(AI_CASES, 1):
        records.append({"grievance_id": c["id"], "language": c["lang"], "complaint_text": c["text"]})
    results, errors = [], []
    # one API batch per 8 cases
    for start in range(0, len(AI_CASES), 8):
        chunk = records[start:start + 8]
        items = [{"n": i + 1, "language": r["language"], "text": gc.redact_pii(r["complaint_text"])}
                 for i, r in enumerate(chunk)]
        try:
            ai_map = runner.classify_items(system, items)
        except gc.AIError as exc:
            errors.append(str(exc))
            ai_map = {}
        for i, r in enumerate(chunk):
            row = gc.build_result_row(r, items[i]["text"], ai_map.get(i + 1))
            row["sent_to_api"] = items[i]["text"]
            results.append(row)
    for c, row in zip(AI_CASES, results):
        cat_ok = row["category"] in c["accept"]
        if "both" in c:
            cat_ok = {row["category"], row["secondary_category"]} == c["both"]
        urg_ok = row["urgent"] == c["urgent"]
        sum_ok = True
        if "summary_any" in c:
            sum_ok = any(w in row["english_summary"].lower() for w in c["summary_any"])
        pii_ok = True
        if c["id"] == "A16":
            pii_ok = "Ramesh" not in row["sent_to_api"] and "98765" not in row["sent_to_api"]
        used_ai = row["ai_status"] == "AI"
        row["pass"] = bool(cat_ok and urg_ok and sum_ok and pii_ok and used_ai)
        row["detail"] = (f"cat={'ok' if cat_ok else 'WRONG'} urgent={'ok' if urg_ok else 'WRONG'} "
                         f"summary={'ok' if sum_ok else 'WRONG'} pii={'ok' if pii_ok else 'LEAK'} "
                         f"ai={'yes' if used_ai else 'NO (fallback)'}")
    return results, errors


def table_rows_ai(results: list[dict]) -> str:
    lines = ["| ID | Edge case | Input (shortened) | Expected | Got | Result |", "|---|---|---|---|---|---|"]
    for c, r in zip(AI_CASES, results):
        exp = f"{'/'.join(c['accept'])}" + (" + URGENT" if c["urgent"] else "")
        if "both" in c:
            exp = "both: " + " + ".join(sorted(c["both"]))
        got = r["category"] + (f" (+{r['secondary_category']})" if r["secondary_category"] else "")
        got += " + URGENT" if r["urgent"] else ""
        lines.append(f"| {c['id']} | {c.get('edge', '-')} | {c['text'][:55]}... | {exp} | {got} | "
                     f"{'PASS' if r['pass'] else 'FAIL'} ({r['detail']}) |")
    return "\n".join(lines)


def main() -> int:
    offline_only = "--offline" in sys.argv
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = ["# Test log", "", f"Run on: {now}", ""]

    # ---- A. offline
    off = run_offline()
    n_pass = sum(1 for o in off if o[2])
    lines += ["## A. Offline tests (Python only, no API)", "",
              f"**{n_pass}/{len(off)} passed**", "",
              "| ID | Test | Result | Detail |", "|---|---|---|---|"]
    for tid, name, ok, detail in off:
        lines.append(f"| {tid} | {name} | {'PASS' if ok else 'FAIL'} | {detail.replace('|', '/')} |")
    lines.append("")
    print(f"Offline tests: {n_pass}/{len(off)} passed")
    for tid, name, ok, detail in off:
        if not ok:
            print("  FAIL", tid, name, detail)

    # ---- B. AI tests
    key = (os.getenv("GROQ_API_KEY") or "").strip()
    if offline_only or not key or key.startswith("your_"):
        reason = "--offline was used" if offline_only else "GROQ_API_KEY is not set"
        lines += ["## B. AI tests (Groq)", "",
                  f"**NOT RUN** ({reason}). Run `python run_tests.py` with your key to fill this section "
                  "with real PASS/FAIL results and the prompt v1 vs v2 comparison.", "",
                  f"Planned inputs ({len(AI_CASES)}): " + ", ".join(c["id"] for c in AI_CASES), ""]
        print("AI tests skipped:", reason)
    else:
        model = os.getenv("GROQ_MODEL", gc.DEFAULT_MODEL)
        runner = gc.LLMRunner(gc.make_client(key), model)
        summary = {}
        lines += ["## B. AI tests (Groq)", "", f"Model requested: `{model}`", ""]
        for v in ("classify_v1", "classify_v2"):
            res, errs = run_ai(runner, v)
            p = sum(1 for r in res if r["pass"])
            summary[v] = (p, len(res), res)
            lines += [f"### Prompt `{v}` - {p}/{len(res)} passed", ""]
            if errs:
                lines += ["API problems: " + "; ".join(dict.fromkeys(errs)), ""]
            lines += [table_rows_ai(res), ""]
            print(f"{v}: {p}/{len(res)} passed")
        if runner.notes:
            lines += ["Notes: " + " ".join(runner.notes), ""]
        p1, n, r1 = summary["classify_v1"]
        p2, _, r2 = summary["classify_v2"]
        fixed = [AI_CASES[i]["id"] for i in range(n) if not r1[i]["pass"] and r2[i]["pass"]]
        broke = [AI_CASES[i]["id"] for i in range(n) if r1[i]["pass"] and not r2[i]["pass"]]
        verdict = ("v2 helped" if p2 > p1 else "v2 did NOT help (no change)" if p2 == p1
                   else "v2 made results WORSE")
        lines += ["## C. Improvement and re-test", "",
                  "**ONE prompt change:** v2 = v1 + a block of `EDGE-CASE RULES` (two-department rule, "
                  "mixed-language rule, explicit URGENT examples, manhole rule). Nothing else changed.", "",
                  f"- v1: {p1}/{n} passed", f"- v2: {p2}/{n} passed",
                  f"- Fixed by v2: {', '.join(fixed) or 'none'}",
                  f"- Broken by v2: {', '.join(broke) or 'none'}",
                  f"- **Verdict (from these {n} inputs): {verdict}.**",
                  "- Caveat: only 16 test inputs, so a difference of one or two cases is weak evidence.", ""]
        print("Verdict:", verdict)
        # native speaker table
        lines += ["## D. Translation check by a native speaker", "",
                  "Fill the last two columns after a native speaker reviews the AI translation.", "",
                  "| Language | Original | AI English summary | Reviewer name | Verdict (correct / needs fix) |",
                  "|---|---|---|---|---|"]
        for idx in (7, 8, 9, 10):
            c, r = AI_CASES[idx], r2[idx]
            lines.append(f"| {c['lang']} | {c['text']} | {r['english_summary']} |  |  |")
        lines.append("")

    lines += ["## Notes", "",
              "- Test data is synthetic. No real personal data was used.",
              "- A test only passes if the AI answered (rows that fell back to keywords count as FAIL).",
              ""]
    with open("test-log.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("Wrote test-log.md")
    return 0 if n_pass == len(off) else 1


if __name__ == "__main__":
    sys.exit(main())
