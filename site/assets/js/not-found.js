(() => {
  const seconds = document.querySelector("#seconds-left");
  const unit = document.querySelector("#seconds-unit");
  const home = document.querySelector("main > a").href;
  const deadline = performance.now() + Number(seconds.textContent) * 1000;

  function updateCountdown() {
    const remaining = deadline - performance.now();
    if (remaining <= 0) {
      window.location.replace(home);
      return;
    }
    const secondsLeft = Math.ceil(remaining / 1000);
    seconds.textContent = String(secondsLeft);
    unit.textContent = secondsLeft === 1 ? "second" : "seconds";
    window.setTimeout(updateCountdown, remaining - (secondsLeft - 1) * 1000);
  }

  updateCountdown();
})();
