"""Bounded question routing. Only verified paths can produce a direct answer."""

from __future__ import annotations

import re

from ..errors import InvalidInput, NotFound
from ..index import CodeIndex
from ..params import ParamResolver
from ..textsafe import visible
from .changes import compare, describe
from .insights import NETWORK, SCOPE, evidence, interpret, network_terms, overview
from .rules import verified
from .score import fold
from .source import Source, WEIGHTS

WEIGHT_WORDS = {
    "not_interested": r"not interested|ilgilenmiyorum|ilgimi cekmiyor",
    "retweet": r"reposts?|retweets?|yeniden (?:paylas\w*|gonder\w*)",
    "favorite": r"likes?|favorites?|begeni\w*|begenmek",
    "quote": r"quotes?|quoting|alinti\w*",
    "reply": r"repl(?:y|ies)|yorum\w*|yanit\w*|cevap\w*",
    "share_via_dm": r"dm|direct message",
    "share_via_copy_link": r"copy link|link cop\w*|baglanti kopya\w*",
    "share": r"share|shares|sharing|paylasim",
    "dwell": r"dwell|reading time|okuma suresi|bekleme suresi",
    "photo_expand": r"photo expand|expand(?:ing)? (?:a )?photo|fotograf buyut\w*",
    "click": r"clicks?|tiklama\w*",
    "open_link": r"(?:open|opening) (?:a )?link|link opens?|baglanti ac\w*",
    "post_video": r"post video|video post|video gonderi\w*",
    "profile_click": r"profile clicks?|profil tiklama\w*",
    "video_open": r"video opens?|opening (?:a )?video|video ac\w*",
    "not_dwelled": r"skip|skipping",
    "report": r"reports?|reporting|sikayet\w*",
    "mute_author": r"mute|muting|sessize",
    "block_author": r"block|blocking|engelle\w*",
    "follow_author": r"follow|following|takip etmek",
}
LIVE = re.compile(r"\b(shadowban\w*|how many (views|impressions|likes)|kac (kisi|goruntulen\w*|begeni)|"
                  r"go viral|viral olur\w*|guarantee\w*|will (my|this)|live (?:weight|value)|"
                  r"production (?:weight|value)|my (?:reach|rank|account)|kesin\w*|hesabim\w*|"
                  r"yuzde kac|probability|chance of|tutar mi|guncel canli)\b")
DIRECTIONS = re.compile(
    r"\b(reward\w*|penaliz\w*|penalis\w*|adds? points|subtracts? points|positive and negative|"
    r"helps? or hurts?|scorecard|puan\w* (?:ver\w*|art\w*|eksil\w*|dus\w*|azal\w*|kazand\w*)|"
    r"arti ve eksi|pozitif ve negatif|odullendir\w*|cezalandir\w*)\b"
)
UPDATE = re.compile(r"\b(updates?|changed|changes|did\b.{0,100}\bchange|latest news|new version|what.s new|"
                    r"degis(?:ti(?:ler|rildi\w*)?|mis\w*|iklik\w*|im\w*|en\w*)|guncelle\w*|yenilik\w*|son surum)\b"
                    r"|\b\w+weight change\b")
EDITORIAL = re.compile(
    r"\b(what (?:types? of |kinds? of )?posts? (?:work|perform|do well|should)|what works|"
    r"what (?:should|could) i post|increase (?:reach|engagement)|which (?:draft|format|post)|"
    r"better (?:post|format)|video or photo|photo or video|what to avoid|what hurts|"
    r"ne (?:tur |tarz )?(?:postlar|paylas\w*|tutar)|neler (?:cok |daha iyi )?tutar|"
    r"hangi (?:post\w*|gonderi\w*|format\w*)|etkilesim\w* (?:art\w*|yukselt\w*)|"
    r"video mu|fotograf mi|neyden kacin\w*)\b"
)
LIMITATION = "Public snapshot only. Production settings, impressions and individual labels are unknown."
MAX_QUESTION = 600


