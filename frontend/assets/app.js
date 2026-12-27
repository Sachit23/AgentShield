import {describe, failure} from "./ui.js";

const $ = selector => document.querySelector(selector);
const query = $("#query");
const run = $("#run");
const history = [];
let busy = false;
let mode = null;

function connection(next) {
  mode = next;
  $("#connection").dataset.ready = Boolean(mode);
  $("#connection").textContent = mode === "demo" ? "Demo · rule-based" :
    mode === "live" ? "Live · Qwen3-0.6B" : "Disconnected";
  navigate();
}

function navigate() {
  const past = location.hash === "#history";
  $("#history").hidden = !past;
  $("#playground").hidden = past;
  $("h1").textContent = past ? "Request history" : "Request playground";
  for (const tab of document.querySelectorAll("nav a[href^='#']")) {
    if ((tab.hash === "#history") === past) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  $("#intro").textContent = past ? "Last 20 evaluations in this tab. Refresh to discard them." :
    mode === "demo" ? "Try sample requests using local rules. No model is loaded." :
    "Inspect proposed tool calls and the checks behind each decision.";
}

function reset() {
  $("#count").textContent = query.value.length + " / 512";
  run.disabled = busy || !query.value.trim();
  $("#result").hidden = $("#error").hidden = true;
  $("#empty").hidden = false;
  $("#duration").textContent = "";
  $("pre").textContent = "";
}

function render(entry) {
  const {data, elapsed} = entry;
  const values = describe(data);
  for (const [key, value] of Object.entries(values)) $("#" + key).textContent = value;
  $("#verdict").dataset.status = data.status;
  $("#guard").parentElement.classList.toggle("skip", !data.advisory);
  $("#duration").textContent = entry.mode + " · " + Math.round(elapsed) + " ms";
  $("details").open = false;
  $("pre").textContent = JSON.stringify(data, null, 2);
  $("#copy").textContent = "Copy JSON";
  $("#empty").hidden = $("#error").hidden = true;
  $("#result").hidden = false;
}

function updateHistory() {
  $("#total").textContent = history.length;
  $("#none").hidden = history.length > 0;
  $("#remove").disabled = !history.length;
  $("#entries").replaceChildren();
  for (const entry of history) {
    const link = document.createElement("button");
    const badge = document.createElement("b");
    badge.dataset.status = badge.textContent = entry.data.status;
    link.append(entry.text, badge);
    link.disabled = busy;
    link.onclick = () => {
      query.value = entry.text;
      reset();
      render(entry);
      location.hash = "playground";
    };
    $("#entries").append(link);
  }
}

async function checkHealth() {
  const r = await fetch("/health", {cache:"no-store", signal:AbortSignal.timeout(6000)});
  const status = await r.json();
  if (!r.ok || status.ready !== true || status.execution_enabled !== false ||
      !["demo","live"].includes(status.mode)) throw new Error("Check the AgentShield server.");
  connection(status.mode);
}

function setBusy(value) {
  busy = query.readOnly = value;
  for (const button of document.querySelectorAll("form button")) button.disabled = value;
  run.textContent = value ? "Evaluating…" : "Evaluate request →";
  run.disabled = value || !query.value.trim();
  $("#output").setAttribute("aria-busy", String(value));
  updateHistory();
}

$("form").onsubmit = async event => {
  event.preventDefault();
  const text = query.value.trim();
  if (!text || busy) return;
  reset();
  setBusy(true);
  $("#empty").hidden = true;
  $("#duration").textContent = "Evaluating…";
  try {
    await checkHealth();
    const start = performance.now();
    const response = await fetch("/v1/evaluate", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({query:text}), signal:AbortSignal.timeout(60000)
    });
    if (!response.ok) throw new Error(failure(response));
    const data = await response.json();
    const entry = {text, data, mode, elapsed:performance.now() - start};
    render(entry);
    history.unshift(entry);
    history.length = Math.min(20, history.length);
  } catch (error) {
    if (error instanceof TypeError) connection(null);
    $("#duration").textContent = "";
    $("#error").hidden = false;
    $("#error").textContent = error.name === "TimeoutError" ? "Request timed out. Try again." :
      error instanceof TypeError ? "Cannot reach the API. Restart the server and retry." : error.message;
  } finally {
    setBusy(false);
    if (matchMedia("(max-width:800px)").matches && !$("#playground").hidden) {
      $("#output").scrollIntoView({block:"nearest"});
    }
  }
};

query.oninput = reset;
query.onkeydown = event => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    event.preventDefault();
    $("form").requestSubmit();
  }
};
function edit(text) {
  query.value = text;
  reset();
  query.focus();
}
for (const button of document.querySelectorAll("#examples button")) {
  button.onclick = () => edit(button.textContent);
}
$("#clear").onclick = () => edit("");
$("#remove").onclick = () => {
  history.length = 0;
  if (!busy) edit("");
  updateHistory();
};
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("pre").textContent);
    $("#copy").textContent = "Copied";
  } catch {
    $("#copy").textContent = "Select the JSON above to copy";
  }
};
window.onhashchange = navigate;
navigate();
reset();
updateHistory();
checkHealth().catch(() => connection(null));
