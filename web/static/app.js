const stateFields = ["total_inputs", "completed_automations", "failed_steps", "current_step", "system_state"];
const mirrorFields = {
  total_inputs: ["total_inputs_shadow"],
  completed_automations: ["completed_automations_shadow"],
  failed_steps: ["failed_steps_shadow"],
  current_step: ["current_step_shadow"]
};
const manualRows = [];

async function loadOptions() {
  const browsers = await fetch("/api/browsers").then(r => r.json());
  const workflows = await fetch("/api/workflows").then(r => r.json());
  const browserSelect = document.getElementById("browser");
  const workflowSelect = document.getElementById("workflow");

  browsers.browsers.forEach(name => {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    browserSelect.appendChild(option);
  });

  workflows.workflows.forEach(path => {
    const option = document.createElement("option");
    option.value = path;
    option.textContent = path;
    workflowSelect.appendChild(option);
  });
}

function logEvent(message) {
  const target = document.getElementById("events");
  target.textContent = `${message}\n${target.textContent}`.trim();
}

async function addManualRow() {
  manualRows.push({
    name: document.getElementById("name").value,
    email: document.getElementById("email").value,
    city: document.getElementById("city").value
  });
  await fetch("/api/input/manual", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows: manualRows })
  });
  logEvent(`manual rows loaded: ${manualRows.length}`);
}

async function uploadCsv() {
  const file = document.getElementById("csvFile").files[0];
  if (!file) return;
  const body = new FormData();
  body.append("file", file);
  const response = await fetch("/api/input/csv", { method: "POST", body });
  const data = await response.json();
  logEvent(`csv rows loaded: ${data.rows}`);
}

async function startAutomation() {
  await fetch("/api/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      browser: document.getElementById("browser").value,
      workflow_path: document.getElementById("workflow").value
    })
  });
  logEvent("automation started");
}

async function simplePost(url, message) {
  await fetch(url, { method: "POST" });
  logEvent(message);
}

function connectSocket() {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${protocol}://${location.host}/ws`);

  socket.addEventListener("open", () => socket.send("ready"));
  socket.addEventListener("message", ({ data }) => {
    const event = JSON.parse(data);
    if (event.type === "metrics") {
      stateFields.forEach(field => {
        document.getElementById(field).textContent = event.payload[field] ?? "-";
        (mirrorFields[field] || []).forEach(targetId => {
          const target = document.getElementById(targetId);
          if (target) {
            target.textContent = event.payload[field] ?? "-";
          }
        });
      });
    }
    if (event.type === "step_started") {
      document.getElementById("current_step").textContent = event.payload.step_id;
    }
    if (event.type === "state_changed") {
      document.getElementById("system_state").textContent = event.payload.state;
    }
    logEvent(JSON.stringify(event, null, 2));
    socket.send("ack");
  });
}

document.getElementById("addRow").addEventListener("click", addManualRow);
document.getElementById("uploadCsv").addEventListener("click", uploadCsv);
document.getElementById("start").addEventListener("click", startAutomation);
document.getElementById("pause").addEventListener("click", () => simplePost("/api/pause", "pause requested"));
document.getElementById("resume").addEventListener("click", () => simplePost("/api/resume", "resume requested"));
document.getElementById("override").addEventListener("click", () => simplePost("/api/manual-override", "manual override confirmed"));

loadOptions();
connectSocket();