def _topics(q: str) -> list[str]:
    topics = []
    if re.search(r"\b(spam\w*|copypasta|copy paste|kopya\w*)\b", q):
        topics += ["spam", "copy"]
    if re.search(r"\b(search\w*|arama\w*|safe search)\b", q):
        topics.append("search")
    if re.search(r"\b(gore|violent|violence|graphic|siddet\w*|kanli)\b", q):
        topics += ["violence", "search_violence"]
    if re.search(r"\b(soft|non.followers?|out.of.network|takipci disi)\b", q):
        topics += ["soft", "recommendations"]
    if re.search(r"\b(video\w*|overlay|frame\w*|kare\w*|motion|gizli goruntu)\b", q):
        topics.append("video")
    if re.search(r"\b(nsfw|sensitive|nude\w*|nudity|explicit|adult|sexual|hassas\w*|ciplak\w*|"
                 r"cinsel\w*|blur\w*|content warning|visibility|gorunurluk\w*)\b", q):
        topics += ["home", "recommendations", "soft"]
    if re.search(r"\b(already seen|previously seen|repeat\w*|duplicates?|tekrar\w*|gordugum)\b", q):
        topics.append("seen")
    return list(dict.fromkeys(topics))


def _signals(q: str) -> list[str]:
    names = [key for key, name in WEIGHTS.items() if re.search(r"\b"+name.lower()+r"\b", q)]
    if names:
        return names
    found = [k for k, words in WEIGHT_WORDS.items() if re.search(r"\b(?:"+words+r")\b", q)]
    if set(found) & {"open_link", "profile_click"} and "click" in found:
        found.remove("click")
    return found[:3]


def _weight_answer(source: Source, signals: list[str]) -> tuple[str, list]:
    statements, spans = [], []
    for key in signals[:3]:
        item = source.weight(key)
        if item:
            direction = ("positive" if float(item.literal) > 0 else
                         "negative" if float(item.literal) < 0 else "zero")
            statements.append(f"{item.name} has a {direction} public default ({item.literal}).")
            spans.extend(item.spans)
        else:
            statements.append(f"No complete verified path for {WEIGHTS[key]} at this pin.")
    if spans and set(signals) & {"reply", "dwell"} and any(source.weight(k) for k in signals if k in ("reply", "dwell")):
        statements.append("The effective weight can also depend on the candidate.")
    if spans:
        statements.append("These terms weight model signals in the additive path. "
                          "Counts of actual reactions cannot be multiplied by those values to predict reach.")
    return " ".join(statements), spans


def _lookup(source: Source, question: str) -> tuple[str, list, str]:
    """A named declaration outranks a lexical lead. A hit alone never proves behavior."""
    names = re.findall(r"\b[A-Za-z][a-zA-Z0-9_]{2,90}\b", question)
    names = [n for n in names if "_" in n or any(c.isupper() for c in n[1:])]
    index = CodeIndex(source.store)
    if names:
        name = names[0]
        try:
            decs = ParamResolver(source.store, index, check=source.check).declarations(
                source.commit, name).declarations
        except NotFound:
            return "Index this pin to look up other names with txray index.", [], "NOT_FOUND"
        if decs:
            spans = [source.span(d.path, d.start_line, d.end_line) for d in decs[:4]]
            if any(s.sha256 != d.span_sha256 for s, d in zip(spans, decs)):
                return "Declaration evidence needs a fresh index.", [], "NOT_FOUND"
            values = {d.value for d in decs}
            if len(values) == 1 and None not in values:
                val = visible(str(decs[0].value))[:120]
                return f"{name} has public default {val} in {len(decs)} indexed declaration(s).", spans, "PARTIAL"
            return "Declarations differ or use a computed value. Inspect each definition.", spans, "PARTIAL"
    words = names or [w for w in re.findall(r"[a-z0-9_]{4,60}", fold(question))
                      if w not in {"what", "does", "this", "that", "where", "which", "would",
                                   "algorithm", "algoritma", "nasil", "nedir", "about", "work", "with"}]
    for word in sorted(dict.fromkeys(words), key=len, reverse=True)[:2]:
        source.check()
        try:
            hits = index.search(source.commit, word, limit=3, literal=True).hits
        except NotFound:
            return "No reviewed answer. Run txray index on this pin to search its other code.", [], "NOT_FOUND"
        if hits:
            spans = [source.span(h.path, h.start_line, h.end_line) for h in hits]
            if all(s.sha256 == h.span_sha256 for s, h in zip(spans, hits)):
                return ("Found related lines, but they do not establish the requested behavior. "
                        "Inspect the linked code before drawing a conclusion."), spans, "NOT_FOUND"
    return "No verified answer in the available rules or bounded code search. Try a specific signal.", [], "NOT_FOUND"


