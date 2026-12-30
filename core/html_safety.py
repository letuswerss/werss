from urllib.parse import urlparse

from bs4 import BeautifulSoup


ALLOWED_TAGS = {
    "a", "abbr", "article", "b", "blockquote", "br", "caption", "code",
    "col", "colgroup", "dd", "del", "details", "div", "dl", "dt", "em",
    "figcaption", "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
    "i", "img", "li", "ol", "p", "pre", "section", "small", "span",
    "strong", "sub", "summary", "sup", "table", "tbody", "td", "tfoot",
    "th", "thead", "tr", "u", "ul", "video", "source",
}
DANGEROUS_TAGS = {"script", "style", "iframe", "object", "embed", "link", "meta", "base"}
URL_ATTRIBUTES = {"href", "src", "poster", "action", "formaction", "xlink:href"}


def sanitize_html(value) -> str:
    """清理外部文章 HTML，移除可执行标签、事件属性与危险 URL。"""
    if value is None:
        return ""
    soup = BeautifulSoup(str(value), "html.parser")

    for tag in list(soup.find_all(True)):
        if tag.name.lower() in DANGEROUS_TAGS:
            tag.decompose()
            continue
        if tag.name.lower() not in ALLOWED_TAGS:
            tag.unwrap()
            continue

        for attr in list(tag.attrs):
            lower_attr = attr.lower()
            if lower_attr.startswith("on") or lower_attr in {"srcdoc", "formaction"}:
                del tag.attrs[attr]
                continue
            if lower_attr in URL_ATTRIBUTES:
                raw = tag.attrs[attr]
                url = " ".join(raw) if isinstance(raw, list) else str(raw)
                compact = "".join(url.split()).lower()
                if compact.startswith(("javascript:", "vbscript:", "file:", "data:text/html")):
                    del tag.attrs[attr]
                    continue
                parsed = urlparse(url)
                if parsed.scheme and parsed.scheme.lower() not in {"http", "https", "mailto", "tel"}:
                    del tag.attrs[attr]

        if "style" in tag.attrs:
            style = str(tag.attrs["style"]).lower()
            if any(token in style for token in ("javascript:", "expression(", "@import", "behavior:")):
                del tag.attrs["style"]

    return str(soup)
