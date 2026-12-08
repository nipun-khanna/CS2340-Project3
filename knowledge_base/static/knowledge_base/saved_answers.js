(() => {
  const KEY = "carecompass.savedAnswers.v1";

  const isValid = (item) => item !== null && typeof item === "object" &&
    typeof item.id === "string" && typeof item.question === "string" && typeof item.answer === "string" &&
    typeof item.savedAt === "string" && !Number.isNaN(Date.parse(item.savedAt)) && Array.isArray(item.sources);

  // Throws if the browser blocks storage. Damaged entries are skipped so the rest still show.
  function readAll() {
    const raw = localStorage.getItem(KEY);
    let items;
    try { items = JSON.parse(raw || "[]"); } catch (_) { items = []; }
    return Array.isArray(items) ? items.filter(isValid) : [];
  }

  function writeAll(items) {
    localStorage.setItem(KEY, JSON.stringify(items));
  }

  const isQuotaError = (err) => err instanceof DOMException &&
    (err.name === "QuotaExceededError" || err.name === "NS_ERROR_DOM_QUOTA_REACHED");

  // Ask page: save the answer shown.
  const saveButton = document.getElementById("save-answer");
  const data = document.getElementById("answer-data");
  if (saveButton && data) {
    const result = JSON.parse(data.textContent);
    const entry = {
      question: result.question,
      answer: result.answer,
      sources: result.sources.map((s) => ({
        number: s.number, title: s.title, publisher: s.publisher, source_url: s.source_url,
        source_kind: s.source_kind, page_start: s.page_start, page_end: s.page_end, text: s.text,
      })),
    };
    const done = document.getElementById("save-done");
    const error = document.getElementById("save-error");
    const isSame = (item) => item.question === entry.question && item.answer === entry.answer;

    saveButton.hidden = false;
    try {
      if (readAll().some(isSame)) saveButton.textContent = "Saved ✓";
    } catch (_) { /* Reported if they try to save. */ }

    saveButton.addEventListener("click", () => {
      try {
        const items = readAll();
        if (!items.some(isSame)) {
          const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
          items.unshift({ id, savedAt: new Date().toISOString(), ...entry });
          writeAll(items);
        }
        saveButton.textContent = "Saved ✓";
        done.hidden = false;
        error.hidden = true;
      } catch (err) {
        error.lastElementChild.textContent = isQuotaError(err)
          ? "This device has no room for more saved answers. Remove some on the Saved answers page, then try again."
          : "This browser isn't letting CareCompass save answers. Check that cookies and site data are allowed for this site.";
        error.hidden = false;
        done.hidden = true;
      }
    });
  }

  // Saved answers page: list, open, and remove saved answers.
  const list = document.getElementById("saved-list");
  if (!list) return;
  const empty = document.getElementById("saved-empty");
  const blocked = document.getElementById("saved-error");

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // Stored data can be edited by anyone with the browser, so only plain web links become links.
  function safeUrl(value) {
    try {
      const url = new URL(value);
      return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
    } catch (_) { return ""; }
  }

  function pagesLabel(source) {
    if (source.source_kind === "web") return "Web article";
    if (!Number.isInteger(source.page_start)) return "";
    return source.page_start === source.page_end ? `Page ${source.page_start}` : `Pages ${source.page_start}–${source.page_end}`;
  }

  function renderSource(source) {
    const li = el("li");
    const number = el("span", "source-num", String(source.number));
    number.setAttribute("aria-hidden", "true");
    const title = el("span", "source-title");
    title.append(el("span", "sr-only", `[${source.number}] `));
    const href = safeUrl(source.source_url);
    if (href) {
      const link = el("a", "", String(source.title || "Source"));
      link.href = href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      title.append(link);
    } else {
      title.append(String(source.title || "Source"));
    }
    const meta = el("div", "meta");
    if (source.publisher) meta.append(`${source.publisher} · `);
    const pages = pagesLabel(source);
    if (pages) meta.append(el("span", "tag", pages));
    const details = el("details");
    details.append(el("summary", "", "Show the passage this came from"), el("blockquote", "", String(source.text || "")));
    li.append(number, title, meta, details);
    return li;
  }

  function renderItem(item) {
    const li = el("li", "card saved-item");
    const details = el("details");
    const summary = el("summary");
    const date = new Date(item.savedAt).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
    summary.append(el("span", "saved-question", item.question), el("span", "meta saved-date", `Saved ${date}`));
    details.append(summary, el("div", "answer saved-answer", item.answer));
    const sources = item.sources.filter((s) => s !== null && typeof s === "object");
    if (sources.length) {
      const ol = el("ol", "sources");
      sources.forEach((s) => ol.append(renderSource(s)));
      details.append(el("h3", "saved-sources-heading", "Sources"), ol);
    }
    const remove = el("button", "secondary copy-btn", "Remove");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove saved answer: ${item.question}`);
    remove.addEventListener("click", () => {
      if (!window.confirm("Remove this saved answer?")) return;
      try {
        writeAll(readAll().filter((other) => other.id !== item.id));
      } catch (_) {
        blocked.hidden = false;
        return;
      }
      render();
    });
    li.append(details, remove);
    return li;
  }

  function render() {
    let items;
    try {
      items = readAll();
    } catch (_) {
      blocked.hidden = false;
      empty.hidden = true;
      list.textContent = "";
      return;
    }
    blocked.hidden = true;
    empty.hidden = items.length > 0;
    list.textContent = "";
    items.forEach((item) => list.append(renderItem(item)));
  }

  // Keep the list current when answers are saved or removed in another tab.
  window.addEventListener("storage", (event) => {
    if (event.key === KEY || event.key === null) render();
  });
  render();
})();