def _editorial(source: Source, q: str) -> tuple[str, list]:
    """A hypothesis to test, gated on relevant signal directions at this pin."""
    options = [
        ("dwell", 1, "Start with a detail that rewards a second look."),
        ("share", 1, "Give readers one useful idea they can pass on without context."),
        ("reply", 1, "Ask about a concrete choice in the post."),
        ("not_interested", -1, "Remove an opening that promises more than the post delivers."),
        ("mute_author", -1, "Cut repeated solicitations."),
    ]
    if re.search(r"\b(avoid|hurts|kacin\w*|olumsuz\w*)\b", q):
        options = options[3:]
    elif re.search(r"\b(video\w*|photo\w*|fotograf\w*)\b", q):
        options = [("dwell", 1, "Choose video if motion reveals the point. "
                    "Use a still when a single frame carries it.")] + options[1:2]
    ideas, spans = [], []
    for key, direction, idea in options:
        term = source.weight(key)
        if term and direction * float(term.literal) > 0:
            ideas.append(idea)
            spans.extend(term.spans)
            if len(ideas) == 3:
                break
    if not ideas:
        return "No relevant ranking signals verified for this advice.", []
    return " ".join(ideas[:3]) + " Test two drafts with score_post for the same audience.", spans


def ask(source: Source, question: str, before: Source | None = None) -> dict:
    if not question.strip() or len(question) > MAX_QUESTION:
        raise InvalidInput("Use a nonempty question of up to 600 characters.")
    q = fold(question)
    result = dict(commit=source.commit, previous=None, answer="", topic="lookup",
                  status="PARTIAL", evidence_class="CODE", evidence=[],
                  notice=source.notice, limitation=LIMITATION)
    signals, topics = _signals(q), _topics(q)
    if "video" in topics and re.search(r"\b(rank\w*|boost\w*|weight\w*|siralama\w*|agirli\w*)\b", q):
        topics.remove("video")
        signals = signals or ["video_open", "post_video"]
    if LIVE.search(q):
        result.update(topic="live", status="NOT_FOUND", answer=(
            "The public code cannot determine that outcome. For a draft, use score_post "
            "to compare editorial strengths and risks, or ask about a named signal."))
    elif before or (UPDATE.search(q) and not re.search(
            r"\b(how|what) (does|do|can)\b.{0,150}\bchanges?\b", q)):
        result["topic"] = "changes"
        before = before or source.previous()
        if not before:
            result.update(status="NOT_FOUND", answer="No verified comparison pair. "
                          "Provide a previous pin with --since or run txray update.")
        else:
            delta = compare(before, source)
            result.update(previous=before.commit, answer=describe(delta),
                          evidence=delta["evidence"] + evidence(source),
                          limitation=delta["scope"] + " " + SCOPE)
            if topics and not signals:
                left, right = verified(before, set(topics)), verified(source, set(topics))
                messages = []
                refs = []
                for key in topics:
                    if key in left and key in right and left[key][0] == right[key][0]:
                        messages.append(f"Same reviewed {key} checks at both endpoints.")
                    elif key in right:
                        messages.append(right[key][0])
                    elif key in left:
                        messages.append(f"The {key} path needs review at the newer pin.")
                    for checks, endpoint in ((left, before), (right, source)):
                        if key in checks:
                            refs.extend(endpoint.evidence(checks[key][1]))
                result["evidence"] = refs
                result["answer"] = " ".join(messages) or "Neither pin has a verified answer on that topic."
                if not messages:
                    result["status"] = "NOT_FOUND"
            if signals:
                old, new = before.weight(signals[0]), source.weight(signals[0])
                if old and new:
                    change = delta["interpretation"]["terms"][signals[0]]["movement"]
                    result["answer"] = (f"{new.name} public default {old.literal} → {new.literal}. "
                                        f"Movement for this additive term — {change}.")
                    result["evidence"] = (before.evidence(list(old.spans)) +
                                          source.evidence(list(new.spans)))
                    result["evidence_class"] = "PARAM_DEFAULT"
                else:
                    result.update(status="NOT_FOUND", evidence=[], answer=(
                        "A complete ranking path is missing at one or both endpoints. "
                        "No numeric comparison is established."))
    elif re.search(r"\b(dormant\w*|in.network terms|ag ici sinyal\w*)\b", q):
        spans = network_terms(source)
        result.update(topic="ranking", answer=NETWORK if spans else "In-network terms need verification.",
                      status="PARTIAL" if spans else "NOT_FOUND", evidence=source.evidence(spans),
                      evidence_class="PARAM_DEFAULT", limitation=SCOPE)
    elif DIRECTIONS.search(q) and not signals and not topics:
        info = interpret(source)
        result.update(topic="ranking", answer=overview(info), evidence=evidence(source),
                      status="PARTIAL" if info["terms"] else "NOT_FOUND",
                      evidence_class="PARAM_DEFAULT", limitation=SCOPE)
    elif EDITORIAL.search(q) and not set(topics).difference({"video"}):
        answer, spans = _editorial(source, q)
        result.update(topic="editorial", answer=answer, evidence=source.evidence(spans),
                      evidence_class="INFERENCE", status="PARTIAL" if spans else "NOT_FOUND")
    elif topics and not re.search(r"\b\w+weight\b|\bweights?\b|\bagirli\w*\b", q):
        checks = verified(source, set(topics))
        result["topic"] = "visibility"
        result["answer"] = " ".join(checks[k][0] for k in topics if k in checks)
        result["evidence"] = source.evidence([s for key in topics if key in checks for s in checks[key][1]])
        if not checks:
            result.update(status="NOT_FOUND", answer="The relevant rule and use could not both be verified "
                          "at this pin. Inspect the current diff before applying older guidance.")
        if re.search(r"\b(this|my|bu|benim)\b", q):
            result["answer"] += " A visual assessment requires the actual media. Use score_post after inspection."
    elif signals or re.search(r"\b(rank\w*|recommendations?|for you|siralama\w*|oneri\w*|algorithm|algoritma\w*)\b", q):
        answer, spans = _weight_answer(source, signals or ["share", "dwell", "not_interested"])
        result.update(topic="ranking", answer=answer, evidence=source.evidence(spans),
                      evidence_class="PARAM_DEFAULT", status="PARTIAL" if spans else "NOT_FOUND")
    else:
        answer, spans, status = _lookup(source, question)
        result.update(answer=answer, evidence=source.evidence(spans), status=status)
        if status == "PARTIAL":
            result["evidence_class"] = "PARAM_DEFAULT"
    if (result["topic"] in ("visibility", "changes") and
            set(topics) & {"home", "soft", "violence", "search_violence", "video"}):
        result["limitation"] = ("Rules for handling labels cannot establish a change to the image "
                                "classifier or its threshold. " + result["limitation"])
    return result
