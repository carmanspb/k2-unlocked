"""Build the numbered K2 documentation sources with Zensical."""
import argparse
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"
CONTENT = SOURCE / "content"
GET_K2_UNLOCKED = CONTENT / "get-k2-unlocked"
FEATURES = CONTENT / "features"
COMPATIBILITY = CONTENT / "compatibility"
GUIDE_ROUTES = {
    "first-print": "walkthrough-first-print",
    "multicolor": "walkthrough-multicolor",
    "registration": "walkthrough-registration",
    "package-update": "walkthrough-package-update",
    "wizard-recovery": "walkthrough-wizard-recovery",
    "cartographer-calibration": "walkthrough-cartographer",
    "print-watch": "walkthrough-print-watch",
}

HOME = CONTENT / "home/Home.md"
HOME_ANCHORS = {
    "guides": "walkthroughs",
    "why-i-built-k2-unlocked": "why",
    "supporting-k2-unlocked": "supporting",
    "need-help": "help",
}
MARKDOWN_LINK = re.compile(r"\]\(([^\s()]+)\)")
HEADING = re.compile(r"(?m)^(#{1,6}) +(.+)$")
ALERT = re.compile(r"(?m)^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*\n((?:^>[^\n]*(?:\n|$))*)")


def numbered_entries(paths):
    entries = []
    prefixes = set()
    for path in paths:
        label = path.stem if path.is_file() else path.name
        match = re.fullmatch(r"(\d{2,})-([a-z0-9]+(?:-[a-z0-9]+)*)", label)
        if not match:
            raise ValueError(f"Expected a numbered name such as 01-{label}: {path}")
        number = int(match[1])
        if number in prefixes:
            raise ValueError(f"Duplicate order number {match[1]} in {path.parent}")
        prefixes.add(number)
        entries.append((number, match[2], path))
    return [(slug, path) for _, slug, path in sorted(entries)]


def section_sources(folder, aliases=None):
    overview = folder / "overview.md"
    entries = numbered_entries(p for p in folder.glob("*.md") if p != overview)
    return {source: (aliases or {}).get(slug, slug) for slug, source in entries}


def overview_links(markup, overview):
    """Use the same Markdown heading IDs as the rendered overview."""
    from markdown import Markdown

    parser = Markdown(extensions=["fenced_code", "attr_list", "toc"],
                      extension_configs={"toc": {"toc_depth": "2-2"}})
    parser.convert(markup)
    return "\n".join(
        f"- [{heading['name']}]({overview}#{heading['id']})"
        for heading in parser.toc_tokens
    )


def feature_sources():
    sources = {}
    children = {}
    for component, folder in numbered_entries(path for path in FEATURES.iterdir() if path.is_dir()):
        overview = folder / "overview.md"
        if not overview.is_file():
            raise ValueError(f"Add overview.md to {folder}")
        sources[overview] = component
        children[component] = []
        for route, source in numbered_entries(path for path in folder.glob("*.md") if path != overview):
            sources[source] = route
            children[component].append(route)
    return sources, children


def title(source):
    match = re.search(r"(?m)^# (.+)$", source.read_text())
    if not match:
        raise ValueError(f"Missing H1 in {source.relative_to(ROOT)}")
    return match[1]


def toml(value):
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{toml(key)} = {toml(item)}" for key, item in value.items()) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml, value)) + "]"
    return json.dumps(value, ensure_ascii=False)


def relative_path(target, origin):
    return quote(Path(os.path.relpath(target, origin)).as_posix())


