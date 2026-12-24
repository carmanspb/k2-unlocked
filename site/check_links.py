"""Check generated local paths, image references, and anchors."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.anchors = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                self.anchors.add(value)
            if name in {"href", "src"} and value:
                self.links.append(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    root = parser.parse_args().output.resolve()
    pages = {}
    for file in root.rglob("*.html"):
        page = Page()
        page.feed(file.read_text())
        pages[file] = page
    if not pages:
        raise SystemExit("No generated website pages found")
    failures = []
    for file, page in pages.items():
        for link in page.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            if url.path.startswith("/"):
                target = (root / unquote(url.path.lstrip("/"))).resolve()
            else:
                target = (file.parent / unquote(url.path)).resolve() if url.path else file
            if target.is_dir():
                target /= "index.html"
            if not target.is_relative_to(root) or not target.is_file():
                failures.append(f"{file.name}: missing target {link}")
            elif url.fragment and target in pages and unquote(url.fragment) not in pages[target].anchors:
                failures.append(f"{file.name}: missing anchor {link}")
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Verified local links, images and anchors across {len(pages)} pages.")


if __name__ == "__main__":
    main()
