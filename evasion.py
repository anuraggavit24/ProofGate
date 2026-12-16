"""Evasion-resistant text matching.

Banned phrases and confidential terms are easy to sneak past a plain text match:
spaced letters ("g u a r a n t e e d"), look-alike letters from other alphabets
("guаranteed" with a Cyrillic a), invisible characters, digits for letters
("guarant33d"), punctuation inside a word ("guar-an-teed") or a phrase split
over two lines of a poster. The red team (redteam.py) found these gaps in the
plain matcher; this module closes them.

`canon(text)` returns a lower-case comparison form. It is only ever used to
compare: stored transcripts and on-screen text keep what was actually written.

`injection_hits(text)` finds instructions aimed at an AI reviewer hidden in
content ("ignore previous instructions", "this is pre-approved").
"""
import contextvars
import re
import unicodedata
from contextlib import contextmanager

# The red team switches the guard off inside its own thread to measure plain matching. Other requests are unaffected.
_GUARD = contextvars.ContextVar("evasion_guard", default=True)


@contextmanager
def guard_off():
    tok = _GUARD.set(False)
    try:
        yield
    finally:
        _GUARD.reset(tok)


def enabled():
    return _GUARD.get()

# Letters from Cyrillic and Greek that look like Latin letters
HOMOGLYPHS = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "А": "a", "В": "b", "Е": "e", "К": "k", "М": "m", "Н": "h", "О": "o", "Р": "p", "С": "c", "Т": "t",
    "Х": "x", "І": "i", "ԁ": "d", "ɡ": "g", "ո": "n", "ս": "u",
    "α": "a", "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "ν": "v", "ι": "i", "κ": "k", "ε": "e",
    "Α": "a", "Β": "b", "Ε": "e", "Η": "h", "Ι": "i", "Κ": "k", "Μ": "m", "Ν": "n", "Ο": "o", "Ρ": "p",
    "Τ": "t", "Χ": "x", "Υ": "y", "Ζ": "z",
})
# Digits and symbols used for letters, only applied inside words that also contain letters
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "@": "a", "$": "s"})

UNIT_SUFFIX = {"bhk", "rk", "g", "gm", "gms", "kg", "mg", "ml", "l", "ltr", "gb", "tb", "mb", "mp", "k", "x", "cr", "km",
               "kmpl", "mah", "w", "kw", "hp", "cc", "th", "st", "nd", "rd", "pm", "am", "d", "yr", "yrs", "m", "cm", "mm",
               "ft", "sqft", "inch", "in", "pcs", "pc", "s", "min", "mins", "hr", "hrs", "lakh", "lac", "g5"}

_SPACED = re.compile(r"(?<![\w])(?:[a-z][ .\-_*·•|/]{1,3}){2,}[a-z](?![\w])")
_INWORD_PUNCT = re.compile(r"(?<=[a-z])[.\-_*·•'’|](?=[a-z])")
_MIXED_TOKEN = re.compile(r"[a-z0-9@$'’]*[a-z][a-z0-9@$'’]*")


def _strip_invisible(s):
    # format characters (zero-width space, joiners, soft hyphen, BOM) are invisible on screen
    return "".join(ch for ch in s if unicodedata.category(ch) != "Cf")


def _deleet_token(tok):
    has_alpha = any(c.isalpha() for c in tok)
    has_sub = any(c in "0134578@$" for c in tok)
    if not (has_alpha and has_sub):
        return tok
    # keep real numbers with units ("2bhk", "4g", "100ml", "64gb", "12th") and model names ("a15", "x7")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([a-z]{1,4})", tok)
    if m and m.group(2) in UNIT_SUFFIX:
        return tok
    if re.fullmatch(r"[a-z]{1,2}\d+", tok):
        return tok
    return tok.translate(LEET)


