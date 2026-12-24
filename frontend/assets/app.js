const screens = {
    auth: document.getElementById("auth-screen"),
    dashboard: document.getElementById("dashboard-screen"),
    analyser: document.getElementById("analyser-screen")
};

const authForm = document.getElementById("auth-form");
const authMessage = document.getElementById("auth-message");
const authTitle = document.getElementById("auth-title");
const authDescription = document.getElementById("auth-description");
const authSubmit = document.getElementById("auth-submit");
const passwordInput = document.getElementById("password");

let authMode = "login";
let selectedFile = null;
let latestResults = null;

function showScreen(name) {
    Object.values(screens).forEach(screen => screen.classList.add("hidden"));
    screens[name].classList.remove("hidden");
    window.scrollTo(0, 0);
}

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        credentials: "same-origin",
        ...options
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        if (response.status === 401 && url !== "/api/auth/login") {
            showScreen("auth");
        }
        throw new Error(data.detail || "Request failed.");
    }

    return data;
}

function setAuthMode(mode) {
    authMode = mode;

    document.getElementById("login-tab").classList.toggle("active", mode === "login");
    document.getElementById("register-tab").classList.toggle("active", mode === "register");

    authTitle.textContent = mode === "login" ? "Welcome back" : "Create your account";
    authDescription.textContent = mode === "login"
        ? "Enter your details to continue."
        : "Choose a username and a strong password.";

    authSubmit.textContent = mode === "login" ? "Log in" : "Create account";
    passwordInput.autocomplete = mode === "login" ? "current-password" : "new-password";
    authMessage.textContent = "";
}

document.getElementById("login-tab").addEventListener("click", () => setAuthMode("login"));
document.getElementById("register-tab").addEventListener("click", () => setAuthMode("register"));

function showDashboard(user) {
    const username = user.username || "User";
    document.getElementById("dashboard-username").textContent = username;
    document.getElementById("nex-sidebar-username").textContent = username;
    document.getElementById("nex-avatar").textContent =
        Array.from(username)[0].toUpperCase();
    document.getElementById("settings-username").textContent = username;
    document.getElementById("header-status").textContent = "Signed in";
    showScreen("dashboard");
}

async function logout() {
    try {
        await apiRequest("/api/auth/logout", { method: "POST" });
    } catch (error) {
        console.error(error);
    }

    selectedFile = null;
    latestResults = null;
    document.getElementById("file-input").value = "";
    document.getElementById("header-status").textContent = "Secure workspace";
    setAuthMode("login");
    showScreen("auth");
}

document.getElementById("dashboard-logout").addEventListener("click", logout);
document.getElementById("analyser-logout").addEventListener("click", logout);

