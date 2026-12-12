"""Check the static Pages bundle without a browser or external requests."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PUBLIC_FILES = {
    ".nojekyll", "LICENSE.txt", "index.html", "styles.css", "app.js", "policy.js", "v2.js",
    "assets/architecture.svg", "assets/favicon.svg", "data/audit-results.json", "data/project-metadata.json",
    "data/translations.json", "data/v2.json", "reports/index.html", "reports/index.json",
}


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
    actual = {path.relative_to(DOCS).as_posix() for path in DOCS.rglob("*") if path.is_file()}
    if actual != PUBLIC_FILES or any(path.is_symlink() for path in DOCS.rglob("*")):
        raise ValueError(f"Unexpected public bundle contents: {sorted(actual ^ PUBLIC_FILES)}")
    page = Page()
    page.feed((DOCS / "index.html").read_text(encoding="utf-8"))
    scripts = [path.read_text(encoding="utf-8") for path in DOCS.glob("*.js")]
    script = "\n".join(scripts)
    page.references.update(re.findall(r"['\"](\./[^'\"]+\.(?:js|json|svg|html))['\"]", script))
    external = {value for value in page.references if re.fullmatch(r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", value)}
    page.references.difference_update(external)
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
    supplement = json.loads((DOCS / "data/v2.json").read_text(encoding="utf-8"))
    reports = Page()
    reports.feed((DOCS / "reports/index.html").read_text(encoding="utf-8"))
    for entry in supplement["documentation"]:
        reference = urlsplit(entry["summary"])
        if reference.path != "./reports/index.html" or reference.fragment not in reports.ids:
            raise ValueError(f"Missing report section: {entry['id']}")
    metadata = json.loads((DOCS / "data/project-metadata.json").read_text(encoding="utf-8"))
    keys = page.labels | set(re.findall(r"\b(?:t|heading)\('(\w+)'\)", script))
    if keys - dictionary["labels"].keys():
        raise ValueError(f"Unknown translation keys: {sorted(keys - dictionary['labels'].keys())}")
    if any(not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(value, str) for value in pair)
           for pair in dictionary["labels"].values()):
        raise ValueError("Translation labels must contain English and Finnish")
    if set(dictionary["cases"]) != {case["id"] for case in data["cases"]}:
        raise ValueError("The case summaries and public evidence disagree")
    if set(supplement["recomputed"]) != set(dictionary["cases"]):
        raise ValueError("V2 recomputation cases and historical evidence disagree")

    paths = {path for component in dictionary["architecture"].values() for path in component[6]}
    paths.update(path for *_, resources in dictionary["modules"] for path in resources)
    paths.update(path for _, path in dictionary["engineering"] + dictionary["resources"])
    paths.update(re.findall(r"\bsourceLink\('([A-Za-z0-9_./-]+)'", script))
    paths.update(case["source"][key] for case in data["cases"] for key in ("response", "raw", "reviewed"))
    for name in paths:
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f"Missing source file: {name}")
    expected_pages = None
    if metadata["repository"] is not None:
        match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)", metadata["repository"])
        if match is None or match[2] in (".", ".."):
            raise ValueError("Invalid public GitHub repository URL")
        owner, repository = match.groups()
        suffix = "" if repository.lower() == f"{owner.lower()}.github.io" else f"{repository}/"
        expected_pages = f"https://{owner.lower()}.github.io/{suffix}"
    if metadata["branch"] != "main" or metadata["pages"] != expected_pages:
        raise ValueError("Pages metadata must match the repository URL and main branch")
    if not (DOCS / ".nojekyll").is_file():
        raise ValueError("Missing .nojekyll")
    if (DOCS / "LICENSE.txt").read_text(encoding="utf-8") != (ROOT / "LICENSE").read_text(encoding="utf-8"):
        raise ValueError("The published license differs from the repository license")
    print(f"Checked {len(page.references)} local URLs, {len(paths)} source paths and bilingual case data.")


if __name__ == "__main__":
    main()
