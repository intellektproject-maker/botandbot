import re

import nh3

TAGS = {"p", "br", "h2", "h3", "h4", "strong", "b", "em", "i", "u", "s", "a", "ul", "ol", "li", "blockquote", "code", "pre", "img", "table", "thead", "tbody", "tr", "th", "td", "hr"}
ATTRS = {"a": {"href", "title"}, "img": {"src", "alt", "width", "height"}, "th": {"colspan"}, "td": {"colspan"}, "code": {"class"}}


def html(value: str) -> str:
    return nh3.clean(value or "", tags=TAGS, attributes=ATTRS, url_schemes={"http", "https", "mailto", "tel"}, link_rel="noopener nofollow")


def slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower().replace("+", "-plus"))).strip("-")[:120] or "item"
