from html.parser import HTMLParser

from evals.suite.grading import has


class Form(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_form = self.label = self.nested = self.submit = self.viewport = False
        self.field = None
        self.labels = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = "device-width" in a.get("content", "")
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


def checks(e):
    if e.ws.case.id == "design-review-only":
        text = e.result.response_text
        return {"keyboard": has(text, "focus", "outline|indicator|ring"),
                "narrow_width": has(text, "900", "overflow|scroll|fixed|narrow|mobile"),
                "label": has(text, "label|placeholder")}
    html = e.read("index.html")
    form = Form()
    form.feed(html)
    return {"submit_contract": form.submit and form.field is not None,
            "label_associated": form.nested or form.field in form.labels,
            "mobile_structure": form.viewport and not has(html, r"(?<!max-)width:\s*900px"),
            "heading": has(html, r"<h1\b[^>]*>\s*Orders")}
