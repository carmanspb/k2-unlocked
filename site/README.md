# Website preview

From the repository root, install the pinned documentation builder, render the
site, and serve the generated pages locally.

```sh
python3 -m venv /tmp/k2-pages-venv
/tmp/k2-pages-venv/bin/pip install -r site/requirements.txt
/tmp/k2-pages-venv/bin/python site/build.py --output /tmp/k2-owner-pages
python3 site/check_links.py /tmp/k2-owner-pages
python3 -m http.server 8766 --bind 127.0.0.1 --directory /tmp/k2-owner-pages
```

Open http://127.0.0.1:8766/. Rebuild after editing the original Markdown.
Pass `--project /tmp/k2-zensical-project` to save the staged Markdown and
generated `zensical.toml` for inspection.

## Edit content and navigation

All website Markdown and its local screenshots live under `site/content/`.
The website build reads these copies. Repository documentation is edited separately.

Edit the homepage in `site/content/home/Home.md`. The Markdown image link controls
the banner. Owner guides and FAQ sources are in `site/content/guides/` and
`site/content/faq/`. Installation and firmware switching also live in `site/content/guides/`. The unnumbered `install.md` is linked as **Get K2 Unlocked** in the main sidebar.
The measured comparison is in `site/content/performance/`.

Component folders in `site/content/features/` use numbers for sidebar order, such
as `01-touchscreen` and `03-klipper`. Each contains an `overview.md` followed by
numbered files such as `01-klipper-homing.md`. Guides use the same convention.
The builder sorts by number and reads the Markdown H1 for the navigation label.
Change the number to reorder an entry, and update relative links to any file
you rename. Keep the remainder of its name to preserve the website URL.

Put owner screenshots in `site/content/images/` and reference them relative to the
Markdown file. The build stages referenced images and converts Markdown links
before rendering. Zensical creates the HTML, search, and page outlines.

## Pages

The existing Pages workflow uses the same website build, then stages the
signed APK feed at `/apk/` and firmware metadata at `/firmware/`. The shared
image is still available at `/banner.png`. Prior flat component overview URLs
redirect to section index pages. Detailed guide URLs retain their flat paths.