def render_source(source, staged, routes, read_dir):
    markup = source.read_text()

    def link(match):
        url = urlsplit(match[1])
        if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
            return match[0]
        target = (source.parent / unquote(url.path)).resolve()
        fragment = f"#{url.fragment}" if url.fragment else ""
        if target in routes:
            path = relative_path(Path(routes[target]), staged.parent)
        elif target.is_file() and target.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}:
            if target.is_relative_to(CONTENT / "images"):
                asset = Path("media/docs/user") / target.relative_to(CONTENT)
            elif target.is_relative_to(CONTENT):
                asset = Path("media/docs") / target.relative_to(CONTENT)
            else:
                asset = Path("media") / target.relative_to(ROOT)
            destination = read_dir / asset
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(target, destination)
            path = relative_path(asset, staged.parent)
        else:
            path = "https://github.com/carmanspb/k2-unlocked/blob/main/" + quote(target.relative_to(ROOT).as_posix())
        return f"]({path}{fragment})"

    def admonition(match):
        kind = match[1].lower()
        body = "\n".join("    " + re.sub(r"^> ?", "", line) + "  " for line in match[2].splitlines())
        return f'!!! {kind}\n{body}\n'

    def process(block):
        block = MARKDOWN_LINK.sub(link, block)
        if source == HOME:
            block = re.sub(r"(?m)^# (!\[.*\]\(.*\))$", r"# \1 {.homepage-banner}", block)
            block = re.sub(r"(?m)^(> [^\n]+)$", r"\1  ", block)
        return ALERT.sub(admonition, block)

    # Keep copyable shell snippets unchanged.
    blocks = re.split(r"(?ms)(^\s*```[^\n]*\n.*?^\s*```[ \t]*$)", markup)
    markup = "".join(block if i % 2 else process(block) for i, block in enumerate(blocks))
    if source == HOME:
        markup = '<span id="home"></span>\n\n' + markup

        def home_anchor(match):
            heading = match[2]
            slug = re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
            if match[1] == "##" and slug in HOME_ANCHORS:
                return f"{match[0]} {{#{HOME_ANCHORS[slug]}}}"
            return match[0]

        markup = HEADING.sub(home_anchor, markup)
    return markup


def redirect(output, old, destination, fragments=None):
    html = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Page moved</title>'
    if fragments:
        html += (
            "<script>const routes=" + json.dumps(fragments)
            + "; const hash=location.hash; location.replace(Object.hasOwn(routes,hash)?routes[hash]:"
            + json.dumps(destination) + "+hash);</script>"
        )
    else:
        html += f'<script>location.replace({json.dumps(destination)}+location.hash);</script>'
    html += f'<a href="{escape(destination)}">Open the current page</a></html>'
    (output / old).write_text(html)


def customize_pages(output, licenses):
    """Add the footer link and version the assets that control the header."""
    assets = ("assets/styles/zensical-k2.css", "assets/js/nav-icons.js", "assets/js/header-status.js", "assets/js/page-outline.js", "assets/js/image-preview.js")
    revisions = {asset: sha256((output / asset).read_bytes()).hexdigest()[:12] for asset in assets}
    footer_row = re.compile(r'<div class="md-footer-meta__inner md-grid">')
    for page in output.rglob("*.html"):
        parent = page.relative_to(output).parent
        licenses_href = escape(relative_path(licenses, parent))
        link = f'<a class="k2-footer-license" href="{licenses_href}">Licenses &amp; Credits</a>\n'
        html, inserted = footer_row.subn(lambda match: match[0] + "\n" + link, page.read_text())
        if inserted != 1:
            raise ValueError(f"Expected one Zensical footer row in {page.relative_to(output)}")
        for asset, revision in revisions.items():
            html = html.replace(f'{asset}"', f'{asset}?v={revision}"')
        page.write_text(html)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--project", type=Path, help="Keep staged Markdown and the generated zensical.toml here")
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or output == SOURCE or output.is_relative_to(SOURCE):
        parser.error("Use a separate site output directory")
    return args, output


def printer_badge_attributes(value):
    colors = {"green": "supported", "yellow": "yellow", "orange": "limited", "red": "pending"}
    value = value.lower()
    if value in colors:
        return f'class="k2-status-tag k2-status-{colors[value]}"'

    match = re.fullmatch(r"(100|[0-9]{1,2})\s+([a-z]+)\s+([a-z]+)", value)
    if not match or match[2] not in colors or match[3] not in colors:
        raise ValueError(f"Invalid badge color {value!r} in Printer-support.md. Use a color or a split such as '70 green yellow'.")
    percent, bottom, top = match.groups()
    return (f'class="k2-status-tag k2-status-split" style="--k2-badge-fill: {percent}%; '
            f'--k2-badge-bottom: var(--k2-badge-{bottom}); --k2-badge-top: var(--k2-badge-{top})"')


