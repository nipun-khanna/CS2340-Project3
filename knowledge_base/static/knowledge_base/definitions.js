(() => {
  const answer = document.getElementById("chat-answer");
  const trigger = document.getElementById("define-selection");
  const panel = document.getElementById("definition-panel");
  if (!answer || !trigger || !panel) return;
  // Animated cards use transform, which makes fixed descendants position relative to the card.
  // Place the trigger under body so selection coordinates remain viewport coordinates.
  document.body.appendChild(trigger);

  const termLabel = document.getElementById("definition-term");
  const definitionText = document.getElementById("definition-text");
  const closeButton = document.getElementById("close-definition");
  const csrf = document.querySelector('#question-form input[name="csrfmiddlewaretoken"]');
  let selectedTerm = "";
  let requestId = 0;

  function updateSelection() {
    const selection = window.getSelection();
    if (!selection || selection.rangeCount === 0 || selection.isCollapsed) {
      trigger.hidden = true;
      return;
    }
    const range = selection.getRangeAt(0);
    const term = selection.toString().replace(/\s+/g, " ").trim();
    if (!answer.contains(range.startContainer) || !answer.contains(range.endContainer) ||
        !term || term.length > 100 || term.split(" ").length > 12 || !/\p{L}/u.test(term)) {
      trigger.hidden = true;
      return;
    }
    selectedTerm = term;
    const box = range.getBoundingClientRect();
    trigger.hidden = false;
    const width = trigger.offsetWidth;
    const height = trigger.offsetHeight;
    const left = box.left + box.width / 2 - width / 2;
    const below = box.bottom + 8;
    const top = below + height + 8 <= window.innerHeight ? below : box.top - height - 8;
    trigger.style.left = `${Math.max(8, Math.min(left, window.innerWidth - width - 8))}px`;
    trigger.style.top = `${Math.max(8, Math.min(top, window.innerHeight - height - 8))}px`;
  }

  answer.addEventListener("mouseup", updateSelection);
  answer.addEventListener("keyup", updateSelection);
  answer.addEventListener("touchend", () => setTimeout(updateSelection, 100));
  trigger.addEventListener("mousedown", (event) => event.preventDefault());
  document.addEventListener("pointerdown", (event) => {
    if (event.target !== trigger && !answer.contains(event.target)) trigger.hidden = true;
  });
  window.addEventListener("scroll", () => { trigger.hidden = true; }, true);
  window.addEventListener("resize", () => { trigger.hidden = true; });

  trigger.addEventListener("click", async () => {
    const term = selectedTerm;
    const currentRequest = ++requestId;
    trigger.hidden = true;
    panel.hidden = false;
    termLabel.textContent = term;
    definitionText.textContent = "Finding a simple definition…";
    panel.scrollIntoView({ block: "nearest", behavior: "smooth" });
    try {
      const response = await fetch(answer.dataset.definitionUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf.value },
        body: JSON.stringify({ term, token: answer.dataset.definitionToken }),
      });
      const data = await response.json();
      if (currentRequest === requestId) {
        definitionText.textContent = response.ok ? data.definition : (data.error || "Definition is unavailable right now.");
      }
    } catch (_) {
      if (currentRequest === requestId) {
        definitionText.textContent = "Definition is unavailable right now. Please try again.";
      }
    }
  });

  closeButton.addEventListener("click", () => {
    requestId++;
    panel.hidden = true;
    answer.focus();
  });
})();
