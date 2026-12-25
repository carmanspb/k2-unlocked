(() => {
  const header = document.querySelector(".md-header__inner");
  const search = header.querySelector(".md-header__option, .md-search");
  const root = new URL("../../", document.currentScript.src);
  const organization = "carmanspb";
  const distribution = "k2-unlocked";
  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  const controls = element("div", "k2-header-status");
  search.before(controls);

  function disclosure(label) {
    const details = element("details", "k2-status-control");
    details.name = "k2-header-status";
    const summary = element("summary", "k2-status-trigger", label);
    const panel = element("div", "k2-status-panel");
    details.append(summary, panel);
    controls.append(details);
    return { details, summary, panel };
  }

  function link(label, href, className) {
    const anchor = element("a", className, label);
    anchor.href = href;
    return anchor;
  }

  const release = disclosure("");
  release.summary.setAttribute("aria-label", "Component releases");
  release.summary.classList.add("k2-release-toggle");
  release.summary.append(element("span", "k2-drawer-release-label", "Releases"));
  const releaseBadge = link("", `https://github.com/${organization}/${distribution}/releases`,
    "k2-release-badge");
  const releaseTag = element("span", "k2-status-tag k2-status-supported");
  releaseTag.title = "Latest public stable release";
  releaseBadge.setAttribute("aria-label", "K2 Unlocked firmware releases");
  releaseBadge.append(releaseTag);
  const releaseControl = element("div", "k2-release-control");
  const drawerLayout = matchMedia("(max-width: 76.249em)");
  const drawerBrand = element("div", "k2-drawer-brand");

  function placeReleaseControl() {
    release.details.open = false;
    const drawerTitle = document.querySelector(
      ".md-nav--primary > .md-nav__title, .md-nav--primary .k2-drawer-brand > .md-nav__title"
    );
    if (drawerLayout.matches && drawerTitle) {
      if (drawerTitle.parentElement !== drawerBrand) {
        drawerTitle.before(drawerBrand);
        drawerBrand.replaceChildren(drawerTitle, releaseControl);
      }
    } else {
      if (drawerBrand.isConnected) {
        drawerBrand.before(drawerTitle);
        drawerBrand.remove();
      }
      header.querySelector(".md-logo").after(releaseControl);
    }
  }

  releaseControl.append(release.details);
  drawerLayout.addEventListener("change", placeReleaseControl);
  const releasePage = new URL("release-versions.html", root);
  const releaseFallback = link("View release repositories", releasePage, "k2-compatibility-link");
  release.panel.append(releaseFallback);

  async function fetchRelease(repository) {
    try {
      const response = await fetch(
        `https://api.github.com/repos/${organization}/${repository}/releases/latest`,
        { signal: AbortSignal.timeout(5000) }
      );
      if (!response.ok) return null;
      const { tag_name: tag } = await response.json();
      return typeof tag === "string" && tag ? tag : null;
    } catch {
      return null;
    }
  }

  const releaseLists = new Map();
  async function fetchReleaseSeries(repository, prefix) {
    if (!releaseLists.has(repository)) {
      releaseLists.set(repository, fetch(
        `https://api.github.com/repos/${organization}/${repository}/releases?per_page=100`,
        { signal: AbortSignal.timeout(5000) }
      ).then(response => response.ok ? response.json() : []).catch(() => []));
    }
    const releases = await releaseLists.get(repository);
    return releases.find(({ draft, prerelease, tag_name }) =>
      !draft && !prerelease && tag_name?.startsWith(prefix))?.tag_name;
  }

  const versionLabel = tag => tag.replace(/^v(?=\d)/i, "");
  const releaseUrl = (base, tag) => `${base}/tag/${encodeURIComponent(tag)}`;
  const firmwareTag = fetchRelease(distribution);
  firmwareTag.then(tag => {
    if (!tag) return;
    releaseTag.textContent = versionLabel(tag);
    releaseBadge.href = releaseUrl(releaseBadge.href, tag);
    releaseControl.prepend(releaseBadge);
  });

  function addReleaseRow(list, label, base) {
    const url = new URL(base);
    const match = url.pathname.match(/^\/carmanspb\/([a-z0-9-]+)\/releases$/);
    if (url.origin !== "https://github.com" || !match) return;

    const repository = match[1];
    const item = element("li", repository === distribution ? "k2-release-firmware" : "");
    const anchor = link("", base, "k2-release-link");
    anchor.append(element("span", "k2-release-name", label));
    item.append(anchor);
    list.append(item);
    const series = url.searchParams.get("q");
    const lookup = series ? fetchReleaseSeries(repository, series) :
      repository === distribution ? firmwareTag : fetchRelease(repository);
    lookup.then(tag => {
      if (!tag) return;
      anchor.append(element("span", "k2-release-version", series ? tag.slice(series.length) : versionLabel(tag)));
      anchor.href = releaseUrl(url.origin + url.pathname, tag);
    });
  }

  let loadingComponents = false;
  release.details.addEventListener("toggle", async function loadComponents() {
    if (!release.details.open || loadingComponents) return;
    loadingComponents = true;
    try {
      const response = await fetch(releasePage);
      if (!response.ok) return;
      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      const article = page.querySelector(".md-content__inner");
      const table = article.querySelector("table");
      const list = element("ul", "k2-status-list k2-release-list");
      for (const row of table.tBodies[0].rows) {
        const anchor = row.cells[1]?.querySelector("a");
        if (anchor) addReleaseRow(list, row.cells[0].textContent.trim(), anchor.href);
      }
      if (!list.childElementCount) return;
      release.panel.replaceChildren(list);
      release.details.removeEventListener("toggle", loadComponents);
    } catch {
      // Keep the fallback link available and retry on the next open.
    } finally {
      loadingComponents = false;
    }
  });

  const compatibility = disclosure("");
  compatibility.panel.classList.add("k2-compatibility-panel");
  const compatibilityLabel = element("span", "k2-compatibility-label");
  compatibility.summary.append(compatibilityLabel);
  controls.prepend(compatibility.details);
  compatibility.details.hidden = true;
  const compatibilityPage = new URL("compatibility-dropdown.html", root);

  function addModelBadge(row) {
    const badge = row.querySelector(".k2-status-tag");
    const model = row.querySelector("strong").textContent;
    const modelBadge = badge.cloneNode();
    modelBadge.textContent = model;
    modelBadge.setAttribute("aria-label", `${model}: ${badge.textContent}`);
    compatibility.summary.append(modelBadge);
  }

  async function loadCompatibility() {
    try {
      const response = await fetch(compatibilityPage);
      if (!response.ok) return;
      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      const article = page.querySelector(".md-content__inner");
      article.querySelectorAll(".headerlink").forEach(anchor => anchor.remove());
      const title = article.querySelector("h1");
      compatibilityLabel.textContent = title.textContent.trim();
      title.remove();
      article.querySelectorAll("[href], [src]").forEach(node => {
        for (const attr of ["href", "src"]) {
          if (node.hasAttribute(attr)) {
            node.setAttribute(attr, new URL(node.getAttribute(attr), response.url));
          }
        }
      });
      article.querySelectorAll("#printer-support > .k2-model-row").forEach(addModelBadge);
      article.querySelectorAll("[id]").forEach(node => node.removeAttribute("id"));
      compatibility.panel.replaceChildren(...article.childNodes);
      compatibility.details.hidden = false;
    } catch {
      // The sidebar still links to the full compatibility page.
    }
  }
  loadCompatibility();

  window.document$.subscribe(() => {
    compatibility.details.open = false;
    placeReleaseControl();
  });

  for (const { details, summary } of [release, compatibility]) {
    let hoverOpened = false;
    const hoverTarget = details === release.details ? releaseControl : details;
    hoverTarget.addEventListener("pointerenter", event => {
      if (event.pointerType !== "mouse" || details.open) return;
      hoverOpened = true;
      details.open = true;
    });
    hoverTarget.addEventListener("pointerleave", () => {
      if (hoverOpened && !details.contains(document.activeElement)) details.open = false;
      hoverOpened = false;
    });
    summary.addEventListener("click", event => {
      if (hoverOpened && details.open) {
        event.preventDefault();
        hoverOpened = false;
      }
    });
    details.addEventListener("keydown", event => {
      if (event.key !== "Escape" || !details.open) return;
      details.open = false;
      summary.focus();
    });
    document.addEventListener("pointerdown", event => {
      if (!hoverTarget.contains(event.target)) details.open = false;
    });
  }
})();
