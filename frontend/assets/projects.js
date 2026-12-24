(() => {
    const $ = id => document.getElementById(id);
    let currentProject = null;

    const style = document.createElement("style");
    style.textContent = `
      .nex-project-area{margin:28px 0;padding:22px;border:1px solid var(--border-color,#ddd);border-radius:16px}
      .nex-project-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
      .nex-project-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin-top:18px}
      .nex-project-card{padding:16px;border:1px solid var(--border-color,#ddd);border-radius:12px;text-align:left;background:transparent;color:inherit;cursor:pointer}
      .nex-project-card:hover{border-color:var(--accent,#777)}
      .nex-workspace{position:fixed;inset:0;z-index:1000;background:var(--background,#10121a);color:var(--text-color,#fff);padding:24px;overflow:auto}
      .nex-workspace-inner{max-width:1100px;margin:auto}
      .nex-workspace textarea{width:100%;min-height:55vh;margin:16px 0;padding:16px;border-radius:10px;background:var(--surface,#1b1e29);color:inherit;border:1px solid #555;font:14px/1.6 monospace}
      .nex-workspace input,.nex-workspace select,.nex-password-form input{padding:11px;border-radius:8px;border:1px solid #777;background:var(--surface,#1b1e29);color:inherit}
      .nex-workspace button,.nex-project-area button,.nex-password-form button{padding:10px 14px;border-radius:8px;cursor:pointer;margin:4px}
      .nex-muted{opacity:.7;font-size:13px}
      .nex-password-form{display:grid;gap:10px;margin-top:18px}
      .nex-password-form input{width:100%}
    `;
    document.head.appendChild(style);

    async function request(url, options = {}) {
        const response = await fetch(url, {
            credentials: "same-origin",
            ...options
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.detail || "Request failed.");
        return data;
    }

    function makeButton(label, action) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.addEventListener("click", action);
        return button;
    }

    function installDashboard() {
        const dashboard = $("dashboard-screen");
        if (!dashboard || $("nex-project-area")) return;

        const area = document.createElement("section");
        area.id = "nex-project-area";
        area.className = "nex-project-area";
        area.innerHTML = `
          <div class="nex-project-head">
            <div><h2>Your projects</h2><p class="nex-muted">Create, upload, save and reopen your files.</p></div>
            <div id="nex-project-actions"></div>
          </div>
          <div id="nex-project-list" class="nex-project-list"></div>
          <p id="nex-project-message" class="nex-muted"></p>`;
        dashboard.appendChild(area);

        $("nex-project-actions").append(
            makeButton("＋ Create a file", createBlankProject),
            makeButton("↑ Upload a file", uploadProject)
        );
    }

    async function refreshProjects() {
        installDashboard();
        const list = $("nex-project-list");
        if (!list) return;
        list.replaceChildren();

        try {
            const data = await request("/api/projects");
            if (!data.projects.length) {
                list.textContent = "No saved projects yet. Create or upload your first file.";
                return;
            }

            data.projects.forEach(project => {
                const card = document.createElement("button");
                card.type = "button";
                card.className = "nex-project-card";

                const title = document.createElement("strong");
                title.textContent = project.name;
                const filename = document.createElement("div");
                filename.className = "nex-muted";
                filename.textContent = project.filename;
                const size = document.createElement("div");
                size.className = "nex-muted";
                size.textContent = `${(project.size / 1024).toFixed(1)} KB`;

                card.append(title, filename, size);
                card.addEventListener("click", () => openProject(project.id));
                list.appendChild(card);
            });
        } catch (error) {
            $("nex-project-message").textContent = error.message;
        }
    }

    function createBlankProject() {
        const name = prompt("Name your new file:", "Untitled project");
        if (name === null) return;
        const extension = prompt("Choose a file type: txt, csv or json", "txt");
        if (extension === null) return;
        const ext = extension.trim().toLowerCase().replace(".", "");
        if (!["txt", "csv", "json"].includes(ext)) {
            alert("Choose txt, csv or json.");
            return;
        }

        request("/api/projects", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({name: name.trim(), filename: `untitled.${ext}`})
        }).then(data => {
            refreshProjects();
            openProject(data.project.id);
        }).catch(error => alert(error.message));
    }

    function uploadProject() {
        const picker = document.createElement("input");
        picker.type = "file";
        picker.accept = ".csv,.xlsx,.json,.txt";
        picker.addEventListener("change", async () => {
            const file = picker.files[0];
            if (!file) return;
            if (file.size > 100 * 1024 * 1024) {
                alert("Files cannot exceed 100 MB.");
                return;
            }
            const form = new FormData();
            form.append("file", file);
            try {
                const data = await request("/api/projects/upload", {
                    method: "POST",
                    body: form
                });
                await refreshProjects();
                await openProject(data.project.id);
            } catch (error) {
                alert(error.message);
            }
        });
        picker.click();
    }

    function closeWorkspace() {
        $("nex-project-workspace")?.remove();
        currentProject = null;
        refreshProjects();
    }

    async function openProject(id) {
        try {
            const data = await request(`/api/projects/${encodeURIComponent(id)}`);
            currentProject = data.project;
            renderWorkspace(currentProject);
        } catch (error) {
            alert(error.message);
        }
    }

    function renderWorkspace(project) {
        $("nex-project-workspace")?.remove();

        const screen = document.createElement("section");
        screen.id = "nex-project-workspace";
        screen.className = "nex-workspace";

        const inner = document.createElement("div");
        inner.className = "nex-workspace-inner";

        const heading = document.createElement("h1");
        heading.textContent = "Project workspace";

        const name = document.createElement("input");
        name.id = "nex-project-name";
        name.value = project.name;
        name.maxLength = 100;
        name.setAttribute("aria-label", "Project name");

        const fileInfo = document.createElement("p");
        fileInfo.className = "nex-muted";
        fileInfo.textContent = `${project.filename} · ${project.editable ? "Editable file" : "Stored file — text editing unavailable"}`;

        const editor = document.createElement("textarea");
        editor.id = "nex-project-content";
        editor.spellcheck = false;
        editor.placeholder = project.editable ? "Start writing..." : "This file type is stored safely but cannot be edited here.";
        editor.value = project.content || "";
        editor.disabled = !project.editable;

        const message = document.createElement("p");
        message.className = "nex-muted";
        message.id = "nex-project-save-message";

        const save = makeButton("Save changes", saveProject);
        save.id = "nex-project-save";
        save.disabled = !project.editable;

        inner.append(
            makeButton("← Dashboard", closeWorkspace),
            heading,
            name,
            fileInfo,
            editor,
            save,
            message
        );
        screen.appendChild(inner);
        document.body.appendChild(screen);
    }

    async function saveProject() {
        if (!currentProject) return;
        const button = $("nex-project-save");
        const message = $("nex-project-save-message");
        button.disabled = true;
        message.textContent = "Saving...";

        try {
            const data = await request(`/api/projects/${encodeURIComponent(currentProject.id)}`, {
                method: "PATCH",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    name: $("nex-project-name").value.trim(),
                    content: $("nex-project-content").value
                })
            });
            currentProject = data.project;
            message.textContent = "Saved successfully.";
            refreshProjects();
        } catch (error) {
            message.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    }

    function installPasswordForm() {
        const dialog = $("account-settings-dialog");
        if (!dialog || $("nex-password-form")) return;

        const form = document.createElement("form");
        form.id = "nex-password-form";
        form.className = "nex-password-form";
        form.innerHTML = `
          <h3>Change password</h3>
          <input id="nex-current-password" type="password" autocomplete="current-password" placeholder="Current password" required>
          <input id="nex-new-password" type="password" autocomplete="new-password" minlength="8" maxlength="128" placeholder="New password (8–128 characters)" required>
          <input id="nex-confirm-password" type="password" autocomplete="new-password" minlength="8" maxlength="128" placeholder="Confirm new password" required>
          <button type="submit">Update password</button>
          <p id="nex-password-message" class="nex-muted"></p>`;
        form.addEventListener("submit", async event => {
            event.preventDefault();
            const current_password = $("nex-current-password").value;
            const new_password = $("nex-new-password").value;
            const confirm_password = $("nex-confirm-password").value;
            const message = $("nex-password-message");

            if (new_password !== confirm_password) {
                message.textContent = "The new passwords do not match.";
                return;
            }

            try {
                await request("/api/auth/change-password", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({current_password, new_password, confirm_password})
                });
                form.reset();
                message.textContent = "Password updated successfully.";
            } catch (error) {
                message.textContent = error.message;
            }
        });
        dialog.appendChild(form);
    }

    function wrapDashboard() {
        const original = window.showDashboard;
        // The existing app uses a local function, so refresh on dashboard visibility instead.
        const dashboard = $("dashboard-screen");
        if (!dashboard) return;
        new MutationObserver(() => {
            if (!dashboard.classList.contains("hidden")) {
                installDashboard();
                installPasswordForm();
                refreshProjects();
            }
        }).observe(dashboard, {attributes: true, attributeFilter: ["class"]});
    }

    function start() {
        installDashboard();
        installPasswordForm();
        wrapDashboard();

        const dashboard = $("dashboard-screen");
        if (dashboard && !dashboard.classList.contains("hidden")) refreshProjects();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