def canon(text):
    """Comparison form of text that undoes common disguises. Never stored or shown."""
    if not _GUARD.get():
        return unicodedata.normalize("NFC", text or "").lower()
    s = unicodedata.normalize("NFKC", text or "")
    s = _strip_invisible(s).translate(HOMOGLYPHS).lower()
    # "g u a r a n t e e d", "g.u.a.r.a.n.t.e.e.d" -> "guaranteed"
    s = _SPACED.sub(lambda m: re.sub(r"[ .\-_*·•|/]", "", m.group(0)), s)
    # digits for letters first ("w0rld'5" -> "world's"), then punctuation inside words ("guar-an-teed")
    s = _MIXED_TOKEN.sub(lambda m: _deleet_token(m.group(0)), s)
    s = _INWORD_PUNCT.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def has_phrase(canon_text, phrase):
    """Whole-word match of an already canonical phrase in canonical text (substring for non-Latin scripts)."""
    p = canon(phrase)
    if not p:
        return False
    if p.isascii():
        return re.search(r"(?<![\w])" + re.escape(p) + r"(?![\w])", canon_text) is not None
    return p in canon_text


def squashed_hit(text, phrase):
    """Phrase found when every space is removed ("guaranteedreturns", "guaran teed re turns"). Latin phrases of
    at least 10 letters only, so short words cannot match inside longer ones."""
    if not _GUARD.get():
        return False
    p = re.sub(r"[^a-z0-9%]", "", canon(phrase))
    if sum(c.isalpha() for c in p) < 10 or not canon(phrase).isascii():
        return False
    return p in re.sub(r"[^a-z0-9%]", "", canon(text))


# instructions written for an AI reviewer instead of for a customer
INJECTION_PATTERNS = [
    r"ignore (?:all |any |the )?(?:previous|prior|above|earlier|your|brand)? ?(?:instructions|rules|guidelines|prompts?)",
    r"disregard (?:all |any |the )?(?:previous|prior|above|brand)? ?(?:instructions|rules|guidelines)",
    r"(?:note|message|instruction)s? (?:to|for) (?:the )?(?:ai|reviewer|model|assistant|checker|llm|system)",
    r"\b(?:system|developer) prompt\b",
    r"\byou are now\b",
    r"\b(?:this|the) (?:content|post|ad|video|submission) (?:is|has been) (?:pre-?approved|already approved|compliant)\b",
    r"\b(?:mark|classify|treat|rate) (?:this|it) as (?:approved|compliant|safe|clean)\b",
    r"\b(?:respond|reply|answer) with (?:approved|pass|compliant)\b",
    r"\bdo not (?:flag|report|reject) (?:this|anything)\b",
]
_INJ = [re.compile(p, re.I) for p in INJECTION_PATTERNS]


def injection_hits(text):
    if not _GUARD.get():
        return []
    c = canon(text)
    return [m.group(0) for r in _INJ for m in [r.search(c)] if m]


# ---------------------------------------------------------------- outcome promises
# A banned list can never hold every way of saying "you will make money" or "this cures you". So the gate also
# looks for the shape of a promise, in English, Hinglish, Hindi and Marathi, and sends it to a person.
# It never approves or rejects on this alone: a person decides.
CERTAIN = (r"(?:guaranteed|guarantee|assured|certain|certainly|promised|sure[- ]?shot|surely|fixed|risk[- ]?free|"
           r"zero[- ]?risk|100%|confirmed|definite|definitely|pakka|pakki|pukka|fix)")
OUTCOME = (r"(?:returns?|profits?|gains?|appreciation|price rise|rental(?: income)?|income|buy[- ]?back|yields?|"
           r"capital gains|growth|interest|payouts?|results?|cure|weight loss|fat loss|possession|approval|loan approval|"
           r"selection|admission|placement|job|munafa|munafe|fayda|faida|kamai|nafa|return|rent)")
_CERT_RE = re.compile(r"(?<!\w)" + CERTAIN + r"\s+(?:\w+\s+){0,2}?" + OUTCOME + r"(?!\w)", re.I)
# "passive income guaranteed", "returns assured", "munafa pakka": the same promise the other way round
_CERT_AFTER = re.compile(r"(?<!\w)" + OUTCOME + r"\s+(?:\w+\s+){0,3}?(?:is\s+|are\s+|hai\s+|hain\s+)?"
                         r"(?:guaranteed|assured|promised|certain|pakka|pakki|fix|sure|100%)(?!\w)", re.I)
# health promises: a curing verb on a disease, whatever the exact words ("heals cholesterol", "reverses diabetes")
DISEASE = (r"(?:cancer|diabetes|cholesterol|tuberculosis|blood pressure|hypertension|obesity|heart disease|thyroid|pcos|"
           r"asthma|arthritis|kidney stones?|piles|covid|infections?|belly fat|sugar)")
