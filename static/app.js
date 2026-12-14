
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
    board.querySelectorAll(".task-card").forEach((card) => {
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
