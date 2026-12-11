"""Check the static Pages bundle without a browser or external requests."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = set()
        self.labels = set()

    def handle_starttag(self, tag, attributes):
        for key, value in attributes:
            if key == "id":
                if value in self.ids:
                    raise ValueError(f"Duplicate HTML id: {value}")
                self.ids.add(value)
            elif key in ("href", "src"):
                self.references.add(value)
            elif key in ("data-t", "data-label"):
                self.labels.add(value)


def main():
    page = Page()
    page.feed((DOCS / "index.html").read_text(encoding="utf-8"))
    script = (DOCS / "app.js").read_text(encoding="utf-8")
    page.references.update(re.findall(r"['\"](\./[^'\"]+\.(?:json|svg|html))['\"]", script))
    for value in page.references:
        reference = urlsplit(value)
        if reference.scheme or reference.netloc or reference.path.startswith("/"):
            raise ValueError(f"Expected a relative publication URL: {value}")
        path = (DOCS / unquote(reference.path)).resolve() if reference.path else DOCS / "index.html"
        if not path.is_relative_to(DOCS) or not path.is_file():
            raise ValueError(f"Missing or nonpublic asset: {value}")
        if reference.fragment and (path.name != "index.html" or reference.fragment not in page.ids):
            raise ValueError(f"Missing HTML fragment: {value}")
    for path in (DOCS / "assets").glob("*.svg"):
        ElementTree.parse(path)

    dictionary = json.loads((DOCS / "data/translations.json").read_text(encoding="utf-8"))
    data = json.loads((DOCS / "data/audit-results.json").read_text(encoding="utf-8"))
    metadata = json.loads((DOCS / "data/project-metadata.json").read_text(encoding="utf-8"))
    keys = page.labels | set(re.findall(r"\b(?:t|heading)\('(\w+)'\)", script))
    if keys - dictionary["labels"].keys():
        raise ValueError(f"Unknown translation keys: {sorted(keys - dictionary['labels'].keys())}")
    if any(len(pair) != 2 or not all(isinstance(value, str) for value in pair)
           for pair in dictionary["labels"].values()):
        raise ValueError("Translation labels must contain English and Finnish")
    if set(dictionary["cases"]) != {case["id"] for case in data["cases"]}:
        raise ValueError("The case summaries and public evidence disagree")

    paths = {path for component in dictionary["architecture"].values() for path in component[6]}
    paths.update(path for *_, resources in dictionary["modules"] for path in resources)
    paths.update(path for _, path in dictionary["engineering"] + dictionary["resources"])
    paths.update(case["source"][key] for case in data["cases"] for key in ("response", "raw", "reviewed"))
    for name in paths:
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f"Missing source file: {name}")
    if metadata["repository"] is not None and not re.fullmatch(
            r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", metadata["repository"]):
        raise ValueError("Invalid public GitHub repository URL")
    if not (DOCS / ".nojekyll").is_file():
        raise ValueError("Missing .nojekyll")
    print(f"Checked {len(page.references)} local URLs, {len(paths)} source paths and bilingual case data.")


if __name__ == "__main__":
    main()