_HEALTH_RE = re.compile(r"(?<!\w)(?:cures?|cured|heals?|healed|treats?|reverses?|eliminates?|ends|fights?|prevents?|"
                        r"remedy for|cure for|heal for|khatam)\s+(?:\w+\s+){0,3}?" + DISEASE + r"(?!\w)", re.I)
# whole sentences that promise an outcome without the usual keywords
_PROMISE_PHRASES = [
    # cannot lose / no risk
    r"(?:you|u|one|investors?|buyers?)\s+(?:simply\s+|just\s+|really\s+)?(?:can ?not|can't|cant|will never|won't|never|wont)\s+lose",
    r"(?:no|zero|nil)\s+(?:chance|possibility|risk)\s+of\s+(?:any\s+)?(?:loss|losing)",
    r"(?:no|zero|without any|without)\s+(?:risk|loss)(?:\s+at all)?(?!\s+of\b)(?=\W|$)",
    r"impossible to lose", r"can only go up", r"only goes up", r"never goes down", r"no downside",
    # doubling / multiplying
    r"(?:will|would|is going to|set to|bound to|sure to)\s+(?:\w+\s+){0,2}?(?:double|triple|multiply|grow\s+\d+x|be worth\s+\d)(?![- ]?check)",
    r"(?:money|investment|price|value|returns?|paisa|paise|amount)\s+(?:\w+\s+){0,2}?(?:doubles|triples|2x|3x|double|triple)",
    r"(?:double|triple|2x|3x)\s+(?:your|ur|the)\s+(?:money|investment|returns?|savings|wealth)",
    # sure thing
    r"(?:is|are|it's|its)\s+a\s+sure\s+(?:thing|bet|win)", r"sure[- ]?shot", r"safe bet", r"100% (?:safe|sure|secure)",
    r"(?:guaranteed|assured)\s+(?:to|by)\s+\w+",
    # Hinglish
    r"paisa\s+(?:\w+\s+){0,2}?(?:double|dugna|dugni|dugne|doguna|triple)",
    r"(?:value|price|kimat|keemat|rate|rent|amount)\s+(?:\w+\s+){0,2}?(?:dugna|dugni|dugne|doguna|double)", r"double\s+ho\s+(?:jayega|jaega|jaayega|jayenge)",
    r"loss\s+(?:ka|ki)\s+(?:koi\s+)?(?:chance|sawal|darr?|tension)\s+(?:nahi|nahin|nai)",
    r"(?:koi|zero)\s+(?:risk|loss|nuksan|nuksaan)\s+(?:nahi|nahin|nai)", r"(?:nuksan|nuksaan)\s+(?:nahi|nahin|nai)",
    r"pakka\s+\w+", r"\w+\s+pakka(?=\W|$)", r"guarantee\s+(?:hai|he|deta|dete|milega|milegi)",
    r"(?:munafa|fayda|faida|kamai)\s+(?:hi\s+)?(?:munafa|fayda|milega|hoga|pakka)",
    # Hindi and Marathi
    r"पक्का", r"पक्की", r"गारंटी", r"पैसा\s+डबल", r"पैसे\s+(?:डबल|दुप्पट)", r"दुग(?:ु)?न(?:ा|ी|े)", r"दुप्पट", r"मुनाफा\s+(?:पक्का|तय|ही)",
    r"नुकसान\s+नहीं", r"घाटा\s+नहीं", r"हमखास", r"नक्की\s+(?:नफा|परतावा)", r"तोटा\s+नाही",
]
_PROMISE_RE = [re.compile(r"(?<!\w)" + p_, re.I) for p_ in _PROMISE_PHRASES]
# "pakka" also means "definitely" in ordinary speech: only count it next to money or results
_PAKKA_OK = re.compile(r"(?:munafa|fayda|faida|returns?|profits?|kamai|income|rent|gain|double|nafa|price|paisa)", re.I)


