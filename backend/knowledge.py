"""
knowledge.py — Local retrieval engine for the Healthcare AI Assistant.

Provides a dependency-free, in-memory knowledge base:
  * PDF text extraction & chunking
  * TF-IDF cosine retrieval (no external vector DB required)
  * Extractive answer generation (used when no LLM API key is configured)
  * Curated fallback guides for topics whose PDFs are image-only

When a GEMINI_API_KEY is configured, app.py uses Gemini to generate
answers from the context retrieved by this module instead.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Dict, List, Optional

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "what", "whats", "which", "who", "whom", "whose", "when", "where",
    "why", "how", "can", "could", "should", "would", "do", "does", "did",
    "i", "you", "he", "she", "it", "we", "they", "my", "your", "his",
    "her", "its", "our", "their", "me", "him", "us", "them", "this",
    "that", "these", "those", "am", "is", "are", "was", "were", "have",
    "has", "had", "having", "of", "in", "on", "at", "to", "for", "with",
    "by", "from", "about", "as", "into", "like", "through", "after",
    "over", "between", "out", "against", "during", "without", "before",
    "under", "around", "among", "and", "or", "but", "if", "then",
    "else", "when", "while", "so", "than", "too", "very", "just",
    "not", "no", "yes", "tell", "give", "show", "please", "there",
    "here", "all", "any", "each", "more", "most", "other", "some",
    "such", "only", "own", "same", "also", "get", "got", "make",
    "many", "much", "well", "way", "ways", "know", "need", "needs",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> List[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> List[str]:
    """Split text into overlapping chunks on word boundaries."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            # back off to last space for a clean boundary
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


_REPEATED_LINE_HINT = re.compile(r"^(?:ISBN|doi|https?://|www\.)", re.IGNORECASE)


def strip_page_furniture(text: str) -> str:
    """Remove repeated running headers/footers and isolated page numbers."""
    lines = [ln.strip() for ln in text.split("\n")]
    counts: Counter = Counter()
    for ln in lines:
        norm = re.sub(r"\d+", "#", ln.lower())
        if 8 <= len(norm) <= 90:
            counts[norm] += 1

    pages = max(1, text.count("\f") + 1)
    repeated = {k for k, v in counts.items() if v >= max(3, pages * 0.35)}

    kept: List[str] = []
    for ln in lines:
        if not ln:
            kept.append("")
            continue
        norm = re.sub(r"\d+", "#", ln.lower())
        if norm in repeated:
            continue                      # running header/footer
        if re.fullmatch(r"[\d\s\-\u2013]{1,6}", ln):
            continue                      # bare page number
        if _REPEATED_LINE_HINT.match(ln) and len(ln) < 60:
            continue
        kept.append(ln)
    return "\n".join(kept)


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
    return [p.strip() for p in parts if len(p.strip()) > 25]


