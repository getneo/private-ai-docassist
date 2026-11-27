import http.client
import re


def answer_question(search, question, generate=None, context=""):
    # Only expand terms explicitly defined in this folder and present in the question.
    expansions = []
    for line in context.splitlines():
        alias, separator, meaning = line.partition("=")
        alias = alias.strip()
        if (
            separator
            and alias
            and meaning.strip()
            and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", question, re.IGNORECASE)
        ):
            expansions.append(meaning.strip())
    query = " ".join([question, *expansions])
    matches = search.find(query)
    if not matches:
        return {
            "state": "empty",
            "answer": "I couldn’t find a matching answer in these documents. Check the source folder or try the terms used in the original document.",
            "sources": [],
        }
    if generate is None:
        return {
            "state": "excerpt",
            "answer": matches[0].text,
            "sources": [s.as_source() for s in matches],
        }
    try:
        answer, cited = generate(question, matches, context=context)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OSError,
        http.client.HTTPException,
    ):
        return {
            "state": "error",
            "answer": "The local model could not return a usable answer. Check that Ollama is running and the selected local chat model is installed. You can still inspect these excerpts.",
            "sources": [s.as_source() for s in matches],
        }
    if answer is None:
        return {
            "state": "empty",
            "answer": "Search found the passages below, but the local model could not answer from them. Open the passages to see what was retrieved.",
            "sources": [s.as_source() for s in matches],
        }
    return {
        "state": "generated",
        "answer": answer,
        "sources": [s.as_source() for s in cited],
    }
