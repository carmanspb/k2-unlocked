(() => {
  const dialog = document.createElement("dialog");
  if (typeof dialog.showModal !== "function") return;
  dialog.className = "k2-image-preview";
  dialog.setAttribute("aria-label", "Screenshot preview");

  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "Close";
  close.addEventListener("click", () => dialog.close());

  const screenshot = document.createElement("img");
  dialog.append(close, screenshot);
  document.body.append(dialog);

  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });

  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest(".k2-image-gallery a");
    const thumbnail = link?.querySelector("img");
    if (!thumbnail || !/\.(?:avif|gif|jpe?g|png|svg|webp)$/i.test(new URL(link.href).pathname)) return;

    event.preventDefault();
    screenshot.src = link.href;
    screenshot.alt = thumbnail.alt;
    dialog.showModal();
  });
})();