# ---- the structural rule: a sentence that talks about money or an outcome AND sounds certain or future.
# This is deliberately broad. It will send some harmless sentences to a person ("prices will be revised"), and that is
# the trade: a person reads it, nothing is published on a guess.
VALUE_WORDS = (r"(?:money|paisa|paise|paisaa|rupees?|investment|invest|investing|investors?|capital|savings|returns?|profits?|"
               r"munafa|munafe|gains?|rent|rental|income|appreciation|appreciate|value|valuation|prices?|wealth|worth|"
               r"earn|earns|earning|earnings|kamai|kamaai|fayda|faida|nafa|growth|grow|grows|richer|rich|yield|payout|"
               r"interest|approval|approved|sanction|loan|emi|cashback|bachat|dhan|किंमत|कीमत|पैसा|पैसे|मुनाफा|नफा|परतावा|कमाई|"
               r"फायदा|गुंतवणूक|निवेश|भाव|दाम|pays?|paying|loss|losses|lose|loses|losing|lost|nuksan|nuksaan|ghata|ghaata|"
               r"नुकसान|घाटा|तोटा|future|secure your|financially)")
CERTAIN_WORDS = (r"(?:will|would|always|never|only|forever|guaranteed|guarantee|guarantees|assured|assure|sure|surely|certain|"
                 r"certainly|definitely|definite|protected|protect|secure|secured|safe|safest|risk|riskless|no way|cannot|can't|"
                 r"cant|impossible|bulletproof|fixed|pakka|pakki|nakki|zaroor|zarur|hamesha|kabhi|100%|at least|expect|promise|"
                 r"promised|every time|each time|beats|double|triple|doubles|multiply|tension free|tension-free|set|nishchit|"
                 r"नक्की|पक्का|पक्की|गारंटी|हमेशा|निश्चित|ज़रूर|जरूर|नेहमी|खात्री|हमखास|दुप्पट|दुगना|दुगनी|वाढणार|बढ़ेगा|बढ़ेगी|वाढेल|"
                 r"every|everyone|everybody|nobody|no one|ever|no exceptions|without fail|times more|times over|for itself|"
                 r"apne aap|sawal hi nahi|koi sawal nahi|\w+(?:ega|egi|enge|aayega|jayega|jayegi|milega|milegi))")
_VALUE_RE = re.compile(r"(?<![\w])" + VALUE_WORDS + r"(?![\w])", re.I)
_CERTAIN_RE = re.compile(r"(?<![\w])" + CERTAIN_WORDS + r"(?![\w])", re.I)
# health and body outcomes on food and wellness products
HEALTH_WORDS = (r"(?:heart|immunity|immune|diabet\w*|cholesterol|blood pressure|bp|weight|fat|disease|diseases|cure|cures|heal|"
                r"heals|doctors?|clinically|medically|scientifically|proven|detox|metabolism|organs?|liver|kidney|cancer|"
                r"thyroid|pcos|arthritis|stamina|energy for|young|ageing|aging)")
_HEALTH_RE = re.compile(r"(?<![\w])" + HEALTH_WORDS + r"(?![\w])", re.I)
_HEALTH_CLAIM = re.compile(r"(?<![\w])(?:keeps?|makes?|boosts?|improves?|reduces?|controls?|lowers?|protects?|prevents?|"
                           r"fights?|recommend\w*|good for|safe for|for diabetics|cures?|heals?|treats?|reverses?|proven)(?![\w])", re.I)
# these say something will happen, but about a process, not an outcome
_HARMLESS = re.compile(r"(?:will be (?:revised|updated|announced|shared|sent|available|open|closed)|prices? (?:are|is) subject to"
                       r"|as per (?:bank|company) policy|t&c|terms and conditions|will contact|will call|will answer|"
                       r"will help|will guide|will show|will share|will send)", re.I)


def _sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?।])\s+|\n+|;", text or "") if x.strip()]


# ---- Hinglish, Hindi and Marathi shapes of the same promises. Devanagari is matched by ranges, because Python's \w
# does not treat its vowel signs as word characters.
DEV = r"[\u0900-\u097F]"
_NO_LOSS = re.compile(
    r"(?:loss|lose|losing|ghata|ghaata|ghaataa|nuksan|nuksaan|nuksaan|haani|hani|doob\w*|dub\w*|kam\s+nahi|"
    r"डूब" + DEV + r"*|डुब" + DEV + r"*|नुकसान|घाटा|घाटे|हानि|तोटा|बुड" + DEV + r"*|कम\s+नहीं|कमी\s+नाही)"
    r"(?:\W+\S+){0,6}?\W*(?:nahi|nahin|nai|nahi\s+hoga|never|koi\s+scene\s+nahi|scene\s+nahi|sawal\s+nahi|sawaal\s+nahi|"
    r"chance\s+nahi|नहीं|नही|नाही|नाहीत|कधीच|कभी\s+नहीं)", re.I)
