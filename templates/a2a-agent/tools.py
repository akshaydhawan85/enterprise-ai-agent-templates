"""Tools this agent exposes as skills. Replace with your own."""


def word_count(text: str) -> dict:
    """Count the words in a piece of text."""
    return {"words": len(text.split())}


def summarize_list(items: list) -> dict:
    """Return the number of items and the first three."""
    return {"count": len(items), "preview": items[:3]}


TOOLS = {"word_count": word_count, "summarize_list": summarize_list}
