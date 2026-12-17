"""Clause-level mention proxies. Only the visible substring is passed to the rules."""
import re
import unicodedata
from functools import lru_cache

from .common import REQUESTS, DESIGN, config

RULES = config("relevance_rules")
assert set(REQUESTS) == set(RULES)
CONTROL = re.compile(r"\b(?:" + DESIGN["control_pattern"] + r")\b")
CLAUSE = re.compile(r"[.!?;,\n]+|<br\s*/?>|\b(?:but|however|although|yet|whereas)\b", re.I)
NEG = (r"bad|poor|hard|difficult|terrible|horrible|slow|late|delay\w*|disappoint\w*|"
       r"expensive|overpriced|waste|misleading|unusable|invalid|inactive|rejected|"
       r"problem\w*|issues?|trouble|hassle|scam|damaged?|broken|torn|crushed|missing|"
       r"fail(?:s|ed|ing)?|failure|leak\w*|declined|empty|zero balance|expired|rip off|"
       r"duplicates?|repeats?|same (?:item|thing|stuff|product)s?|too (?:small|big|large)")
POS = (r"easy|simple|quick\w*|fast|good|great|excellent|worth|perfect\w*|"
       r"reliable|prompt\w*|early|on time|intact|helpful|successful\w*|love[ds]?|"
       r"worked|works|fine|smooth\w*|immediately|hassle free|convenient|well")
REV = r"(?:nothing was|not|never|no|without|cannot|can't|couldn't|didn't|wasn't|don't|doesn't|isn't|unable to|won't)"
REVERSED = re.compile(r"\b" + REV + r"\s+(?:(?:a|any|very|so|even|really|that|be|able|to|as|the|get|my|been|was) ){0,3}"
                      r"(?:(?P<bad>" + NEG + r")|(?P<good>" + POS +
                      r"|receiv\w*|arriv\w*|use\w*|work\w*|redeem\w*|activat\w*|cancel\w*|fit\w*|deliver\w*|got|came|accept\w*|refund\w*))\b")
BAD = re.compile(r"\b(?:" + NEG + r")\b")
GOOD = re.compile(r"\b(?:" + POS + r")\b")


@lru_cache(None)
def requirements(category):
    return tuple(q for q, row in REQUESTS.items() if row["category"] == category)


@lru_cache(None)
def patterns(category, broad):
    return {q: re.compile(r"\b(?:" + RULES[q]["strict"] +
                          ("|" + RULES[q]["broad"] if broad else "") + r")\b")
            for q in requirements(category)}


def normalize(span):
    return " ".join(unicodedata.normalize("NFKC", span).lower().replace("’", "'")
                    .replace("-", " ").split())


def direction(s, negate=True):
    rev = list(REVERSED.finditer(s)) if negate else []
    if rev:
        s = REVERSED.sub(" ", s)
    positive = GOOD.search(s) or any(m["bad"] for m in rev)
    negative = BAD.search(s.replace("hassle free", "")) or any(m["good"] for m in rev)
    return ("mixed" if positive else "negative") if negative else ("positive" if positive else "neutral")


def claims(text, category, broad=False, negate=True):
    out = []
    for span in CLAUSE.split(text):
        s = normalize(span)
        if not s:
            continue
        for q, pattern in patterns(category, broad).items():
            if pattern.search(s):
                out.append(dict(requirement=q, direction=direction(s, negate), span=span.strip()))
    return out