def pack_sentences(text: str, per_chunk: int = 2) -> List[str]:
    """Pack whole sentences into chunks — keeps curated guides quotable."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    return [
        " ".join(sentences[i:i + per_chunk])
        for i in range(0, len(sentences), per_chunk)
    ]


# --- sentence quality filtering (drops PDF furniture, citations, headers) ---
_BAD_PATTERNS = re.compile(
    r"(R\d+:|ISBN|doi:|https?://|www\.|©|\(cid:|\bFig(?:ure)?\.?\s*\d|"
    r"\bTable\s*\d|\bBox\s*\d|\bAnnex\s*\d|\bGrade\b|\bWeb annex|"
    r"^\s*\d+\s*$|^\s*[A-Z][A-Z\s\-/]{12,}\s*$)",
    re.IGNORECASE,
)


def _looks_like_prose(sentence: str) -> bool:
    """Heuristic: does this sentence read like normal prose worth quoting?"""
    s = sentence.strip()
    if len(s) < 60 or len(s) > 420:
        return False
    if _BAD_PATTERNS.search(s):
        return False
    # must look like a complete sentence (PDF extraction often severs lines)
    if not re.search(r"[.!?][\"')\]]?$", s):
        return False
    if not s[:1].isupper():
        return False
    # reject OCR garbage such as "l3otti" or "0f"
    if re.search(r"\b(?=[a-z0-9]*[a-z])(?=[a-z0-9]*\d)[a-z0-9]{3,}\b", s):
        return False

    words = s.split()
    if len(words) < 7:
        return False

    alpha_words = [w for w in words if len(re.sub(r"[^A-Za-z]", "", w)) >= 3]
    if len(alpha_words) < 5:
        return False

    letters = sum(ch.isalpha() for ch in s)
    if letters / max(len(s), 1) < 0.62:  # tables / numeric rows / reference lists
        return False

    digits = sum(ch.isdigit() for ch in s)
    if digits / max(len(s), 1) > 0.22:
        return False

    # too many single-letter tokens => broken PDF layout
    short = sum(1 for w in words if len(re.sub(r"[^A-Za-z]", "", w)) == 1)
    if short > 3:
        return False

    # sentence should contain a verb-ish/common function word
    lowered = {w.lower().strip(".,;:()") for w in words}
    if not lowered & {"is", "are", "was", "were", "can", "may", "will", "should",
                      "has", "have", "had", "be", "been", "does", "do", "use",
                      "uses", "used", "include", "includes", "helps", "help",
                      "means", "causes", "cause", "treat", "treats", "reduce",
                      "reduces", "affects", "affect", "leads", "lead", "make",
                      "makes", "need", "needs", "recommend", "recommends",
                      "require", "requires", "considered", "defined", "occur",
                      "occurs", "remains", "remain", "shown", "shows"}:
        return False

    # drop lines that are clearly bibliographic / page furniture
    if re.search(r"\b(?:pp?\.|vol\.|no\.|et al)\b", s, re.IGNORECASE):
        return False

    return True


_CAPS_PREFIX_RE = re.compile(r"^(?:[A-Z][A-Z0-9\-&/,']{1,}\s+){2,}")


def _strip_heading_prefix(sentence: str) -> str:
    """Drop a leading ALL-CAPS heading that got glued to the sentence."""
    match = _CAPS_PREFIX_RE.match(sentence)
    if match:
        rest = sentence[match.end():].strip()
        if len(rest) > 40:
            return rest
    return sentence


def _refs_from_lines(text: str) -> List[str]:
    """Merge wrapped PDF lines into sentence-ish units before splitting."""
    joined: List[str] = []
    for raw in text.split("\n"):
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            joined.append("")
            continue
        if joined and joined[-1] and not re.search(r"[.!?:;]$", joined[-1]):
            prev = joined[-1]
            # only merge when the previous line looks unfinished
            if not re.search(r"^\s*(?:[•\-\u2022]|\d+[.)])", line):
                joined[-1] = f"{prev} {line}"
                continue
        joined.append(line)
    return [j for j in joined if j]


def clean_sentences(text: str) -> List[str]:
    """Return prose-like sentences, de-duplicated, in original order."""
    out: List[str] = []
    seen: set = set()
    for sentence in split_sentences("\n".join(_refs_from_lines(text))):
        s = re.sub(r"\s+", " ", sentence).strip()
        s = _strip_heading_prefix(s)
        if not _looks_like_prose(s):
            continue
        # reject shouty headings and author/citation runs
        letters = [ch for ch in s if ch.isalpha()]
        if letters and sum(ch.isupper() for ch in letters) / len(letters) > 0.45:
            continue
        if len(re.findall(r"\b[A-Z][a-z]{0,3}\b", s)) > 6:
            continue
        key = re.sub(r"[^a-z0-9 ]", "", s.lower())[:90]
        if key in seen:
            continue
        seen.add(key)
        out.append(_clip_sentence(s))
    return out


def _clip_sentence(s: str, limit: int = 280) -> str:
    """Trim overly long merged sentences at a clause boundary."""
    if len(s) <= limit:
        return s
    window = s[:limit]
    cut = max(window.rfind(", "), window.rfind("; "), window.rfind(" — "))
    if cut < 120:
        cut = window.rfind(" ")
    return s[:cut].rstrip(" ,;") + "…"


# ---------------------------------------------------------------------------
# Curated fallback guides (educational content, not medical advice)
# ---------------------------------------------------------------------------
CURATED_GUIDES: List[Dict[str, str]] = [
    {
        "title": "Fever — Causes, Symptoms & When to Worry",
        "filename": "curated-fever-adults",
        "text": (
            "Fever in Adults. A fever is a body temperature of 38°C (100.4°F) or higher. "
            "Common causes include viral infections such as the common cold and flu, bacterial "
            "infections, and other illnesses. Typical symptoms include feeling hot, chills, "
            "sweating, headache, muscle aches, fatigue, and loss of appetite. Most fevers are "
            "the body's natural response to fighting infection and usually settle within a few "
            "days. Seek medical care promptly if the fever is above 39.4°C (103°F), lasts more "
            "than 3 days, or is accompanied by a stiff neck, severe headache, difficulty "
            "breathing, chest pain, confusion, or a rash that does not fade when pressed."
        ),
    },
    {
        "title": "Fever in Children — Home Care & Red Flags",
        "filename": "curated-fever-children",
        "text": (
            "Fever in Children. A fever in a child is usually a sign the body is fighting an "
            "infection. Children may feel hot, be irritable, lose appetite, and sleep more than "
            "usual. Keep the child comfortable, offer plenty of fluids, and dress them lightly. "
            "Sponging with lukewarm water can help comfort. Contact a doctor urgently if a baby "
            "under 3 months has a temperature of 38°C or higher, if a child under 6 months has "
            "a temperature above 39°C, if the fever lasts more than 3 days, or if there are "
            "signs of dehydration such as very few wet nappies, dry mouth, or no tears when "
            "crying. Also seek care for difficulty breathing, unusual sleepiness, a rash, or "
            "if the child cannot be comforted."
        ),
    },
    {
        "title": "When to Seek Medical Care — Red Flag Symptoms",
        "filename": "curated-red-flags",
        "text": (
            "Seek emergency care immediately for chest pain or pressure, severe difficulty "
            "breathing, signs of stroke such as sudden weakness on one side of the body or "
            "slurred speech, severe bleeding, sudden severe headache, confusion or loss of "
            "consciousness, or signs of a severe allergic reaction such as swelling of the "
            "lips or tongue with breathing difficulty. Contact a doctor the same day for "
            "persistent vomiting, severe dehydration, high fever that does not respond to "
            "rest and fluids, unexplained weight loss, or any symptom that is getting worse "
            "instead of better. When in doubt, it is always safer to consult a healthcare "
            "professional."
        ),
    },
    {
        "title": "Diabetes — Symptoms, Diagnosis & Management",
        "filename": "curated-diabetes-guide",
        "text": (
            "Diabetes is a chronic condition in which the body cannot properly regulate blood "
            "glucose because it does not produce enough insulin or cannot use insulin "
            "effectively. The most common early symptoms are increased thirst, frequent "
            "urination, unexplained weight loss, constant tiredness, blurred vision, slow "
            "healing wounds, and tingling in the hands or feet. Type 1 diabetes usually "
            "develops quickly in children and young adults and always requires insulin. Type 2 "
            "diabetes develops slowly and accounts for the large majority of cases; it is "
            "strongly linked to excess body weight, physical inactivity, and family history. "
            "Diagnosis is confirmed with a fasting blood glucose of 7.0 mmol/L or higher, an "
            "HbA1c of 6.5 percent or higher, or an oral glucose tolerance test. Good control "
            "of blood glucose, blood pressure, and cholesterol substantially reduces the risk "
            "of complications such as heart attack, stroke, kidney damage, eye disease, and "
            "foot ulcers. Management combines a balanced diet, regular physical activity, "
            "weight control, and medication when prescribed, together with regular check-ups."
        ),
    },
    {
        "title": "Hypertension — Blood Pressure Levels & Management",
        "filename": "curated-hypertension-guide",
        "text": (
            "Hypertension, or high blood pressure, means blood pressure is persistently too "
            "high. A normal reading is below 120 over 80 mmHg, elevated blood pressure is 120 "
            "to 129 over less than 80, stage 1 hypertension is 130 to 139 over 80 to 89, and "
            "stage 2 hypertension is 140 over 90 mmHg or higher. Most people with hypertension "
            "feel completely well, which is why it is often called the silent killer. "
            "Untreated high blood pressure damages the heart, brain, kidneys, and eyes and is "
            "a leading cause of heart attack, stroke, heart failure, and kidney disease. Risk "
            "factors include older age, family history, excess body weight, a high-salt diet, "
            "physical inactivity, smoking, alcohol use, and diabetes. Treatment usually starts "
            "with lifestyle changes: reducing salt, eating more vegetables and fruit, losing "
            "excess weight, exercising regularly, limiting alcohol, and stopping smoking. "
            "Medication is recommended when blood pressure stays at 140 over 90 mmHg or higher, "
            "or lower if you also have diabetes, kidney disease, or cardiovascular disease."
        ),
    },
    {
        "title": "Healthy Lifestyle — Prevention of Diabetes & Hypertension",
        "filename": "curated-lifestyle-guide",
        "text": (
            "Healthy lifestyle habits reduce the risk of diabetes and hypertension. Eat a "
            "balanced diet rich in vegetables, fruits, whole grains, and legumes, and limit "
            "salt, added sugar, and processed foods. Aim for at least 150 minutes of moderate "
            "physical activity per week, such as brisk walking. Maintain a healthy weight, "
            "avoid tobacco, and limit alcohol. Regular blood pressure and blood sugar checks "
            "help detect problems early, when they are easiest to manage. Good sleep and "
            "stress management also support heart and metabolic health."
        ),
    },
]

GREETINGS = {
    "hi", "hello", "hey", "namaste", "good morning", "good afternoon",
    "good evening", "hii", "hiii", "yo", "hola",
}

HELP_INTENTS = {
    "what can you do", "help", "how do you work", "who are you",
    "what are you", "how to use", "how do i use", "features",
    "what do you do", "about you", "about this app", "about this",
}

THANKS = {"thank", "thanks", "thank you", "thx", "shukriya"}


class KnowledgeBase:
    """In-memory TF-IDF knowledge base over chunked documents."""

    def __init__(self) -> None:
        self.chunks: List[Dict] = []          # {text, source, filename, chunk_index}
        self.documents: Dict[str, Dict] = {}  # filename -> doc meta
        self._df: Counter = Counter()
        self._chunk_tokens: List[Counter] = []
        self._idf: Dict[str, float] = {}
        self._avg_len: float = 0.0

    # -- ingestion ---------------------------------------------------------
    def add_document(self, filename: str, title: str, text: str,
                     pages: Optional[int] = None, size_kb: Optional[float] = None,
                     scanned: bool = False, chunk_size: int = 900,
                     overlap: int = 150, sentences_per_chunk: int = 0) -> int:
        """Add (or replace) a document. Returns number of chunks added.

        `sentences_per_chunk > 0` packs whole sentences instead of using
        fixed-width character windows (used for the curated guides).
        """
        # remove existing chunks for this file
        if filename in self.documents:
            self.chunks = [c for c in self.chunks if c["filename"] != filename]
            self._rebuild_index()

        if sentences_per_chunk:
            chunks = pack_sentences(text, sentences_per_chunk)
        else:
            chunks = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
        for i, chunk in enumerate(chunks):
            self.chunks.append({
                "text": chunk,
                "source": title,
                "filename": filename,
                "chunk_index": i,
            })
        self.documents[filename] = {
            "filename": filename,
            "title": title,
            "pages": pages,
            "size_kb": size_kb,
            "scanned": scanned,
            "chunks": len(chunks),
            "chars": len(text),
        }
        self._rebuild_index()
        return len(chunks)

    def _rebuild_index(self) -> None:
        self._df = Counter()
        self._chunk_tokens = []
        for chunk in self.chunks:
            tokens = Counter(tokenize(chunk["text"]))
            self._chunk_tokens.append(tokens)
            for term in tokens:
                self._df[term] += 1
        lengths = [sum(c.values()) for c in self._chunk_tokens]
        self._avg_len = (sum(lengths) / len(lengths)) if lengths else 0.0
        n = max(len(self.chunks), 1)
        self._idf = {
            term: math.log((n + 1) / (df + 1)) + 1.0
            for term, df in self._df.items()
        }

    # -- retrieval ---------------------------------------------------------
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Return top-k chunks scored with BM25 (length-normalised lexical match)."""
        if not self.chunks:
            return []
        q_tokens = list(tokenize(query))
        if not q_tokens:
            return []
        q_terms = set(q_tokens)
        focus = _focus_terms(query)
        focus = {t for t in focus if t in self._idf} or q_terms

        k1, b = 1.4, 0.72
        avg_len = self._avg_len or 1.0
        scored: List[Dict] = []

        for idx, chunk in enumerate(self.chunks):
            tokens = self._chunk_tokens[idx]
            if not tokens:
                continue
            length = sum(tokens.values())
            score = 0.0
            for term in q_terms:
                tf = tokens.get(term, 0)
                if not tf:
                    continue
                idf = self._idf.get(term, 1.0)
                weight = 2.0 if term in focus else 1.0
                score += weight * idf * (tf * (k1 + 1)) / (
                    tf + k1 * (1 - b + b * length / avg_len)
                )
            if score <= 0:
                continue

            title_terms = set(tokenize(chunk["source"]))
            title_overlap = len(q_terms & title_terms)
            if title_overlap:
                score *= 1.0 + 0.25 * title_overlap

            # On-topic curated guides are authored for Q&A — they should beat
            # dense PDF prose, but only when the query actually mentions them.
            if chunk["filename"].startswith("curated-") and title_overlap:
                score *= 1.5

            scored.append({
                "text": chunk["text"],
                "source": chunk["source"],
                "filename": chunk["filename"],
                "chunk_index": chunk["chunk_index"],
                "raw_score": score,
            })

        if not scored:
            return []
        best = max(item["raw_score"] for item in scored) or 1.0
        for item in scored:
            # normalise to a friendly 0..1 relevance for the UI
            item["score"] = round(item.pop("raw_score") / best, 4)

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    # -- stats -------------------------------------------------------------
    @property
    def chunk_count(self) -> int:
        return len(self.chunks)

    @property
    def document_count(self) -> int:
        return len(self.documents)

    def document_list(self) -> List[Dict]:
        return sorted(self.documents.values(), key=lambda d: d["title"])


