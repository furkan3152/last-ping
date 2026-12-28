// Light or dark colours. A page follows the computer until somebody presses the button in its head, and then this browser remembers the choice.
// This stands in the head of every page and runs before anything is drawn, so that no page flashes white at night.
(() => {
  const KEY = "last-ping-colours", root = document.documentElement, system = matchMedia("(prefers-color-scheme: dark)");
  const kept = () => { try { return localStorage.getItem(KEY); } catch { return null; } };                    // a browser may forbid it
  let chosen = kept();

  function show() {
    const dark = (chosen ?? (system.matches ? "dark" : "light")) === "dark";
    root.dataset.theme = dark ? "dark" : "light";
    document.querySelector("meta[name=theme-color]")?.setAttribute("content", dark ? "#0b1821" : "#fdfeff");  // --paper in style.css
    document.getElementById("colours")?.setAttribute("aria-pressed", dark);
    dispatchEvent(new Event("colours"));                                                                       // for what is painted on a canvas
  }
  show();
  system.addEventListener("change", show);
  addEventListener("storage", e => { if (e.key === KEY || e.key === null) { chosen = kept(); show(); } });     // pressed in another tab
  addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById("colours");
    button.hidden = false;
    button.onclick = () => {
      chosen = root.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem(KEY, chosen); } catch { /* then it holds for this page only */ }
      show();
    };
    show();
  });
})();