def printer_support_rows(routes):
    source = COMPATIBILITY / "Printer-support.md"
    support_table = re.search(
        r"(?m)^\| Printer \| Status \| What has been tested \| Badge color \|\n(?:^\|[^\n]+\|\n)+",
        source.read_text(),
    )
    if not support_table:
        raise ValueError("Missing printer support table in Printer-support.md")
    model_rows = []
    for row in support_table[0].splitlines():
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) == 4 and cells[0] not in {"Printer", "---"}:
            model, label = map(escape, cells[:2])
            description = cells[2]
            hardware_link = re.search(r"\s+\[([^\]]+)\]\(([^\s()]+)\)$", description)
            if hardware_link:
                text, target = hardware_link.groups()
                href = Path(routes[source.with_name(target)]).with_suffix(".html").as_posix()
                description = f'{escape(description[:hardware_link.start()])} <a href="{escape(href)}">{escape(text)}</a>'
            else:
                description = escape(description)
            badge = printer_badge_attributes(cells[3])
            model_rows.append(
                f'<li class="k2-model-row"><strong>{model}</strong>'
                f'<span {badge}>{label}</span>'
                f'<p>{description}</p></li>'
            )
    return model_rows


def page_sources(feature_files, sections, installation_pages):
    sources = {**feature_files, HOME: "home",
               COMPATIBILITY / "Printer-compatibility.md": "printer-compatibility",
               COMPATIBILITY / "K2-Plus-hardware.md": "k2-plus-hardware",
               COMPATIBILITY / "K2-Pro-hardware.md": "k2-pro-hardware",
               COMPATIBILITY / "K2-hardware.md": "k2-hardware",
               COMPATIBILITY / "Compatibility-dropdown.md": "compatibility-dropdown",
               HOME.with_name("Release-versions.md"): "release-versions",
               HOME.with_name("Development.md"): "development",
               HOME.with_name("Want-to-help.md"): "want-to-help",
               HOME.with_name("Licenses-and-credits.md"): "licenses-and-credits",
               **{source: route for route, source in installation_pages}}
    for section, files in sections.items():
        sources[CONTENT / section / "overview.md"] = section
        sources.update(files)
    return sources


def page_layout(sources, components, sections):
    route_sources = {}
    for source, route in sources.items():
        if route in route_sources:
            first = route_sources[route].relative_to(ROOT)
            raise ValueError(f"Duplicate page URL {route}.html: {first} and {source.relative_to(ROOT)}")
        route_sources[route] = source
    overviews = {*components, *sections}
    keys = {route: (f"features/{route}/index.md" if route in components else
                    f"{route}/index.md" if route in overviews else
                    "index.md" if route == "home" else f"{route}.md")
            for route in sources.values()}
    routes = {source: keys[route] for source, route in sources.items()}
    titles = {route: title(source) for source, route in sources.items() if source != HOME}
    return keys, routes, titles


def site_navigation(keys, titles, components, sections, installation_pages):
    navigation = [
        {"Home": "index.md"},
        {"Will it work on my printer?": [
            {"Overview": keys["printer-compatibility"]}, keys["k2-plus-hardware"],
            keys["k2-pro-hardware"], keys["k2-hardware"],
        ]},
        {"Get K2 Unlocked": [keys[route] for route, _ in installation_pages]},
        {"How to update": keys["updates"].removesuffix(".md") + ".html#updating-k2-unlocked"},
        {"Features": ["features/index.md", *[
            {titles[component]: [keys[component], *[keys[route] for route in children]]}
            for component, children in components.items()
        ]]},
        *[{label: [keys[section], *[keys[route] for route in sections[section].values()]]}
          for section, label in (("guides", "Guides"), ("faq", "FAQ"))],
        {"Development": keys["development"]},
        {"Request a feature": keys["want-to-help"].removesuffix(".md") + ".html#request-a-feature"},
        {"Want to help?": keys["want-to-help"]},
    ]
    return navigation


