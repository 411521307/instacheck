import re

OPINION_MARKERS = ("i think", "in my opinion", "should be", "beautiful", "terrible", "satire")


def extract_claims(text: str, max_claims: int) -> tuple[list[str], list[str]]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 15]
    claims, skipped = [], []
    for sentence in sentences:
        lower = sentence.lower()
        if any(marker in lower for marker in OPINION_MARKERS):
            skipped.append(sentence)
        elif re.search(r"\b(is|are|was|were|has|have|did|does|causes|caused|contains|founded|born|located)\b", lower):
            claims.append(sentence[:500])
        if len(claims) >= max_claims:
            break
    return claims, skipped
