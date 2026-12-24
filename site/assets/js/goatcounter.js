(() => {
  if (location.origin !== "https://k2unlocked.org") return;

  const queued = [];
  const script = document.createElement("script");
  script.dataset.goatcounter = "https://k2unlocked.goatcounter.com/count";
  script.dataset.goatcounterSettings = '{"no_onload":true}';
  script.src = "https://gc.zgo.at/count.js";
  script.async = true;
  script.addEventListener("load", () => {
    for (const hit of queued.splice(0)) window.goatcounter?.count?.(hit);
  });
  script.addEventListener("error", () => queued.splice(0));
  document.head.append(script);

  function count(hit) {
    if (window.goatcounter?.count) window.goatcounter.count(hit);
    else if (queued.length < 50) queued.push(hit);
  }

  function pagePath(url) {
    return url.pathname === "/index.html" ? "/" : url.pathname;
  }

  function trackPages() {
    let previousPath;
    const entry = document.referrer ? new URL(document.referrer) : null;
    const source = entry?.origin === location.origin ? pagePath(entry) : entry?.origin || "";
    window.document$.subscribe(() => {
      const path = pagePath(location);
      if (path === previousPath) return;
      count({path, title: document.title, referrer: previousPath ?? source});
      previousPath = path;
    });
  }

  // Only these labels can leave the browser, even for searches with no results.
  const topics = [
    ["bed-mesh", /\b(?:bed mesh|mesh|bed leveling)\b/],
    ["belt-tension", /\bbelt(?: tension)?\b/],
    ["cartographer", /\bcartographer\b/],
    ["compatibility", /\b(?:compatib\w*|k2 plus|k2 pro)\b/],
    ["filament", /\b(?:filament|cfs|spool|multi.?colou?r)\b/],
    ["firmware", /\b(?:firmware|update|upgrade|rollback)\b/],
    ["installation", /\b(?:install\w*|setup|set up)\b/],
    ["print-watch", /\b(?:print watch|spaghetti|bed debris|failed print)\b/],
    ["slicer", /\b(?:slicer|orca|prusaslicer)\b/],
    ["ssh", /\bssh\b/],
    ["timelapse", /\btime.?lapse\b/],
    ["touchscreen", /\b(?:touchscreen|touch screen)\b/],
  ];

  function countEvent(name) {
    count({path: name, title: name, event: true, referrer: pagePath(location)});
  }

  function trackSearch() {
    let pending;
    let lastQuery;
    let timer;

    function recordSearch(clicked = false) {
      if (!pending?.query || pending.query === lastQuery) return;
      const status = pending.dialog.querySelector('[role="status"]')?.textContent.trim();
      const hasResults = clicked || /^[\d,]+ results?$/.test(status);
      if (!hasResults && status !== "No results") return;
      lastQuery = pending.query;
      const topic = topics.find(([, pattern]) => pattern.test(lastQuery))?.[0] ?? "other";
      countEvent("search/" + (hasResults ? "results/" : "no-results/") + topic);
    }

    document.addEventListener("input", event => {
      const field = event.composedPath()[0];
      if (!field.matches?.('input[name="search"][role="combobox"]') || event.isComposing) return;
      const dialog = field.closest("dialog");
      if (!dialog) return;
      clearTimeout(timer);
      const query = field.value.trim().toLowerCase().replace(/\s+/g, " ");
      if (!query || pending?.dialog !== dialog) lastQuery = undefined;
      pending = {dialog, query};
      timer = setTimeout(recordSearch, 900);
    });

    document.addEventListener("click", event => {
      const result = event.composedPath()[0].closest?.('a[role="option"][href]');
      if (!result?.closest("dialog")?.querySelector('input[name="search"][role="combobox"]')) return;
      const destination = new URL(result.href);
      if (destination.origin !== location.origin) return;
      clearTimeout(timer);
      if (pending?.dialog === result.closest("dialog")) recordSearch(true);
      countEvent("search/result-click" + pagePath(destination));
    }, true);
  }

  function trackActions() {
    document.addEventListener("click", event => {
      const target = event.composedPath()[0];
      if (target.closest?.('button[data-md-type="copy"][data-clipboard-target]')) countEvent("code-copy");
      const link = target.closest?.('a[href^="https://github.com/"]');
      if (link && /^\/[^/]+\/[^/]+\/releases(?:\/|$)/.test(new URL(link.href).pathname)) {
        countEvent("github-release-click");
      }
    }, true);
  }

  trackPages();
  trackSearch();
  trackActions();
})();
