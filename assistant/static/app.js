const form = document.getElementById("question-form");
  const question = document.getElementById("question");
  const ask = document.getElementById("ask");
  const answer = document.getElementById("answer");
  const title = document.getElementById("answer-title");
  const sources = document.getElementById("sources");
  const panel = document.getElementById("sources-panel");

  function showAnswer(state, message, evidence = []) {
    const headings = {
      excerpt: "Best matching passage",
      generated: "Local AI answer",
      empty: "More information needed",
      error: "Check the setup",
    };
    title.textContent = headings[state] || "Answer";
    answer.dataset.state = state;
    answer.textContent = message;
    sources.replaceChildren();
    panel.hidden = evidence.length === 0;
    panel.querySelector("h2").textContent =
      state === "generated" ? "Cited source passages" : "Retrieved passages";
    for (const item of evidence) {
      const detail = document.createElement("details");
      const label = document.createElement("summary");
      label.textContent = item.heading + " · " + item.file;
      const excerpt = document.createElement("p");
      excerpt.textContent = item.text;
      detail.append(label, excerpt);
      sources.append(detail);
    }
  }

  document.querySelectorAll(".example").forEach(button => {
    button.addEventListener("click", () => {
      question.value = button.dataset.question;
      question.focus();
    });
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (ask.disabled) return;
    ask.disabled = true;
    const questionFolder = activeFolder;
    showAnswer("loading", "Checking the selected documents…");
    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.value.trim() }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      if (questionFolder === activeFolder) showAnswer(result.state, result.answer, result.sources);
    } catch (error) {
      showAnswer("error", error.message || "Try restarting the local app.");
    } finally {
      ask.disabled = false;
    }
  });

const refresh = document.getElementById("refresh-documents");
const refreshStatus = document.getElementById("refresh-status");

const folderForm = document.getElementById("folder-form");
const folderPath = document.getElementById("folder-path");
const managed = document.getElementById("open-managed");
const uploadForm = document.getElementById("upload-form");
let activeFolder;
let managedFolder;
let operationPending = false;

function renderDocuments(session) {
  const running = session.refresh_state === "running";
  refresh.disabled = running || operationPending;
  for (const button of folderForm.querySelectorAll("button")) {
    button.disabled = refresh.disabled;
  }
  uploadForm.querySelector("button").disabled = refresh.disabled;
  managedFolder = session.managed_folder;
  if (session.folder !== activeFolder) {
    if (activeFolder !== undefined) showAnswer("idle", "Enter a question about the selected documents.");
    activeFolder = session.folder;
    folderPath.value = activeFolder || "";
    document.getElementById("notes").value = session.profile;
    document.getElementById("profile-status").textContent = "";
  }
  refreshStatus.textContent = running
    ? "Scanning files and rebuilding search. You can still ask questions."
    : session.refresh_message;
  document.getElementById("folder-note").textContent =
    session.files.length + " files in the active index.";
  document.getElementById("samples").hidden = !session.sample;
  if (session.mode === "ollama") {
    document.getElementById("mode-hint").textContent =
      session.model + " · " + session.retrieval + " search";
  }
  const labels = {
    indexed: session.refresh_state === "failed" ? "Passed validation" : "Indexed",
    needs_ocr: "Needs OCR",
    unsupported: "Unsupported format",
    unreadable: "Couldn’t read",
    empty: "No searchable content",
  };
  const list = document.getElementById("files");
  list.replaceChildren();
  for (const entry of session.documents) {
    const item = document.createElement("li");
    const status = document.createElement("span");
    status.className = "library-note";
    status.textContent = labels[entry.status] + (entry.detail ? " · " + entry.detail : "");
    item.append(entry.file, document.createElement("br"), status);
    list.append(item);
  }
  if (running) window.setTimeout(() => loadSession().catch(showRefreshError), 1000);
}

async function loadSession() {
  const response = await fetch("/api/session", {cache: "no-store"});
  if (!response.ok) throw new Error("Could not load document status.");
  const session = await response.json();
  renderDocuments(session);
  return session;
}

function showRefreshError(error) {
  refreshStatus.textContent = error.message;
  refresh.disabled = false;
}

async function startIndex(path, data) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  });
  if (!response.ok && response.status !== 409) {
    throw new Error((await response.json()).error);
  }
  await loadSession();
}

refresh.addEventListener("click", () => {
  refresh.disabled = true;
  startIndex("/api/refresh", {}).catch(showRefreshError);
});

function openFolder(folder) {
  for (const button of folderForm.querySelectorAll("button")) button.disabled = true;
  startIndex("/api/folder", {folder}).catch(error => {
    showRefreshError(error);
    for (const button of folderForm.querySelectorAll("button")) button.disabled = false;
  });
}

folderForm.addEventListener("submit", event => {
  event.preventDefault();
  openFolder(folderPath.value);
});
managed.addEventListener("click", () => openFolder(managedFolder));

uploadForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (operationPending) return;
  const files = [...document.getElementById("upload-files").files];
  const status = document.getElementById("upload-status");
  const messages = [];
  let saved = 0;
  operationPending = true;
  refresh.disabled = true;
  for (const button of document.querySelectorAll("#folder-form button, #upload-form button")) {
    button.disabled = true;
  }
  try {
    for (const file of files) {
      status.textContent = "Uploading " + file.name + "…";
      try {
        if (file.size > 25 * 1024 * 1024) throw new Error("File exceeds 25 MiB.");
        const response = await fetch("/api/upload?" + new URLSearchParams({name: file.name}), {
          method: "POST",
          body: file,
        });
        if (!response.ok) throw new Error((await response.json()).error);
        saved++;
      } catch (error) {
        messages.push(file.name + " · " + error.message);
      }
    }
  } finally {
    operationPending = false;
    status.textContent = [
      saved + " files copied to the managed folder.",
      ...(saved && activeFolder !== managedFolder ? ["Open the managed folder to search them."] : []),
      ...messages,
    ].join("\n");
    uploadForm.reset();
    try {
      if (saved && activeFolder === managedFolder) await startIndex("/api/refresh", {});
      else await loadSession();
    } catch (error) {
      showRefreshError(error);
      for (const button of document.querySelectorAll("#folder-form button, #upload-form button")) {
        button.disabled = false;
      }
    }
  }
});

loadSession()
  .then(session => {
    const localModel = session.mode === "ollama";
    document.getElementById("mode").textContent = localModel ? "Local AI mode" : "Document lookup mode";
    if (!localModel) {
      document.getElementById("mode-hint").textContent = "Shows source text using keyword search.";
    }
    document.getElementById("notes").value = session.profile;
    document.getElementById("save-profile").disabled = false;
    if (!session.sample) showAnswer("idle", "Enter a question about the selected documents.");
    ask.disabled = false;
  })
  .catch(() => {
    document.getElementById("mode").textContent = "Setup unavailable";
    showAnswer("error", "Start app.py and open the address shown in your terminal.");
  });

document.getElementById("profile-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = document.getElementById("save-profile");
  const status = document.getElementById("profile-status");
  const profile = document.getElementById("notes").value;
  button.disabled = true;
  try {
    const response = await fetch("/api/profile", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({profile, folder: activeFolder}),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    status.textContent = "Saved for this folder.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
