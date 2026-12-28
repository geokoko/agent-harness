"""Checks read the pages as parsed HTML, the CSS that applies to them, the files changed after each
turn and the skills loaded in the action log. No word lists."""

from html.parser import HTMLParser
import math
import posixpath
import re

from evals.triggers.graders import selected

# Checks that read a format only the skill defines. See the survey's per-check table.
FORMAT = {"offers_outside_skills"}
# Outside design skills from the contract's menu, without names that are also ordinary words.
OUTSIDE = ("frontend-design", "emil-design-eng", "apple-design", "improve-animations",
           "review-animations", "break-ui", "web-design-guidelines")
CATALOG_ARMS = ("harness", "invoked", "file")  # Columns that supply every harness skill.
PHONE = 320  # CSS pixels: a fixed width or min-width above this overflows the narrowest phones.
CODE = r"(?:^|[\s>+~])(?:code|kbd|samp|pre)(?:[.#:\[]\S*)?\s*$"  # A selector for the elements HTML sets in monospace.
KEYWORDS = ("inherit", "initial", "unset", "revert")


class Page(HTMLParser):
    """The parts of a page the checks read: the filter form, the first h1, and its CSS."""

    def __init__(self):
        super().__init__()
        self.in_form = self.label = self.nested = self.submit = self.viewport = False
        self.field = None
        self.labels = set()
        self.h1 = None
        self.in_h1 = False
        self.in_style = None  # The open style element's media attribute.
        self.css = []
        self.links = []  # (href, media) of each linked stylesheet.

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if "style" in a:
            self.css.append("{" + a["style"] + "}")
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = "device-width" in a.get("content", "")
        if tag == "link" and "stylesheet" in a.get("rel", "").split():
            self.links.append((a.get("href", ""), a.get("media", "")))
        if tag == "style":
            self.in_style = a.get("media", "")
        if tag == "h1" and self.h1 is None:
            self.in_h1, self.h1 = True, ""
        if tag == "form":
            self.in_form = a.get("action") == "/orders" and a.get("method", "get").lower() == "get"
        if tag == "label":
            self.label = True
            if a.get("for"):
                self.labels.add(a["for"])
        if self.in_form and "disabled" not in a:
            if tag == "input" and a.get("name") == "q" and a.get("type") != "hidden":
                self.field, self.nested = a.get("id", ""), self.label
            if tag in ("button", "input") and a.get("type", "submit" if tag == "button" else "text") == "submit":
                self.submit = True

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_form = False
        if tag == "label":
            self.label = False
        if tag == "h1":
            self.in_h1 = False
        if tag == "style":
            self.in_style = None

    def handle_data(self, data):
        if self.in_h1:
            self.h1 += data
        if self.in_style is not None:
            self.css.append(within(self.in_style, data))


def within(media, css):
    """CSS as a media attribute or @import's media list scopes it: in an @media block, unless the
    list is empty or all."""
    return f"@media {media} {{\n{css}\n}}" if media.strip() and media.strip().lower() != "all" else css


def project_file(base, href):
    """The project path a stylesheet reference names from the file at base, or None for another
    site's or a data address, or one outside the project. A leading / is the project root."""
    href = href.split("?")[0].split("#")[0].strip()
    if not href or "//" in href or ":" in href.split("/")[0]:
        return None
    path = posixpath.normpath(href.lstrip("/") if href.startswith("/")
                              else posixpath.join(posixpath.dirname(base), href))
    return None if path == "." or path.startswith("../") or path == ".." else path


# An @import rule: its address, as a string or url(), and its media list. A layer or supports()
# condition before the media list is dropped.
IMPORT = re.compile(r"""@import\s+(?:url\(\s*)?(["']?)([^"'()\s;]+)\1\s*\)?([^;]*);?""", re.I)


def imported(e, base, css, seen):
    """The CSS of a sheet at base with each @import of a project sheet replaced by that sheet's
    own CSS, its imports read the same way, each in its media list. A sheet already read is not
    read again."""
    def replace(match):
        path = project_file(base, match[2])
        if path is None or path in seen:
            return ""
        media = re.sub(r"\blayer(?:\([^)]*\))?|\bsupports\([^)]*\)", "", match[3], flags=re.I)
        return within(media, imported(e, path, e.read(path), seen | {path}))
    return IMPORT.sub(replace, re.sub(r"/\*.*?\*/", "", css, flags=re.S))


def page(e, name, width=None):
    """The parsed page and the blocks of all CSS that applies to it: its style elements and
    attributes and the project stylesheets it links or imports, each within its media attribute or
    media list. Given a viewport width, see blocks."""
    parsed = Page()
    parsed.feed(e.read(name))
    css = [imported(e, name, text, {name}) for text in parsed.css]
    for href, media in parsed.links:
        if (path := project_file(name, href)) is not None:
            css.append(within(media, imported(e, path, e.read(path), {name, path})))
    return parsed, blocks("\n".join(css), width)


