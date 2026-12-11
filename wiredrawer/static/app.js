// Polls /api/layout for the current station graph and animates a train
// along each edge, looping from the host to its remote peer.

const SVG_NS = "http://www.w3.org/2000/svg";
const POLL_INTERVAL_MS = 2000;
const TRAIN_DURATION_MS = 1600;
const PROTOCOL_HUE = { tcp: 205, tcp6: 280 };

const mapEl = document.getElementById("map");
const statusEl = document.getElementById("status");

const linesGroup = document.createElementNS(SVG_NS, "g");
const stationsGroup = document.createElementNS(SVG_NS, "g");
const trainsGroup = document.createElementNS(SVG_NS, "g");
mapEl.append(linesGroup, stationsGroup, trainsGroup);

let currentStations = new Map(); // id -> {id, label, kind, x, y}
let currentEdges = []; // [{source, target, protocol, local_port, remote_port, state, key}]
const trainStart = new Map(); // edge key -> animation start time (performance.now() units)
const trainElements = new Map(); // edge key -> <circle> element

function edgeKey(edge) {
  return [edge.source, edge.target, edge.protocol, edge.local_port, edge.remote_port].join("|");
}

function colorForEdge(edge) {
  const baseHue = PROTOCOL_HUE[edge.protocol] ?? 140;
  const hue = (baseHue + (edge.remote_port % 40)) % 360;
  return `hsl(${hue}, 70%, 60%)`;
}

function reconcileStations() {
  stationsGroup.replaceChildren();
  for (const station of currentStations.values()) {
    const dot = document.createElementNS(SVG_NS, "circle");
    dot.setAttribute("class", `station-dot ${station.kind}`);
    dot.setAttribute("cx", station.x);
    dot.setAttribute("cy", station.y);
    dot.setAttribute("r", station.kind === "host" ? 0.06 : 0.045);
    stationsGroup.appendChild(dot);

    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("class", "station-label");
    label.setAttribute("x", station.x);
    label.setAttribute("y", station.y - 0.08);
    label.setAttribute("text-anchor", "middle");
    label.textContent = station.label;
    stationsGroup.appendChild(label);
  }
}

function reconcileEdges() {
  const seenKeys = new Set(currentEdges.map((edge) => edge.key));
  for (const key of trainStart.keys()) {
    if (!seenKeys.has(key)) trainStart.delete(key);
  }
  // Stagger new trains instead of starting every one at the same phase.
  for (const edge of currentEdges) {
    if (!trainStart.has(edge.key)) {
      trainStart.set(edge.key, performance.now() - Math.random() * TRAIN_DURATION_MS);
    }
  }

  linesGroup.replaceChildren();
  trainsGroup.replaceChildren();
  trainElements.clear();

  for (const edge of currentEdges) {
    const source = currentStations.get(edge.source);
    const target = currentStations.get(edge.target);
    if (!source || !target) continue;
    const color = colorForEdge(edge);

    const line = document.createElementNS(SVG_NS, "line");
    line.setAttribute("class", "line");
    line.setAttribute("x1", source.x);
    line.setAttribute("y1", source.y);
    line.setAttribute("x2", target.x);
    line.setAttribute("y2", target.y);
    line.setAttribute("stroke", color);
    linesGroup.appendChild(line);

    const train = document.createElementNS(SVG_NS, "circle");
    train.setAttribute("class", "train");
    train.setAttribute("fill", color);
    train.setAttribute("cx", source.x);
    train.setAttribute("cy", source.y);
    trainsGroup.appendChild(train);
    trainElements.set(edge.key, train);
  }
}

function applyLayout(data) {
  currentStations = new Map(data.stations.map((station) => [station.id, station]));
  currentEdges = data.edges.map((edge) => ({ ...edge, key: edgeKey(edge) }));
  reconcileStations();
  reconcileEdges();
}

function tick(now) {
  for (const edge of currentEdges) {
    const trainEl = trainElements.get(edge.key);
    const start = trainStart.get(edge.key);
    if (!trainEl || start === undefined) continue;
    const source = currentStations.get(edge.source);
    const target = currentStations.get(edge.target);
    if (!source || !target) continue;

    const fraction = ((now - start) % TRAIN_DURATION_MS) / TRAIN_DURATION_MS;
    const x = source.x + (target.x - source.x) * fraction;
    const y = source.y + (target.y - source.y) * fraction;
    trainEl.setAttribute("cx", x.toFixed(4));
    trainEl.setAttribute("cy", y.toFixed(4));
  }
  requestAnimationFrame(tick);
}

async function poll() {
  try {
    const response = await fetch("/api/layout", { cache: "no-store" });
    if (!response.ok) throw new Error(`unexpected status ${response.status}`);
    const data = await response.json();
    applyLayout(data);
    const count = data.edges.length;
    statusEl.textContent = `tracking ${count} connection${count === 1 ? "" : "s"}`;
  } catch (err) {
    statusEl.textContent = "disconnected from wiredrawer – retrying…";
  }
}

poll();
setInterval(poll, POLL_INTERVAL_MS);
requestAnimationFrame(tick);
