"""Check the static Pages bundle without a browser or external requests."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PUBLIC_FILES = {
    ".nojekyll", "LICENSE.txt", "index.html", "styles.css", "app.js", "policy.js", "v2.js",
    "assets/architecture.svg", "assets/favicon.svg", "data/audit-results.json", "data/project-metadata.json",
    "data/translations.json", "data/v2.json", "reports/index.html", "reports/index.json",
    "overview.js", "data/scenarios.json", "executive-summary.html", "executive.css",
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


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_scenarios(data):
    scenarios = read_json(DOCS / "data/scenarios.json")
    schema = read_json(ROOT / "schemas/citizen-scenarios.schema.json")
    Draft202012Validator(schema).validate(scenarios)
    if len({item["id"] for item in scenarios}) != len(scenarios):
        raise ValueError("Duplicate citizen scenario")
    fixtures = {
        kind: {item["id"]: item["input"] for item in read_json(ROOT / path)["cases"] if "input" in item}
        for kind, path in {
            "synthetic": "evaluation/synthetic-feedback-cases.json",
            "benchmark": "evaluation/benchmark/fixtures-v1.json",
        }.items()
    }
    recorded = {item["id"]: item["feedback"] for item in data["cases"]}
    if sum(bool(item["recorded"]) for item in scenarios) != 1:
        raise ValueError("Exactly one citizen scenario must summarize the recorded A03 response")
    municipal_notes = (ROOT / "knowledge/municipal-feedback-policy.md").read_text(encoding="utf-8")
    for item in scenarios:
        feedback = item["feedback"][1]
        if fixtures[item["fixture"]].get(item["reference"]) != feedback:
            raise ValueError(f"Unmatched synthetic input: {item['id']}")
        if item["recorded"] and (item["reference"] != "T01" or recorded.get(item["recorded"]) != feedback):
            raise ValueError(f"Unmatched recorded example: {item['id']}")
        if (item["source"] == "municipal") != bool(item["sourceId"]):
            raise ValueError(f"Inconsistent source reference: {item['id']}")
        if any(f"- {source} " not in municipal_notes for source in (item["sourceId"] or "").split("/") if source):
            raise ValueError(f"Unknown municipal source: {item['id']}")


def main():
    actual = {path.relative_to(DOCS).as_posix() for path in DOCS.rglob("*") if path.is_file()}
    if actual != PUBLIC_FILES or any(path.is_symlink() for path in DOCS.rglob("*")):
        raise ValueError(f"Unexpected public bundle contents: {sorted(actual ^ PUBLIC_FILES)}")
    pages = {}
    for filename in ("index.html", "executive-summary.html", "reports/index.html"):
        path = DOCS / filename
        pages[path] = Page()
        pages[path].feed(path.read_text(encoding="utf-8"))
    page = pages[DOCS / "index.html"]
    scripts = [path.read_text(encoding="utf-8") for path in DOCS.glob("*.js")]
    script = "\n".join(scripts)
    page.references.update(re.findall(r"['\"](\./[^'\"]+\.(?:js|json|svg|html))['\"]", script))
    local_urls = 0
    for source, parsed in pages.items():
        for value in parsed.references:
            if re.fullmatch(r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", value):
                continue
            reference = urlsplit(value)
            if reference.scheme or reference.netloc or reference.path.startswith("/"):
                raise ValueError(f"Expected a relative publication URL: {value}")
            path = (source.parent / unquote(reference.path)).resolve() if reference.path else source
            if not path.is_relative_to(DOCS) or not path.is_file():
                raise ValueError(f"Missing or nonpublic asset: {value}")
            if reference.fragment and (path not in pages or reference.fragment not in pages[path].ids):
                raise ValueError(f"Missing HTML fragment: {value}")
            local_urls += 1
    for path in (DOCS / "assets").glob("*.svg"):
        ElementTree.parse(path)

    dictionary = json.loads((DOCS / "data/translations.json").read_text(encoding="utf-8"))
    data = json.loads((DOCS / "data/audit-results.json").read_text(encoding="utf-8"))
    supplement = json.loads((DOCS / "data/v2.json").read_text(encoding="utf-8"))
    reports = pages[DOCS / "reports/index.html"]
    for entry in supplement["documentation"]:
        reference = urlsplit(entry["summary"])
        if reference.path != "./reports/index.html" or reference.fragment not in reports.ids:
            raise ValueError(f"Missing report section: {entry['id']}")
    metadata = json.loads((DOCS / "data/project-metadata.json").read_text(encoding="utf-8"))
    keys = page.labels | set(re.findall(r"\b(?:t|heading)\('(\w+)'\)", script))
    keys.update(key + "Provenance" for key, *_ in dictionary["modules"])
    keys.update(("hideGuidance", "showGuidance", "employeeTitle", "guidanceTitle", "recordedLabel",
                 "illustrativeLabel", "benchmarkLink", "syntheticLink", "guidanceShown", "guidanceHidden",
                 "nextAction", "identified", "serviceChannel", "missingDetails", "possibleRisks", "humanReview"))
    if keys - dictionary["labels"].keys():
        raise ValueError(f"Unknown translation keys: {sorted(keys - dictionary['labels'].keys())}")
    if any(not isinstance(pair, list) or len(pair) != 2
           or not all(isinstance(value, str) for value in pair)
           or (key != "feedbackTranslation" and not all(value.strip() for value in pair))
           for key, pair in dictionary["labels"].items()):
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
    paths.update(("knowledge/municipal-feedback-policy.md", "knowledge/classification-rules.md",
                  "evaluation/benchmark/fixtures-v1.json", "evaluation/synthetic-feedback-cases.json"))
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
    check_scenarios(data)
    print(f"Checked {local_urls} local URLs, {len(paths)} source paths, bilingual labels and 6 citizen scenario references.")


if __name__ == "__main__":
    main()
