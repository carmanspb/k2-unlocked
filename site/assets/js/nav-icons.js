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

  window.document$.subscribe(() => {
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
