const API_BASE = "http://127.0.0.1:8000";
const SESSION_ID = "session_" + Math.random().toString(36).substring(2, 10);

const errorBanner = document.getElementById("errorBanner");
const successBanner = document.getElementById("successBanner");
const loadingBar = document.getElementById("loadingBar");
const loadingText = document.getElementById("loadingText");
const chatList = document.getElementById("chatList");
const fileInput = document.getElementById("fileInput");
const uploadBtn = document.getElementById("uploadBtn");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");
const toneSelect = document.getElementById("toneSelect");
const draftBtn = document.getElementById("draftBtn");
const emailDraftArea = document.getElementById("emailDraftArea");

function showError(msg) {
  errorBanner.textContent = "⚠️ " + msg;
  errorBanner.style.display = "block";
  successBanner.style.display = "none";
}

function showSuccess(msg) {
  successBanner.textContent = "✅ " + msg;
  successBanner.style.display = "block";
  errorBanner.style.display = "none";
}

function clearBanners() {
  errorBanner.style.display = "none";
  successBanner.style.display = "none";
}

function setLoading(isLoading, text = "Processing...") {
  loadingText.textContent = text;
  loadingBar.style.display = isLoading ? "flex" : "none";
  sendBtn.disabled = isLoading;
  uploadBtn.disabled = isLoading;
  draftBtn.disabled = isLoading;
}

function appendMessage(role, text, sources = []) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;

  if (role === "assistant" && sources.length > 0) {
    const srcDiv = document.createElement("div");
    srcDiv.className = "sources";
    srcDiv.innerHTML =
      "<strong>Sources:</strong> " +
      sources.map((s) => `<span class="source-tag">${s}</span>`).join("");
    div.appendChild(srcDiv);
  }

  chatList.appendChild(div);
  chatList.scrollTop = chatList.scrollHeight;
}

// 1. Upload Document (POST /documents)
async function uploadFile() {
  clearBanners();
  if (!fileInput.files.length) {
    showError("Please choose a file before clicking Upload.");
    return;
  }

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);

  setLoading(true, "Uploading document...");
  try {
    const res = await fetch(`${API_BASE}/documents`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Document upload failed.");

    showSuccess(`Uploaded "${data.filename}" successfully.`);
    fileInput.value = "";
  } catch (err) {
    showError(err.message || "Could not connect to server to upload file.");
  } finally {
    setLoading(false);
  }
}

// 2. Send Chat Message (POST /chat)
async function sendMessage(event) {
  event.preventDefault();
  clearBanners();
  const message = messageInput.value.trim();
  if (!message) return;

  appendMessage("user", message);
  messageInput.value = "";
  setLoading(true, "Thinking...");

  try {
    const res = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: SESSION_ID, message }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Failed to get a response.");

    appendMessage("assistant", data.answer, data.sources || []);
  } catch (err) {
    showError(err.message || "Unable to reach the chat server. Please try again.");
  } finally {
    setLoading(false);
  }
}

// 3. Draft Summary Email (POST /draft-email)
async function draftEmail() {
  clearBanners();
  const tone = toneSelect.value;

  setLoading(true, "Drafting summary email...");
  try {
    const res = await fetch(`${API_BASE}/draft-email`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: SESSION_ID, tone }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Failed to generate email draft.");

    emailDraftArea.value = `Subject: ${data.subject}\n\n${data.body}`;
    showSuccess("Email draft generated below.");
  } catch (err) {
    showError(err.message || "Could not generate email draft.");
  } finally {
    setLoading(false);
  }
}

// Event Listeners
uploadBtn.addEventListener("click", uploadFile);
chatForm.addEventListener("submit", sendMessage);
draftBtn.addEventListener("click", draftEmail);