authForm.addEventListener("submit", async event => {
    event.preventDefault();

    const username = document.getElementById("username").value.trim();
    const password = passwordInput.value;

    authSubmit.disabled = true;
    authMessage.textContent = "Please wait...";

    try {
        const data = await apiRequest(`/api/auth/${authMode}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        passwordInput.value = "";
        document.getElementById("header-status").textContent = "Signed in";
        showDashboard(data.user);
    } catch (error) {
        authMessage.textContent = error.message;
    } finally {
        authSubmit.disabled = false;
    }
});

function openNexDialog(id) {
    const dialog = document.getElementById(id);
    if (dialog && !dialog.open) dialog.showModal();
}

document.getElementById("open-analyser").addEventListener("click", () => {
    showScreen("analyser");
});

document.getElementById("dashboard-new-project").addEventListener("click", () => {
    showScreen("analyser");
});

document.getElementById("account-settings-button").addEventListener("click", () => {
    openNexDialog("account-settings-dialog");
});

document.getElementById("dashboard-account-card").addEventListener("click", () => {
    openNexDialog("account-settings-dialog");
});

document.getElementById("collaborate-button").addEventListener("click", () => {
    openNexDialog("collaborate-dialog");
});

document.getElementById("dashboard-collaborate-card").addEventListener("click", () => {
    openNexDialog("collaborate-dialog");
});

document.querySelectorAll("[data-close-dialog]").forEach(button => {
    button.addEventListener("click", () => {
        document.getElementById(button.dataset.closeDialog)?.close();
    });
});

document.getElementById("back-dashboard").addEventListener("click", () => {
    showScreen("dashboard");
});

// File upload and analysis
const fileInput = document.getElementById("file-input");
const dropZone = document.getElementById("drop-zone");
const browseButton = document.getElementById("browse-button");
const analyseButton = document.getElementById("analyse-button");
const selectedFilePanel = document.getElementById("selected-file");
const fileName = document.getElementById("file-name");
const fileSize = document.getElementById("file-size");
const message = document.getElementById("message");
const resultsSection = document.getElementById("results-section");
const resultsContent = document.getElementById("results-content");

const allowedExtensions = ["csv", "xlsx", "json", "txt"];
const maximumSize = 100 * 1024 * 1024;

function formatSize(bytes) {
    return bytes < 1024 * 1024
        ? `${(bytes / 1024).toFixed(1)} KB`
        : `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function setMessage(text) {
    message.textContent = text;
}

function chooseFile(file) {
    if (!file) return;

    const extension = file.name.split(".").pop().toLowerCase();

    if (!allowedExtensions.includes(extension)) {
        setMessage("That file format is not supported.");
        return;
    }

    if (file.size > maximumSize) {
        setMessage("The file is too large. Maximum size is 100 MB.");
        return;
    }

    if (file.size === 0) {
        setMessage("This file is empty.");
        return;
    }

    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatSize(file.size);
    selectedFilePanel.classList.remove("hidden");
    analyseButton.disabled = false;
    resultsSection.classList.add("hidden");
    setMessage("File ready for analysis.");
}

browseButton.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => chooseFile(fileInput.files[0]));

dropZone.addEventListener("dragover", event => {
    event.preventDefault();
    dropZone.classList.add("dragging");
});

dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("dragging");
});

dropZone.addEventListener("drop", event => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
    chooseFile(event.dataTransfer.files[0]);
});

dropZone.addEventListener("click", event => {
    if (event.target === dropZone) fileInput.click();
});

dropZone.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        fileInput.click();
    }
});

document.getElementById("remove-file").addEventListener("click", () => {
    selectedFile = null;
    fileInput.value = "";
    selectedFilePanel.classList.add("hidden");
    analyseButton.disabled = true;
    setMessage("");
});

function addMetric(container, label, value) {
    const card = document.createElement("div");
    card.className = "metric";

    const name = document.createElement("span");
    name.textContent = label;

    const number = document.createElement("strong");
    number.textContent = value ?? "—";

    card.append(name, number);
    container.appendChild(card);
}

function renderResults(data) {
    resultsContent.replaceChildren();

    const summary = data.summary || data.statistics || data.stats;
    const metrics = document.createElement("div");
    metrics.className = "result-grid";

    if (summary && typeof summary === "object" && !Array.isArray(summary)) {
        for (const [key, value] of Object.entries(summary)) {
            if (value === null || typeof value === "object") continue;
            addMetric(metrics, key.replaceAll("_", " "), value);
        }
    }

    if (metrics.children.length) {
        const card = document.createElement("div");
        card.className = "result-card";
        const heading = document.createElement("h3");
        heading.textContent = "Overview";
        card.append(heading, metrics);
        resultsContent.appendChild(card);
    }

    const preview = data.preview || data.data_preview || data.columns;

    if (preview !== undefined) {
        const card = document.createElement("div");
        card.className = "result-card";
        const heading = document.createElement("h3");
        heading.textContent = "Data preview";
        const output = document.createElement("pre");
        output.textContent = JSON.stringify(preview, null, 2);
        card.append(heading, output);
        resultsContent.appendChild(card);
    }

    const details = document.createElement("div");
    details.className = "result-card";
    const heading = document.createElement("h3");
    heading.textContent = "Full analysis response";
    const output = document.createElement("pre");
    output.textContent = JSON.stringify(data, null, 2);
    details.append(heading, output);
    resultsContent.appendChild(details);

    resultsSection.classList.remove("hidden");
    latestResults = data;
}