# ---------------------------------------------------------------------------
# Extractive answer generation (demo mode — no LLM key required)
# ---------------------------------------------------------------------------
def _is_greeting(message: str) -> bool:
    m = message.strip().lower().rstrip("!?.")
    return m in GREETINGS or any(m.startswith(g + " ") for g in GREETINGS)


def _is_help(message: str) -> bool:
    m = message.strip().lower()
    return any(intent in m for intent in HELP_INTENTS)


def _is_thanks(message: str) -> bool:
    m = message.strip().lower().rstrip("!?.")
    return m in THANKS or m.startswith("thank")


_INTENT_SYNONYMS = {
    "symptoms": {"symptom", "sign", "signs", "manifest", "manifested", "manifestation",
                 "manifestations", "feature", "features", "present", "presents",
                 "presenting", "feel", "feels", "feeling", "complain", "complains"},
    "causes": {"cause", "causes", "caused", "causing", "trigger", "triggers",
               "etiology", "responsible", "due"},
    "treatment": {"treat", "treats", "treated", "treatment", "treatments", "therapy",
                  "therapies", "manage", "managed", "management", "medication",
                  "medications", "medicine", "medicines", "drug", "drugs", "dose",
                  "doses", "prescribe", "prescribed"},
    "prevention": {"prevent", "prevents", "prevented", "prevention", "reduce",
                   "reduces", "reducing", "avoid", "lower", "lowers", "risk",
                   "lifestyle", "diet", "exercise", "activity", "salt", "weight"},
    "diagnosis": {"diagnose", "diagnosed", "diagnosis", "test", "tests", "testing",
                  "measure", "measured", "measurement", "level", "levels", "reading",
                  "readings", "screening", "detect", "detection"},
    "emergency": {"emergency", "urgent", "urgently", "immediately", "seek", "doctor",
                  "hospital", "danger", "dangerous", "warning", "red", "flags"},
}