def stage_content(project, sources, keys, routes, titles, components, sections, model_rows):
    def links(children, page):
        return "\n".join(
            f"- [{titles[route]}]({relative_path(Path(keys[route]), Path(page).parent)})" for route in children
        )

    read_dir = project / "read"
    read_dir.mkdir()
    shutil.copytree(SOURCE / "assets", read_dir / "assets")
    shutil.copyfile(ROOT / "assets/banner.png", read_dir / "banner.png")
    for source, route in sources.items():
        page = Path(keys[route])
        markup = render_source(source, page, routes, read_dir)
        if route in {"printer-compatibility", "compatibility-dropdown"}:
            markup = markup.replace("{{printer-support}}",
                                    '<ul id="printer-support" class="k2-status-list k2-owner-models">\n'
                                    + "\n".join(model_rows) + "\n</ul>")
        if route in components:
            markup += "\n\n" + links(components[route], page) + "\n"
        if route in sections:
            markup += "\n\n" + links(sections[route].values(), page) + "\n"
        destination = read_dir / page
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(markup)
    write_features_index(read_dir, keys, titles, components, links)


def write_features_index(read_dir, keys, titles, components, links):
    index = ["# Features"]
    for component, children in components.items():
        page = Path("features/index.md")
        overview = relative_path(Path(keys[component]), page.parent)
        entries = links(children, page)
        if not children:
            markup = (read_dir / keys[component]).read_text()
            entries = overview_links(markup, overview)
        index.extend((f"## [{titles[component]}]({overview}) {{#feature-{component}}}", entries))
    (read_dir / "features/index.md").write_text("\n\n".join(index) + "\n")


def render_site(project, navigation, keys, output, staged_project):
    config = (SOURCE / "zensical.toml").read_text()
    (project / "zensical.toml").write_text(config.replace("[project]\n", "[project]\nnav = " + toml(navigation) + "\n", 1))
    if staged_project:
        shutil.copytree(project, staged_project, dirs_exist_ok=True)
    subprocess.run([sys.executable, "-m", "zensical", "build", "--clean"], cwd=project, check=True)
    customize_pages(project / "built", Path(keys["licenses-and-credits"]).with_suffix(".html"))
    shutil.copyfile(SOURCE / "404.html", project / "built/404.html")
    shutil.copytree(project / "built", output, dirs_exist_ok=True)


def write_redirects(output, keys, components, sections):
    (output / ".nojekyll").touch()
    for route in (*components, *sections):
        redirect(output, f"{route}.html", keys[route].removesuffix(".md") + ".html")
    redirect(output, "walkthroughs.html", "guides/index.html")
    aliases = {f"#{route.removeprefix('touchscreen-')}": f"{route}.html" for route in components["touchscreen"]}
    aliases.update({"#touchscreen": "features/touchscreen/index.html",
                    "#bed-mesh": "touchscreen-bed-mesh-viewer.html",
                    "#platform": "features/platform/index.html"})
    redirect(output, "features.html", "features/index.html", aliases)


def main():
    args, output = parse_args()
    feature_files, components = feature_sources()
    sections = {
        "guides": section_sources(CONTENT / "guides", GUIDE_ROUTES),
        "faq": section_sources(CONTENT / "faq"),
    }
    installation_pages = numbered_entries(GET_K2_UNLOCKED.glob("*.md"))
    sources = page_sources(feature_files, sections, installation_pages)
    keys, routes, titles = page_layout(sources, components, sections)
    navigation = site_navigation(keys, titles, components, sections, installation_pages)
    model_rows = printer_support_rows(routes)

    with TemporaryDirectory(prefix="k2-zensical-") as temp:
        project = Path(temp)
        stage_content(project, sources, keys, routes, titles, components, sections, model_rows)
        render_site(project, navigation, keys, output, args.project)

    write_redirects(output, keys, components, sections)


if __name__ == "__main__":
    main()
