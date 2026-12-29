// The guide for developers: every command can be copied with one press.
import { node } from "../dom.js";
import "../page.js";

for (const box of document.querySelectorAll("pre")) {
  const button = node("button", { type: "button" }, "Copy");
  button.onclick = async () => {
    const text = box.textContent;
    await navigator.clipboard.writeText(text).catch(() => prompt("", text));
    button.textContent = "Copied";
    setTimeout(() => { button.textContent = "Copy"; }, 2500);
  };
  box.after(button);
}
