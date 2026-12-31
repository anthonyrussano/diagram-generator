const controls = document.querySelector(".controls");
const search = controls.querySelector("input");
const buttons = controls.querySelectorAll("button");
const cards = document.querySelectorAll("article");
const count = document.querySelector(".status span");

function filter() {
  const group = controls.querySelector('[aria-pressed="true"]').textContent;
  const terms = search.value.toLowerCase().trim().split(/\s+/);
  let visible = 0;
  for (const card of cards) {
    const text = (card.dataset.group + " " + card.textContent).toLowerCase();
    card.hidden = (group !== "All" && group !== card.dataset.group) ||
      !terms.every(term => text.includes(term));
    if (!card.hidden) visible++;
  }
  count.textContent = visible === 0 ? "No matches. Try another category or keyword" :
    visible + (visible === 1 ? " example" : " examples");
}

for (const button of buttons) {
  button.addEventListener("click", () => {
    for (const choice of buttons) choice.setAttribute("aria-pressed", choice === button);
    filter();
  });
}
search.addEventListener("input", filter);
controls.hidden = false;

if (navigator.clipboard) {
  for (const details of document.querySelectorAll("article details")) {
    const copy = document.createElement("button");
    copy.textContent = "Copy command";
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(details.querySelector("code").textContent);
        copy.textContent = "Copied";
      } catch {
        copy.textContent = "Select the command to copy it";
      }
      setTimeout(() => { copy.textContent = "Copy command"; }, 2500);
    });
    details.append(copy);
  }
}