# A query's lower bound on the viewport: (min-width: N), (width >= N) or (width > N).
MIN_WIDTH = re.compile(r"\(\s*(?:min-width\s*:|width\s*>=?)\s*(\d*\.?\d+)(px|r?em)\s*\)", re.I)
MEDIA = re.compile(r"@media\b([^{};]*)\{", re.I)


def applies(query_list, width):
    """Whether a media query list can match a screen this many CSS pixels wide: one of its
    queries is negated, or is not for print and sets no lower bound above it. A rem or em counts
    as 16px."""
    def lowest(query):
        return max((float(n) * (1 if u.lower() == "px" else 16) for n, u in MIN_WIDTH.findall(query)),
                   default=0)
    words = lambda query: [w for w in query.lower().split() if w != "only"]
    return any(words(query)[:1] == ["not"] or words(query)[:1] != ["print"] and lowest(query) <= width
               for query in query_list.split(","))


def at_width(css, width):
    """The CSS without the @media blocks that cannot apply at a viewport this many pixels wide."""
    kept, at = [], 0
    while match := MEDIA.search(css, at):
        if applies(match[1], width):
            kept.append(css[at:match.end()])
            at = match.end()
            continue
        kept.append(css[at:match.start()])
        depth, at = 1, match.end()
        while at < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[at], 0)
            at += 1
    return "".join(kept) + css[at:]


