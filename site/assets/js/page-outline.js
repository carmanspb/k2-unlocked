(() => {
  let stopObserving;
  window.document$.subscribe(() => {
    stopObserving?.();
    stopObserving = undefined;
    const article = document.querySelector(".md-content__inner");
    const outline = document.querySelector(".md-sidebar--secondary");
    const header = document.querySelector(".md-header");
    if (!article || !outline || !header || article.querySelector("#home")) return;

    const uniqueTargets = new Set(
      Array.from(outline.querySelectorAll("[data-md-component='toc'] a[href]"), link => link.hash)
    );
    if (uniqueTargets.size < 3) {
      outline.classList.add("k2-outline-unneeded");
      return;
    }

    const main = article.closest(".md-main__inner");
    function updateOutline() {
      const pageTopGap = parseFloat(getComputedStyle(main).marginBlockStart) || 0;
      const readingHeight = window.innerHeight - header.offsetHeight - pageTopGap;
      outline.classList.toggle("k2-outline-unneeded", article.offsetHeight <= readingHeight);
    }

    updateOutline();
    window.addEventListener("resize", updateOutline);
    const observer = new ResizeObserver(updateOutline);
    observer.observe(article);
    observer.observe(header);
    stopObserving = () => {
      observer.disconnect();
      window.removeEventListener("resize", updateOutline);
    };
  });
})();