_FOCUS_STOP = {"what", "when", "where", "which", "should", "could", "would", "have",
               "does", "with", "from", "that", "this", "there", "their", "about",
               "your", "you", "they", "them", "into", "more", "most", "some", "many"}


def _focus_terms(query: str) -> set:
    """Question content words (plus intent synonyms) that should drive ranking."""
    base = {t for t in tokenize(query) if t not in _FOCUS_STOP and len(t) > 2}
    focused = set(base)
    for intent, synonyms in _INTENT_SYNONYMS.items():
        if intent in base or (synonyms & base):
            focused |= synonyms
            focused.add(intent)
    return focused


def generate_extractive_answer(query: str, matches: List[Dict]) -> str:
    """Build a readable answer from the best-matching document sentences."""
    if _is_greeting(query):
        return (
            "Hello! 👋 I'm your Healthcare AI Assistant. I can answer questions about "
            "**diabetes**, **hypertension (high blood pressure)**, and **fever** using the "
            "medical documents in my knowledge base.\n\n"
            "Try asking something like:\n"
            "• *What are the symptoms of diabetes?*\n"
            "• *What is a healthy blood pressure range?*\n"
            "• *What should I do if my child has a fever?*"
        )
    if _is_help(query):
        return (
            "Here's what I can do:\n\n"
            "• **Answer health questions** — ask about diabetes, hypertension, or fever and "
            "I'll search the medical documents for you\n"
            "• **Show my sources** — every answer lists the documents it came from, with "
            "relevance scores\n"
            "• **Learn new documents** — upload a PDF in the Knowledge Base tab and I can "
            "answer questions from it right away\n"
            "• **Remember our conversation** — follow-up questions keep context\n\n"
            "⚠️ I provide educational information only — always consult a healthcare "
            "professional for medical advice."
        )
    if _is_thanks(query):
        return (
            "You're welcome! 😊 If you have any other health questions about diabetes, "
            "hypertension, or fever, just ask. Remember to consult a healthcare professional "
            "for personal medical advice."
        )

    if not matches:
        return (
            "I couldn't find relevant information about that in my medical documents. "
            "My knowledge base currently covers **diabetes**, **hypertension**, and **fever**.\n\n"
            "You could try:\n"
            "• Rephrasing your question (e.g. *\"symptoms of high blood pressure\"*)\n"
            "• Asking about treatments, causes, or prevention\n"
            "• Uploading a relevant PDF in the Knowledge Base tab"
        )

    q_terms = set(tokenize(query))
    seen: set = set()
    chosen: List[str] = []
    # Extra weight for the words that actually drive the question
    focus_terms = _focus_terms(query)

    def rank_sentences(text: str) -> List[tuple]:
        ranked: List[tuple] = []
        for pos, sentence in enumerate(clean_sentences(text)):
            key = re.sub(r"[^a-z0-9 ]", "", sentence.lower())[:90]
            if key in seen:
                continue
            s_terms = set(tokenize(sentence))
            overlap = len(q_terms & s_terms)
            focus = len(focus_terms & s_terms)
            if overlap == 0 and focus == 0:
                continue
            ranked.append((overlap + 2 * focus, -pos, key, sentence))
        ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)
        return ranked

    def add(ranked: List[tuple], limit: int) -> int:
        added = 0
        for _, _, key, sentence in ranked:
            if added >= limit or key in seen:
                continue
            seen.add(key)
            chosen.append(sentence)
            added += 1
        return added

    # 1) the strongest chunk supplies the core of the answer
    add(rank_sentences(matches[0]["text"]), 3)
    # 2) the rest of the same document usually holds the remaining detail
    top_file = matches[0]["filename"]
    for match in matches[1:4]:
        if len(chosen) >= 5:
            break
        if match["filename"] == top_file:
            add(rank_sentences(match["text"]), 5 - len(chosen))
    # 3) only then borrow closely-related context from other documents
    for match in matches[1:3]:
        if len(chosen) >= 5:
            break
        if match["filename"] != top_file and match["score"] >= 0.35:
            add(rank_sentences(match["text"]), 5 - len(chosen))

    if not chosen:
        for match in matches[:2]:
            fallback = clean_sentences(match["text"])[:2]
            if fallback:
                chosen = fallback
                break

    if not chosen:
        # last resort: raw opening text of the best chunk
        chosen = [re.sub(r"\s+", " ", matches[0]["text"])[:300].strip()]

    sources_used = []
    for m in matches[:4]:
        if m["source"] not in sources_used:
            sources_used.append(m["source"])
    top_source = sources_used[0]

    lines = [f"Based on **{top_source}** and related medical documents, here's what I found:\n"]
    for sentence in chosen:
        lines.append(f"• {sentence}")
    lines.append(
        "\nThis is educational information from the documents — please consult a "
        "healthcare professional for personal medical advice."
    )
    return "\n".join(lines)
