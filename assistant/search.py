import collections
import math
import re
import unicodedata

STOPWORDS = set(
    "a about an and any are as at be can could do does for from get had has have how i "
    "if in is it list me need of on or our please should tell that the their them there "
    "this to use was we what when where which who will with would you your".split()
)


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def terms(text, variants):
    normalized = (variants.get(word, word) for word in words(text))
    return {word for word in normalized if word not in STOPWORDS}


class DocumentSearch:
    def __init__(self, sections, variants):
        self.variants = variants
        self.sections = [
            (s, terms(s.heading, variants), terms(s.text, variants)) for s in sections
        ]
        self.frequencies = collections.Counter(
            token for _, headings, words in self.sections for token in headings | words
        )

    def find(self, question):
        query = terms(question, self.variants)
        if not query:
            return []
        minimum = max(2, math.ceil(len(query) / 2)) if len(query) > 1 else 1
        candidates = []
        for section, headings, words in self.sections:
            matches = query & (headings | words)
            if len(matches) < minimum:
                continue
            score = sum(
                (1.5 if term in headings else 1.0)
                / (1.0 + math.log(self.frequencies[term]))
                for term in matches
            )
            candidates.append((score, section))
        candidates.sort(key=lambda candidate: candidate[0], reverse=True)
        return [section for _, section in candidates[:3]]


class HybridSearch:
    """Combine two independent rankings so a keyword miss can still be retrieved."""

    def __init__(self, sections, keywords, embed):
        self.sections = sections
        self.keywords = keywords
        self.embed = embed
        self.vectors = []
        for start in range(0, len(sections), 8):
            batch = sections[start : start + 8]
            texts = [f"title: {s.file} / {s.heading} | text: {s.text}" for s in batch]
            self.vectors.extend(embed(texts))
        if len({len(vector) for vector in self.vectors}) != 1:
            raise ValueError("Inconsistent embedding dimensions.")

    def find(self, question):
        (query,) = self.embed([f"task: search result | query: {question}"])
        scores = [
            sum(x * y for x, y in zip(vector, query, strict=True))
            for vector in self.vectors
        ]
        semantic = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        # A chat model checks whether these candidate passages actually answer the question.
        ranks = collections.Counter()
        for rank, section in enumerate(self.keywords.find(question)):
            ranks[section] += 1 / (10 + rank)
        for rank, index in enumerate(semantic[:3]):
            ranks[self.sections[index]] += 1 / (10 + rank)
        return [section for section, _ in ranks.most_common(3)]
