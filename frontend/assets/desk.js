const el = id => document.getElementById(id);
const show = (id, visible) => { el(id).hidden = !visible; };
const put = (id, value) => { el(id).textContent = value; };
let model, active, running = false;

async function api(path = "", body) {
  const options = {cache:"no-store", signal:AbortSignal.timeout(60000)};
  if (body) Object.assign(options, {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
  });
  const response = await fetch("/v1/desk" + path, options);
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 503) throw Error("Assistant busy. Try again in two seconds.");
    throw Error(typeof data.detail === "string" ? data.detail : "Check the customer and message.");
  }
  return data;
}

async function task(fn) {
  if (running) return;
  running = true;
  show("problem", false);
  for (const control of document.querySelectorAll("button,textarea,select")) control.disabled = true;
  try { await fn(); }
  catch (error) {
    put("problem", error.name === "TimeoutError" || error instanceof TypeError
      ? "Connection interrupted. Refresh to check the ticket before retrying." : error.message);
    show("problem", true);
    el("problem").scrollIntoView({block:"nearest"});
  } finally {
    running = false;
    for (const control of document.querySelectorAll("button,textarea,select")) control.disabled = false;
    put("assist","✧ Prepare response");
    refreshButtons();
  }
}

function refreshButtons() {
  el("resolve").disabled = el("copyReply").disabled = !el("reply").value.trim();
  el("add").disabled = !el("update").value.trim();
}

function node(tag, value, cls = "") {
  const n = document.createElement(tag);
  n.className = cls;
  n.textContent = value;
  return n;
}

function pill(state) {
  const badge = node("span", state, "pill");
  badge.dataset.state = state;
  return badge;
}

function matches(t) {
  const filter = el("filter").value;
  return filter === "All" || (filter === "Open" ? t.state !== "Resolved" : t.state === filter);
}

function queue() {
  const tickets = model.tickets.filter(matches);
  const count = state => model.tickets.filter(t => t.state === state).length;
  put("summary", (model.tickets.length - count("Resolved")) + " open · " +
    count("Approval") + " awaiting approval · " + count("Resolved") + " resolved");
  el("list").replaceChildren();
  for (const t of tickets) {
    const button = node("button", "", "ticket");
    if (active?.id === t.id) button.setAttribute("aria-current", "true");
    const initials = t.name.split(" ").map(part => part[0]).join("");
    const content = node("div", "");
    const row = node("div", "", "row");
    row.append(node("strong", t.name), pill(t.state));
    content.append(row, node("p", t.message));
    button.append(node("span", initials, "avatar"), content);
    button.onclick = () => task(async () => {
      display(await api("/" + t.id));
      queue();
      el("desk").classList.add("focus");
    });
    el("list").append(button);
  }
  if (!tickets.length) el("list").append(node("p", "No tickets in this view."));
}

function display(t) {
  active = t;
  show("panel", !!t);
  show("blank", !t);
  if (!t) {
    el("desk").classList.remove("focus");
    return;
  }
  put("number", "Ticket #" + t.id + "  ·  Customer " + t.customer);
  put("state", t.state);
  el("state").dataset.state = t.state;
  put("name", t.name);
  put("message", t.message);
  show("start", t.state === "New");
  put("explain", model.mode === "demo" ? "Use local rules to check this request against the sample store."
    : "AgentTool proposes the action. AgentGuard checks eligible requests.");
  const order = t.order;
  show("order", !!order);
  if (order) {
    put("item", "#" + order.id + " · " + order.item);
    put("amount", "₹" + order.amount.toLocaleString("en-IN"));
    put("shipment", [order.state,order.tracking,order.location].filter(Boolean).join(" · "));
  }
  const notes = {
    Approval: "Check the order and customer before cancelling. No changes have been made yet.",
    Waiting: "Ask for the missing details. Add the complete follow-up below to continue.",
    "Awaiting reply": "Clarification saved locally. Add a customer follow-up when you have more details.",
    "Needs agent": "This request needs manual handling. No order changes were made.",
    Resolved: "Reply saved locally. No email was sent."
  };
  put("note", notes[t.state] || "");
  show("note", !!notes[t.state]);
  show("approval", t.state === "Approval");
  show("response", !["New","Approval"].includes(t.state));
  el("reply").value = t.draft;
  el("reply").readOnly = ["Resolved","Awaiting reply"].includes(t.state);
  show("resolve", !el("reply").readOnly);
  put("resolve", t.state === "Waiting" ? "Save & wait" : "Save & resolve");
  put("copyReply","Copy reply");
  show("follow", t.state !== "Resolved");
  el("update").value = "";
  el("follow").open = el("audit").open = false;
  el("events").replaceChildren(...t.events.map(e =>
    node("p", e.created + " UTC · " + e.kind + " — " + e.body)));
  show("trace", !!t.analysis);
  put("trace", JSON.stringify(t.analysis, null, 2));
}

async function load(ticket) {
  model = await api();
  put("connection", model.mode === "demo" ? "Demo · local rules" : "Live · Qwen3");
  el("connection").dataset.ready = true;
  const contacts = model.contacts.map(c => new Option(c.name + " · " + c.id,c.id));
  el("person").replaceChildren(...contacts);
  if (ticket && !matches(ticket)) el("filter").value = ticket.state === "Resolved" ? "Resolved" : "Open";
  const selected = model.tickets.find(t => t.id === active?.id && matches(t)) || model.tickets.find(matches);
  display(ticket || (selected ? await api("/" + selected.id) : null));
  queue();
}

function change(action, fields = {}) {
  task(async () => {
    if (action === "assist") put("assist","Checking request…");
    const updated = await api("/" + active.id, {version:active.version,action,...fields});
    // Render once so a subsequent queue refresh cannot close an open follow-up.
    const index = model.tickets.findIndex(t => t.id === updated.id);
    model.tickets[index] = updated;
    if (!matches(updated)) el("filter").value = updated.state === "Resolved" ? "Resolved" : "Open";
    display(updated);
    queue();
  });
}

el("create").onclick = () => { if (model) el("new").showModal(); };
el("ticketForm").onsubmit = event => {
  event.preventDefault();
  const message = el("request").value.trim();
  if (!message) return;
  const customer = Number(el("person").value);
  el("new").close();
  task(async () => {
    const ticket = await api("", {customer,message});
    el("request").value = "";
    el("filter").value = "Open";
    await load(ticket);
    el("desk").classList.add("focus");
  });
};
for (const close of document.querySelectorAll(".dismiss")) close.onclick = () => close.closest("dialog").close();
el("assist").onclick = () => change("assist");
el("decline").onclick = () => change("decline");
el("approve").onclick = () => {
  put("question", "Cancel order #" + active.order.id + "?");
  put("warning", active.name + " · " + active.order.item +
    ". This will cancel the order in the local store. No refund will be issued.");
  el("confirmation").showModal();
};
el("confirm").onclick = () => {
  el("confirmation").close();
  change("approve", {confirm_order:active.order.id});
};
el("reply").oninput = el("update").oninput = refreshButtons;
el("add").onclick = () => change("followup", {text:el("update").value.trim()});
el("resolve").onclick = () => change(active.state === "Waiting" ? "ask" : "resolve", {text:el("reply").value.trim()});
el("copyReply").onclick = async () => {
  try {
    await navigator.clipboard.writeText(el("reply").value);
    put("copyReply", "Copied");
  } catch { el("reply").select(); }
};
el("filter").onchange = el("reload").onclick = () => task(() => load());
el("back").onclick = () => el("desk").classList.remove("focus");
task(() => load());
