# Website preview

From the repository root, create the Python environment next to the checkout.
This keeps the builder and generated site outside the repository and out of
temporary storage.

```sh
pages_workspace="$(cd .. && pwd -P)"
python3 -m venv "$pages_workspace/.k2-pages-venv"
"$pages_workspace/.k2-pages-venv/bin/python" -m pip install -r site/requirements.txt
```

To rebuild after editing Markdown, run:

```sh
pages_workspace="$(cd .. && pwd -P)"
"$pages_workspace/.k2-pages-venv/bin/python" site/build.py --output ../.k2-owner-pages
python3 site/check_links.py ../.k2-owner-pages
```

To start the preview after a reboot, run:

```sh
python3 site/serve.py 8766 --bind 127.0.0.1 --directory ../.k2-owner-pages
```

Open http://127.0.0.1:8766/. Keep the server running in its terminal while
previewing. Refresh the page after a rebuild.

Pass `--project /tmp/k2-zensical-project` to save the staged Markdown and
generated `zensical.toml` for inspection.

## Edit content and navigation

All website Markdown and its local screenshots live under `site/content/`.
The website build reads these copies. Repository documentation is edited separately.

Edit the header's Compatibility panel in `site/content/compatibility/Compatibility-dropdown.md`.
Its first heading labels the control. The rest is the dropdown body. The
`{{printer-support}}` marker inserts the shared rows from `Printer-support.md`,
which also appear on the full compatibility page. Edit the Status column to change
the badge text. Set Badge color to `green`, `yellow`, `orange`, or `red`.
For a vertical split, use a percentage from 0 to 100 followed by two colors.
For example, `70 green yellow` fills the bottom 70% with green and the rest with yellow.

Edit the homepage in `site/content/home/Home.md`. The Markdown image link controls
the banner. Owner guides and FAQ sources are in `site/content/guides/` and
`site/content/faq/`. Firmware switching lives in `site/content/guides/`.
**Get K2 Unlocked** uses `site/content/get-k2-unlocked/`. The filename prefix
sets the order, and the Markdown H1 supplies the full menu label.
The compatibility check is adapted from
the [GPL-3.0 Platform guide](https://github.com/carmanspb/k2-unlocked-platform/blob/main/docs/user-guide/kernel-compatibility.md).
Both comparisons under **Features → Performance** are in `site/content/features/02-performance-comparisons/`.

Component folders in `site/content/features/` use numbers for sidebar order, such
as `03-touchscreen` and `05-klipper`. Each contains an `overview.md` followed by
numbered files such as `01-klipper-homing.md`. Guides and FAQ use the same convention.
The builder sorts by number and reads the Markdown H1 for the navigation label.
For components without numbered pages, the Features index links to the H2
headings in `overview.md` in document order. These stay on the same page.
Change the number to reorder an entry, and update relative links to any file
you rename. Keep the remainder of its name to preserve the website URL.

Keep page images in `site/content/images/` under `home/`, `features/`,
`guides/`, or `performance/`. Reference them relative to the Markdown file.
When pages share an image, link to the existing copy. The build stages referenced images and converts Markdown links
before rendering. Zensical creates the HTML, search, and page outlines.

## Pages

The existing Pages workflow uses the same website build, then stages the
signed APK feed at `/apk/` and firmware metadata at `/firmware/`. The shared
image is still available at `/banner.png`. Prior flat component overview URLs
redirect to section index pages. Detailed guide URLs retain their flat paths.

The custom 404 reuses the printer and failed-print artwork from the [touchscreen repository](https://github.com/carmanspb/k2-unlocked-touchscreen).