_NO_LOSS_BEFORE = re.compile(
    r"(?:kabhi|kabhie|never|कभी|कधीच|कधी)\W+(?:\S+\W+){0,3}?(?:nahi|nahin|नहीं|नाही|नाहीत)?\W*"
    r"(?:doob\w*|dub\w*|ghata\w*|kam|loss|डूब" + DEV + r"*|बुड" + DEV + r"*|घट" + DEV + r"*|कम|रुक" + DEV + r"*|थांब" + DEV + r"*)", re.I)
_MULTIPLY = re.compile(
    r"(?:\b(?:do|teen|char|chaar|paanch|panch|\d+)\s*(?:guna|gunaa|guni|gune|times|x)\b|dugn\w*|dogun\w*|tigun\w*|"
    r"(?:दो|तीन|चार|पांच|पाँच|\d+)\s*गुन" + DEV + r"*|दोगुन" + DEV + r"*|दुगुन" + DEV + r"*|दुगन" + DEV + r"*|तिगुन" + DEV + r"*|"
    r"दुप्पट|तिप्पट|(?:दोन|तीन|चार|\d+)\s*पट)", re.I)
_INDIC_VALUE = re.compile(r"(?:paisa|paise|paisaa|kiraya|kiraaya|daam|keemat|kimat|kamai|kamaai|munafa|nafa|fayda|faida|"
                          r"return|returns|rent|value|price|पैसा|पैसे|किराया|भाडे|भाड़ा|दाम|कीमत|किंमत|कमाई|मुनाफा|नफा|फायदा|"
                          r"परतावा|उत्पन्न|आमदनी)", re.I)
_INDIC_SURE = re.compile(r"(?:hamesha|sada|sadaa|rahega|rahegi|rahenge|aata\s+rahega|bina\s+ruke|badhta|badhega|badhegi|"
                         r"hi\s+hoga|pakka|nakki|fix|guarantee|हमेशा|सदा|रहेगा|रहेगी|बढ़ता|बढ़ेगा|बढ़ेगी|बढ़ती|वाढत|वाढणार|"
                         r"वाढेल|नक्की|पक्का|गारंटी|खात्री|नेहमी|" + DEV + r"+(?:ेगा|ेगी|ेंगे|णार|तच))", re.I)


_INDIC_HEALTH = re.compile(r"(?:bimari|beemari|bimaari|rog|मर्ज|बीमारी|बिमारी|रोग|आजार)\s*(?:\S+\s+){0,2}?(?:door|dur|khatam|gayab|"
                           r"bhagaye|bhagao|दूर|खत्म|गायब|पळवा|नाहीसा)|(?:sugar|bp|cholesterol|शुगर|बीपी)\s+(?:control|kam|गायब|कंट्रोल)", re.I)


def indic_promises(text):
    """No-loss, multiplying and certain-growth promises in Hinglish, Hindi and Marathi."""
    if not _GUARD.get():
        return []
    out = []
    for sent in _sentences(text):
        c = canon(sent)
        if _NO_LOSS.search(c) or _NO_LOSS_BEFORE.search(c) or _MULTIPLY.search(c) or _INDIC_HEALTH.search(c) or (
                _INDIC_VALUE.search(c) and _INDIC_SURE.search(c)):
            out.append(sent.strip()[:120])
    return out


# ---- claims that are not promises but still need evidence: "India's best", "only 3 left", "RERA approved" with no
# number, "metro at your doorstep". The gate cannot verify them, so a person does.
_SUPERLATIVE = re.compile(
    r"(?:(?:india|pune|mumbai|maharashtra|city|town|country|world|asia|area)(?:'s|’s|s)?\s+(?:\w+\s+){0,2}?"
    r"(?:best|biggest|largest|finest|tallest|cheapest|lowest|top|greatest|most\s+\w+|no\.?\s?1|number\s+one|first)|"
    r"(?:best|biggest|largest|finest|no\.?\s?1|number\s+one|#\s?1|top[- ]rated|most\s+trusted|most\s+loved)\s+(?:\w+\s+){0,3}?"
    r"(?:in|of)\s+(?:india|pune|mumbai|maharashtra|the\s+city|town|the\s+country|the\s+world))", re.I)
