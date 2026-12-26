(() => {
  const sidebarIcons = new Map([
    ["Home", "nav-house"],
    ["Will it work on my printer?", "nav-printer-3d"],
    ["Get K2 Unlocked", "package"],
    ["How to update", "refresh-cw"],
    ["Features", "puzzle"],
    ["Guides", "book-open"],
    ["FAQ", "faq"],
    ["Development", "code"],
    ["Request a feature", "lightbulb"],
    ["Want to help?", "heart"],
  ]);

  const iconDirectory = new URL("../icons/", document.currentScript.src);

  function linkSectionLandings() {
    const landings = new Map([
      ["Will it work on my printer?", "printer-compatibility.html"],
      ["Get K2 Unlocked", "kernel-compatibility.html"],
    ]);
    const labels = document.querySelectorAll(".md-nav--primary > .md-nav__list > li > label.md-nav__link");
    for (const label of labels) {
      const title = label.querySelector(".md-ellipsis");
      const route = landings.get(title?.textContent.trim());
      if (!route) continue;
      const destination = label.parentElement.querySelector(`:scope > nav a[href$="/${route}"], :scope > nav a[href="${route}"]`);
      if (!destination) continue;
      const container = document.createElement("div");
      container.className = "md-nav__link md-nav__container";
      const link = document.createElement("a");
      link.href = destination.getAttribute("href");
      link.className = "md-nav__link";
      if (destination.classList.contains("md-nav__link--active")) link.classList.add("md-nav__link--active");
      link.append(title);
      label.setAttribute("aria-label", `Expand ${title.textContent.trim()}`);
      label.before(container);
      container.append(link, label);
    }
  }

  window.document$.subscribe(() => {
    linkSectionLandings();
    const sidebarLabels = document.querySelectorAll(
      ".md-nav--primary > .md-nav__list > .md-nav__item > .md-nav__link > .md-ellipsis, " +
      ".md-nav--primary > .md-nav__list > .md-nav__item > .md-nav__container > .md-nav__link > .md-ellipsis"
    );

    for (const label of sidebarLabels) {
      const icon = sidebarIcons.get(label.textContent.trim());
      if (!icon || label.querySelector(".k2-nav-icon")) continue;

      const image = document.createElement("img");
      image.className = "k2-nav-icon";
      image.alt = "";
      image.src = new URL(`${icon}.svg`, iconDirectory).href;
      label.prepend(image);
    }
  });
})();
