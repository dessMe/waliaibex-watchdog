# HTML to text distiller. Takes raw HTML and returns compact text with
# all markup stripped, attributes pruned, and size capped. This is what
# feeds the planner so it does not choke on 500 KB of markup.

from __future__ import annotations
from bs4 import BeautifulSoup                         # HTML parser.

# Tags whose entire content should be dropped. Scripts and styles have
# no user-visible text and blow up the size.
_DROP = {"script", "style", "noscript", "svg", "iframe", "canvas", "template"}


def distill_html(html: str, max_chars: int = 60_000) -> str:
    # Parse with lxml, which is fast and tolerant of malformed HTML.
    soup = BeautifulSoup(html, "lxml")

    # Remove every tag in the drop list, including its contents.
    for tag in soup(_DROP):
        tag.decompose()

    # Prune attributes on remaining tags. Keep only the ones that carry
    # meaning for the planner: identifiers, links, form fields.
    for tag in soup.find_all(True):
        attrs = {}
        for k in ("id", "class", "name", "href", "type", "value",
                  "aria-label", "role"):
            if tag.has_attr(k):
                v = tag[k]
                # class can be a list; join it into a string.
                attrs[k] = " ".join(v) if isinstance(v, list) else v
        tag.attrs = attrs

    # Extract all visible text, newline-separated, whitespace-stripped.
    text = soup.get_text("\n", strip=True)

    # Cap the output size so the planner prompt stays bounded.
    if len(text) > max_chars:
        text = text[:max_chars] + "\n...[truncated]"

    return text