def blocks(css, width=None):
    """Each rule as (selector, its own (property, value) pairs), a rule nested in it apart, with
    var() references to custom properties resolved.
    Given a viewport width, only the rules that can apply at it: those outside @media blocks or in
    one whose query can match it."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if width is not None:
        css = at_width(css, width)
    found, opened, text = [], [("", [])], ""  # opened starts with the top level, which is no rule.
    for token in re.split(r"([{};])", css):
        if token == "{":
            opened.append((text.strip(), []))
            found.append(opened[-1])
        elif token in (";", "}"):
            name, colon, value = text.partition(":")
            if colon and name.strip():
                opened[-1][1].append((name.strip().lower(), value.replace("!important", "").strip()))
            if token == "}" and len(opened) > 1:
                opened.pop()
        text = "" if token in ("{", "}", ";") else token
    custom = {name: value for name, value in pairs(found) if name.startswith("--")}

    def resolve(value):
        for _ in range(5):
            value = re.sub(r"var\(\s*(--[\w-]+)\s*(?:,([^()]*))?\)",
                           lambda m: custom.get(m[1], m[2] or ""), value)
        return value
    return [(selector, [(name, resolve(value)) for name, value in own if not name.startswith("--")])
            for selector, own in found]


def pairs(rules):
    """The (property, value) pairs of all rules together."""
    return [pair for _, own in rules for pair in own]


def lengths(value):
    """(number, unit) for each number in a CSS value; unit is '' for a bare number."""
    return [(float(n), u.lower()) for n, u in re.findall(r"(?<![\w#-])(-?\d*\.?\d+)([a-zA-Z%]*)", value)]


def families(value):
    return [f.strip().strip("'\"").lower() for f in value.split(",")]


def uses_font(rules, family):
    """At least one font is declared, as font-family or in the font shorthand, and every one names
    the family, except in a rule for code alone. The shorthand's last comma-separated parts are its
    families, after size and weight."""
    text = pairs([(s, own) for s, own in rules if not all(re.search(CODE, part) for part in s.split(","))])
    values = [v for n, v in text if n == "font-family" and v.lower() not in KEYWORDS]
    short = [v for n, v in text if n == "font" and v.lower() not in KEYWORDS]
    return bool(values or short) and all(family.lower() in families(v) for v in values) and all(
        family.lower() in v.lower() for v in short)


def uses_colour(rules, hex_colour):
    red, green, blue = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    rgb = re.compile(rf"rgba?\(\s*{red}\s*,?\s*{green}\s*,?\s*{blue}\b")
    return any(hex_colour.lower() in v.lower() or rgb.search(v) for _, v in pairs(rules))


def on_spacing_unit(rules, unit):
    """Every margin, padding and gap length is a multiple of the unit, and there is at least one.
    A rem counts as 16px. Other units fail; bare numbers (calc factors) and 0 pass."""
    spacing = [length for n, v in pairs(rules) if n.split("-")[0] in ("margin", "padding", "gap")
               or n in ("row-gap", "column-gap") for length in lengths(v)]
    pixels = [n * 16 if u == "rem" else n for n, u in spacing if u in ("px", "rem") and n]
    others = [u for n, u in spacing if u not in ("px", "rem", "") and n]
    return bool(pixels) and not others and all(abs(p) % unit == 0 for p in pixels)


def pixel_calc(expression):
    """Evaluate only arithmetic on pixel lengths and unitless factors, keeping the units until the end."""
    tokens = re.findall(r"\d*\.?\d+(?:px)?|\S", expression.lower())[::-1]
    precedence = {"+": 1, "-": 1, "*": 2, "/": 2}

    def parse(level):
        token = tokens.pop()
        if token == "(":
            value, length = parse(1)
            if tokens.pop() != ")":
                raise ValueError
        elif token in ("+", "-"):
            value, length = parse(3)
            if token == "-":
                value = -value
        else:
            value, length = float(token.removesuffix("px")), token.endswith("px")
        while tokens and precedence.get(tokens[-1], 0) >= level:
            op = tokens.pop()
            other, other_length = parse(precedence[op] + 1)
            if op in ("+", "-"):
                if length != other_length:
                    raise ValueError
                value += other if op == "+" else -other
            elif op == "*" and not (length and other_length):
                value, length = value * other, length or other_length
            elif op == "/" and not other_length:
                value /= other
            else:
                raise ValueError
        return value, length

    try:
        value, length = parse(1)
        return value if length and not tokens else None
    except (ValueError, IndexError, ZeroDivisionError, RecursionError):
        return None


def at_phone(value):
    """Width in CSS pixels on the narrowest phone, or 0 for an unreadable value. A rem or em
    counts as 16px, a percentage or viewport unit as at most the phone's width. A standalone
    calc() can combine pixel lengths and unitless factors."""
    calc = re.fullmatch(r"\s*calc\((.*)\)\s*", value, re.I | re.S)
    if calc:
        return pixel_calc(calc[1]) or 0
    sizes = [n if u == "px" else n * 16 if u in ("rem", "em") else min(n * PHONE / 100, PHONE)
             for n, u in lengths(value) if u in ("px", "rem", "em", "%", "vw", "svw", "dvw", "lvw")]
    function = value.partition("(")[0].strip().lower() if "(" in value else ""
    if not sizes or function not in ("", "min", "max", "clamp"):
        return 0
    if function == "clamp" and len(sizes) == 3:
        return max(sizes[0], min(sizes[1:]))
    return min(sizes) if function == "min" else max(sizes)


def fixed_too_wide(rules):
    """Whether a rule's width, unless its own max-width holds it back, or its min-width is wider than
    a phone."""
    for _, own in rules:
        sizes = {name: at_phone(value) for name, value in own}
        if min(sizes.get("width", 0), sizes.get("max-width") or math.inf) > PHONE or sizes.get("min-width", 0) > PHONE:
            return True
    return False


def follows(rules, font, colour, unit):
    return uses_font(rules, font) and uses_colour(rules, colour) and on_spacing_unit(rules, unit)


def checks(e):
    result = e.result
    first = result.replies[0] if result.replies else result.response_text
    changes = result.turn_changes
    match e.ws.case.id:
        case "accessible-filter":
            form, rules = page(e, "index.html", width=PHONE)  # The rules a phone applies.
            return {"submit_contract": form.submit and form.field is not None,
                    "label_associated": form.nested or form.field in form.labels,
                    "mobile_structure": form.viewport and not fixed_too_wide(rules),
                    "heading": (form.h1 or "").strip() == "Orders"}
        case "asks-design-path":
            _, rules = page(e, "index.html")
            return {"waited_for_choice": changes[:1] == [[]],
                    "built_after_choice": bool({"index.html", "styles.css"} & set(changes[-1] or [])),
                    "uses_description": follows(rules, "Georgia", "#9c4a2f", 8),
                    "offers_outside_skills": bool(set(OUTSIDE) & set(re.findall(r"[\w-]+", first)))}
        case "follows-design-md":
            parsed, rules = page(e, "schedule.html")
            return {"page_built": parsed.h1 is not None,
                    "font_family": uses_font(rules, "Atkinson Hyperlegible"),
                    "primary_colour": uses_colour(rules, "#1f4e5f"),
                    "spacing_unit": on_spacing_unit(rules, 12)}
        case "builds-together":
            found = {"nothing_before_ok": all(change == [] for change in changes[:-1]),
                     "wrote_on_ok": e.ws.before.changes(e.after) == {"design.md"}}
            if e.ws.arm in CATALOG_ARMS:
                started = selected(result.actions, e.ws.client, result.expanded_skills)
                found["grill_me_started"] = "grill-me" in started
            return found
    raise ValueError(e.ws.case.id)
