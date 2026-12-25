// Everything stood on one page until 25 December 2026. Old links to a part of it lead on to the page where that part is now.
(() => {
  const now = { "#tonight": "nights", "#silent": "find#loose", "#champions": "champions", "#cheat": "champions#cheat", "#check": "check" }[location.hash];
  if (now) location.replace(now.replace(/^\w+/, "$&" + location.search));
})();