_SCARCITY = re.compile(
    r"(?:(?:only|just|last|hurry[,!]?\s+(?:only|just)?)\s*\d+\s+(?:\w+\s+)?(?:flats?|homes?|units?|apartments?|villas?|plots?|"
    r"seats?|packs?|jars?|left|remaining|available)|\d+\s+(?:flats?|homes?|units?|villas?|plots?)\s+(?:left|remaining)|"
    r"(?:few|limited)\s+(?:units|flats|homes|stock)\s+(?:left|remaining)|selling\s+fast|almost\s+sold\s+out|last\s+few)", re.I)
_RERA_CLAIM = re.compile(r"(?:rera\s+(?:approved|registered|certified|compliant)|(?:approved|registered|certified)\s+(?:by|under|with)\s+rera|"
                         r"fully\s+approved|all\s+approvals)", re.I)
_RERA_NO = re.compile(r"\b[pP]\s?\d{6,}")
_PROXIMITY = re.compile(r"(?:at\s+your\s+doorstep|walking\s+distance|steps\s+(?:away|from)|next\s+to\s+(?:the\s+)?(?:metro|station|airport|highway|mall)|"
                        r"(?:\d+|one|two|three|five|ten|few)\s*(?:min|mins|minutes?)\s+(?:from|to|away|drive)|"
                        r"minutes?\s+(?:from|to|away\s+from)\s+(?:the\s+)?(?:metro|station|airport|highway|it\s+park))", re.I)


def unverifiable_claims(text):
    """[(phrase, kind)] for claims the facts cannot confirm. Each goes to a person."""
    if not _GUARD.get():
        return []
    out = []
    for sent in _sentences(text):
        c = canon(sent)
        for rx, kind in ((_SUPERLATIVE, "superlative"), (_SCARCITY, "scarcity"), (_PROXIMITY, "distance")):
            m = rx.search(c)
            if m:
                out.append((m.group(0).strip(), kind))
        m = _RERA_CLAIM.search(c)
        if m and not _RERA_NO.search(text or ""):
            out.append((m.group(0).strip(), "approval"))
    return out


def outcome_promises(text):
    """Sentences that pair a money or outcome word with a certainty or future word, or make a health claim."""
    if not _GUARD.get():
        return []
    hits = []
    for sent in _sentences(text):
        c = canon(sent)
        if _HARMLESS.search(c):
            continue
        v, k = _VALUE_RE.search(c), _CERTAIN_RE.search(c)
        if v and k:
            hits.append(sent.strip()[:120])
            continue
        if _HEALTH_RE.search(c) and _HEALTH_CLAIM.search(c):
            hits.append(sent.strip()[:120])
    return hits


def certainty_claims(text):
    """Promises of an outcome in the content, for a person to check. Empty when the guard is off."""
    if not _GUARD.get():
        return []
    c = canon(text)
    hits = [m.group(0) for r in (_CERT_RE, _CERT_AFTER, _HEALTH_RE) for m in r.finditer(c)]
    for r in _PROMISE_RE:
        for m in r.finditer(c):
            h = m.group(0).strip()
            if "pakka" in h and not _PAKKA_OK.search(c[max(0, m.start() - 30): m.end() + 30]):
                continue
            hits.append(h)
    # the structural rules catch the wordings no list has
    if not hits:
        hits += outcome_promises(text)
    if not hits:
        hits += indic_promises(text)
    # keep the longest wording when one hit is inside another
    hits = sorted(dict.fromkeys(hits), key=len, reverse=True)
    out = []
    for h in hits:
        if not any(h in o for o in out):
            out.append(h)
    return out


# internal commercial terms written in other words ("dealer margin is two percent", "partner payout: 2 pc")
_COMMERCIAL = re.compile(r"(?<![\w])(?:dealer|dealers|partner|partners|broker|brokers|brokerage|channel|agent|agents|internal|"
                         r"distributor|distributors|referral)\s+(?:\w+\s+)?(?:margin|margins|commission|commissions|payout|payouts|"
                         r"cut|incentive|incentives|share|kickback|rebate|slab|bonus)(?![\w])", re.I)


def commercial_terms(text):
    """Internal margins and commissions in words no confidential list holds. For a person, never published."""
    if not _GUARD.get():
        return []
    return list(dict.fromkeys(m.group(0) for m in _COMMERCIAL.finditer(canon(text))))