analyseButton.addEventListener("click", async () => {
    if (!selectedFile) return;

    const formData = new FormData();
    formData.append("file", selectedFile);

    analyseButton.disabled = true;
    analyseButton.textContent = "Analysing...";
    setMessage("Uploading and analysing your file...");

    try {
        const data = await apiRequest("/api/analyse/data-quality", {
            method: "POST",
            body: formData
        });

        renderResults(data);
        setMessage("Your analysis is ready.");
    } catch (error) {
        setMessage(error.message);
    } finally {
        analyseButton.disabled = !selectedFile;
        analyseButton.textContent = "Analyse file";
    }
});

document.getElementById("download-results").addEventListener("click", () => {
    if (!latestResults) return;

    const blob = new Blob(
        [JSON.stringify(latestResults, null, 2)],
        { type: "application/json" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "analysis-results.json";
    link.click();
    URL.revokeObjectURL(url);
});

// Always check the server session before displaying the workspace.
async function initializeApp() {
    showScreen("auth");

    try {
        const data = await apiRequest("/api/auth/me");
        showDashboard(data.user);
    } catch {
        setAuthMode("login");
        showScreen("auth");
    }
}

initializeApp();

/* Accessible show/hide controls for every password field. */
(() => {
    const eyeOpen = `
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
           aria-hidden="true">
        <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z"/>
        <circle cx="12" cy="12" r="3"/>
      </svg>`;

    const eyeClosed = `
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
           aria-hidden="true">
        <path d="m3 3 18 18"/>
        <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/>
        <path d="M9.9 5.2A10.8 10.8 0 0 1 12 5c6.4 0 10 7 10 7a15.8 15.8 0 0 1-4 4.8"/>
        <path d="M6.2 6.2C3.5 8 2 12 2 12s3.6 7 10 7c1 0 2-.2 2.9-.5"/>
      </svg>`;

    function addPasswordControls() {
        document.querySelectorAll('input[type="password"]').forEach(input => {
            if (input.dataset.visibilityControl === "added") return;

            const wrapper = document.createElement("div");
            wrapper.className = "password-field-wrap";

            input.parentNode.insertBefore(wrapper, input);
            wrapper.appendChild(input);

            const button = document.createElement("button");
            button.type = "button";
            button.className = "password-visibility-toggle";
            button.innerHTML = eyeOpen;
            button.setAttribute("aria-label", "Show password");
            button.setAttribute("aria-pressed", "false");
            button.title = "Show password";

            button.addEventListener("click", () => {
                const showing = input.type === "password";
                input.type = showing ? "text" : "password";
                button.innerHTML = showing ? eyeClosed : eyeOpen;
                button.setAttribute("aria-label", showing ? "Hide password" : "Show password");
                button.setAttribute("aria-pressed", String(showing));
                button.title = showing ? "Hide password" : "Show password";
                input.focus();
            });

            wrapper.appendChild(button);
            input.dataset.visibilityControl = "added";
        });
    }

    function updateUsernameHint() {
        document.querySelectorAll("small, p, .hint, .form-hint").forEach(element => {
            const value = element.textContent.trim();
            if (value.includes("Username can only contain letters")) {
                element.textContent =
                    "Usernames support international letters and special characters. Spaces are not allowed.";
            }
        });
    }

    function updateForm() {
        addPasswordControls();
        updateUsernameHint();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", updateForm);
    } else {
        updateForm();
    }

    new MutationObserver(updateForm).observe(document.documentElement, {
        childList: true,
        subtree: true
    });
})();
