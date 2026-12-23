
document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
});

const projectSelect = document.querySelector("#task-project");
const milestoneSelect = document.querySelector("#task-milestone");
if (projectSelect && milestoneSelect) {
    const updateMilestones = () => {
        for (const option of milestoneSelect.options) {
            if (!option.value) continue;
            option.hidden = option.dataset.project !== projectSelect.value;
            option.disabled = option.hidden;
            if (option.hidden && option.selected) milestoneSelect.value = "";
        }
    };
    projectSelect.addEventListener("change", updateMilestones);
    updateMilestones();
}

const board = document.querySelector(".board");
if (board) {
    let dragged = null;
    let saving = false;
    board.querySelectorAll(".task-card[draggable=true]").forEach((card) => {
        card.addEventListener("dragstart", (event) => {
            if (saving) { event.preventDefault(); return; }
            dragged = card;
            event.dataTransfer.setData("text/plain", card.dataset.taskId);
            event.dataTransfer.effectAllowed = "move";
            card.classList.add("dragging");
        });
        card.addEventListener("dragend", () => {
            card.classList.remove("dragging");
            board.querySelectorAll(".drop-target").forEach((column) => column.classList.remove("drop-target"));
            dragged = null;
        });
    });
    board.querySelectorAll(".board-column").forEach((column) => {
        column.addEventListener("dragover", (event) => {
            if (dragged && !saving) { event.preventDefault(); column.classList.add("drop-target"); }
        });
        column.addEventListener("dragleave", (event) => {
            if (!column.contains(event.relatedTarget)) column.classList.remove("drop-target");
        });
        column.addEventListener("drop", async (event) => {
            event.preventDefault();
            column.classList.remove("drop-target");
            if (!dragged || saving) return;
            const card = dragged;
            if (card.closest(".board-column") === column) return;
            saving = true;
            const status = document.querySelector("#live-status");
            status.textContent = "Saving task status…";
            try {
                const body = new URLSearchParams({
                    csrf_token: document.querySelector("#board-csrf").value,
                    status: column.dataset.status
                });
                const response = await fetch(card.dataset.statusUrl, {
                    method: "POST", body, headers: { Accept: "application/json" }
                });
                if (!response.ok) throw new Error("The task could not be moved. Refresh the page and try again.");
                window.location.reload();
            } catch (error) {
                status.textContent = error.message;
                window.alert(error.message);
                saving = false;
            }
        });
    });
}

const assigneeSelect = document.querySelector("#task-assignee");
if (projectSelect && assigneeSelect) {
    const updateAssignees = () => {
        for (const option of assigneeSelect.options) {
            if (!option.value) continue;
            option.hidden = option.dataset.project !== projectSelect.value;
            option.disabled = option.hidden;
            if (option.hidden && option.selected) option.selected = false;
        }
        if (assigneeSelect.selectedIndex < 0) assigneeSelect.value = "";
    };
    projectSelect.addEventListener("change", updateAssignees);
    updateAssignees();
}

// Keep the project atlas layout preference on this browser only.
const layouts = document.querySelectorAll("[data-layout]");
const atlas = document.getElementById("dashboard-project-grid");
if (layouts.length && atlas) {
    function applyLayout(layout) {
        atlas.classList.toggle("list-layout", layout === "list");
        layouts.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.layout === layout)));
    }
    try { applyLayout((localStorage.getItem("forgentric-layout") || localStorage.getItem("devquest-layout")) === "list" ? "list" : "grid"); } catch { applyLayout("grid"); }
    layouts.forEach(button => button.addEventListener("click", () => {
        applyLayout(button.dataset.layout);
        try { localStorage.setItem("forgentric-layout", button.dataset.layout); } catch {}
    }));
}

// Preview personal appearance immediately, saving only when the form is submitted.
const appearanceForm = document.getElementById('appearance-form');
if (appearanceForm) {
    appearanceForm.addEventListener('change', () => {
        const values = new FormData(appearanceForm);
        for (const key of ['theme','accent','density','motion']) {
            document.documentElement.dataset[key] = values.get(key);
        }
    });
}
document.addEventListener('keydown', event => {
    if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.repeat ||
        event.target.closest('input,textarea,select,button,[contenteditable]')) return;
    const key = event.key.toLowerCase();
    if (!['o','c','n','s'].includes(key)) return;
    const link = document.querySelector('[data-shortcut="'+key+'"]');
    if (link) { event.preventDefault(); link.click(); }
});

// Check for team workspace changes without replacing an unsaved form.
const workspaceUpdate = document.getElementById('workspace-update');
if (workspaceUpdate) {
    let currentVersion = null;
    const checkWorkspace = async () => {
        if (document.hidden) return;
        try {
            const result = await fetch(workspaceUpdate.dataset.checkUrl, {headers:{Accept:'application/json'},cache:'no-store'});
            if (!result.ok) return;
            const data = await result.json();
            if (currentVersion !== null && currentVersion !== data.version) workspaceUpdate.hidden = false;
            if (currentVersion === null) currentVersion = data.version;
        } catch { /* Offline: retry on the next interval. */ }
    };
    checkWorkspace();
    setInterval(checkWorkspace, 15000);
}
