const API = "/api/todos";
let currentStatus = "all";
let currentPriority = "all";

const listEl = document.getElementById("todo-list");
const emptyEl = document.getElementById("empty-msg");
const formEl = document.getElementById("create-form");
const titleEl = document.getElementById("title");
const descEl = document.getElementById("description");
const prioEl = document.getElementById("priority");

const PRIORITY_LABELS = { high: "Срочно", normal: "Обычная", low: "Не срочно" };

const show = (id, visible, display = "inline-block") => {
  document.getElementById(id).style.display = visible ? display : "none";
};

async function loadUser() {
  try {
    const res = await fetch("/api/me");
    if (!res.ok) return;
    const me = await res.json();

    const badge = document.getElementById("user-badge");
    badge.style.display = "block";
    badge.textContent = me.is_guest ? "👤 Гость" : `👤 ${me.username}`;

    // Кнопки входа/регистрации нужны только если Keycloak включён
    const authOn = me.keycloak_enabled;
    show("login-btn", authOn && me.is_guest);
    show("register-btn", authOn && me.is_guest);
    show("logout-btn", authOn && !me.is_guest);
    document.getElementById("guest-banner").hidden = !(authOn && me.is_guest);
  } catch (e) {
    console.error(e);
  }
}

async function fetchTodos() {
  try {
    const res = await fetch(
      `${API}?status=${currentStatus}&priority=${currentPriority}`
    );
    if (!res.ok) return;
    render(await res.json());
  } catch (e) {
    console.error(e);
  }
}

function render(todos) {
  listEl.innerHTML = "";
  emptyEl.hidden = todos.length > 0;

  todos.forEach((todo) => {
    const li = document.createElement("li");
    li.className = "todo-item prio-border-" + todo.priority + (todo.is_done ? " done" : "");
    li.innerHTML = `
      <input type="checkbox" ${todo.is_done ? "checked" : ""} data-id="${todo.id}" />
      <div class="todo-content">
        <div class="todo-title"></div>
        ${todo.description ? `<div class="todo-desc"></div>` : ""}
        <div class="todo-meta">
          <span class="prio prio-${todo.priority}"></span>
          <span class="todo-date">${new Date(todo.created_at).toLocaleString("ru-RU")}</span>
        </div>
      </div>
      <button class="delete-btn" data-id="${todo.id}" title="Удалить">✕</button>
    `;
    li.querySelector(".todo-title").textContent = todo.title;
    if (todo.description) li.querySelector(".todo-desc").textContent = todo.description;
    li.querySelector(".prio").textContent = PRIORITY_LABELS[todo.priority] || todo.priority;
    listEl.appendChild(li);
  });
}

listEl.addEventListener("change", async (e) => {
  if (e.target.type !== "checkbox") return;
  const id = e.target.dataset.id;
  await fetch(`${API}/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_done: e.target.checked }),
  });
  fetchTodos();
});

listEl.addEventListener("click", async (e) => {
  if (!e.target.classList.contains("delete-btn")) return;
  const id = e.target.dataset.id;
  if (!confirm("Удалить задачу?")) return;
  await fetch(`${API}/${id}`, { method: "DELETE" });
  fetchTodos();
});

formEl.addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = titleEl.value.trim();
  if (!title) return;
  const res = await fetch(API, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title,
      description: descEl.value.trim(),
      priority: prioEl.value,
    }),
  });
  if (!res.ok) return;
  titleEl.value = "";
  descEl.value = "";
  prioEl.value = "normal";
  fetchTodos();
});

document.querySelectorAll("#status-filters button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#status-filters button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentStatus = btn.dataset.status;
    fetchTodos();
  });
});

document.querySelectorAll("#priority-filters button").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#priority-filters button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentPriority = btn.dataset.priority;
    fetchTodos();
  });
});

loadUser();
fetchTodos();
