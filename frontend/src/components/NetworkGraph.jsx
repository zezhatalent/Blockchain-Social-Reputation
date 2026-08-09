import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';

const W = 960;
const H = 620;
const CLUSTER_COLORS = [
  '#7dd3fc', '#f9a8d4', '#a7f3d0', '#fde68a',
  '#c4b5fd', '#fca5a5', '#a5f3fc', '#fbbf24',
  '#86efac', '#f0abfc',
];

// Very small self-contained force-directed layout (no d3 dependency).
function simulate(nodes, links, iterations = 200) {
  const n = nodes.length;
  const idx = new Map();
  nodes.forEach((nd, i) => {
    const a = (2 * Math.PI * i) / Math.max(n, 1);
    nd.x = W / 2 + Math.cos(a) * (W / 3);
    nd.y = H / 2 + Math.sin(a) * (H / 3);
    nd.vx = 0;
    nd.vy = 0;
    idx.set(nd.id, i);
  });

  const k = Math.sqrt((W * H) / Math.max(n, 1));

  for (let it = 0; it < iterations; it++) {
    // repulsion (O(n^2))
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const a = nodes[i];
        const b = nodes[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 1) d2 = 1;
        const d = Math.sqrt(d2);
        const f = (k * k) / d2;
        const fx = (f * dx) / d;
        const fy = (f * dy) / d;
        a.vx -= fx;
        a.vy -= fy;
        b.vx += fx;
        b.vy += fy;
      }
    }
    // springs (O(E))
    for (const l of links) {
      const i = idx.get(l.source);
      const j = idx.get(l.target);
      if (i === undefined || j === undefined) continue;
      const a = nodes[i];
      const b = nodes[j];
      let dx = b.x - a.x;
      let dy = b.y - a.y;
      let d = Math.sqrt(dx * dx + dy * dy);
      if (d < 1) d = 1;
      const f = (d * d) / k;
      const fx = (f * dx) / d;
      const fy = (f * dy) / d;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }
    for (const nd of nodes) {
      nd.vx *= 0.82;
      nd.vy *= 0.82;
      nd.x += nd.vx;
      nd.y += nd.vy;
      nd.x += (W / 2 - nd.x) * 0.01;
      nd.y += (H / 2 - nd.y) * 0.01;
    }
  }
  return { nodes, idx };
}

function nodeColor(node) {
  if (node.isBot) return node.flagged ? '#f85149' : '#d29922';
  if (node.cluster >= 0) return CLUSTER_COLORS[node.cluster % CLUSTER_COLORS.length];
  return '#58a6ff';
}

export default function NetworkGraph() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    api
      .graph()
      .then((d) => {
        setData(d);
        setErr(null);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  const sim = useMemo(() => {
    if (!data) return null;
    return simulate(
      data.nodes.map((nd) => ({ ...nd })),
      data.links.map((l) => ({ ...l }))
    );
  }, [data]);

  if (err) return <div className="panel error">{err}</div>;
  if (!data || !sim) return <div className="panel">Loading network graph…</div>;

  const bots = data.nodes.filter((nd) => nd.isBot).length;
  const humans = data.nodes.length - bots;

  return (
    <div className="panel">
      <h2>
        Interaction Graph{' '}
        <span className="muted">
          {data.nodes.length}/{data.total_nodes} nodes · {data.links.length}/{data.total_edges} edges
        </span>
      </h2>
      <svg className="graph" viewBox={`0 0 ${W} ${H}`}>
        <g>
          {data.links.map((l, i) => {
            const s = sim.idx.get(l.source);
            const t = sim.idx.get(l.target);
            if (s === undefined || t === undefined) return null;
            const a = sim.nodes[s];
            const b = sim.nodes[t];
            const opacity = Math.min(0.35, 0.12 + l.weight * 0.02);
            return (
              <line
                key={i}
                x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke="#30363d"
                strokeWidth={Math.min(2.5, 0.4 + l.weight * 0.3)}
                opacity={opacity}
              />
            );
          })}
        </g>
        <g>
          {sim.nodes.map((nd) => (
            <circle
              key={nd.id}
              cx={nd.x}
              cy={nd.y}
              r={nd.isBot ? 3.2 : 4 + (nd.score / 100) * 4}
              fill={nodeColor(nd)}
              stroke={nd.flagged ? '#f85149' : '#0d1117'}
              strokeWidth={nd.flagged ? 1.6 : 0.8}
            >
              <title>
                {nd.username} · score {nd.score} · {nd.isBot ? 'bot' : 'human'}
                {nd.flagged ? ' (flagged)' : ''}
              </title>
            </circle>
          ))}
        </g>
      </svg>
      <div className="legend">
        <span><span className="dot" style={{ background: '#58a6ff' }} />human ({humans})</span>
        <span><span className="dot" style={{ background: '#d29922' }} />unflagged bot</span>
        <span><span className="dot" style={{ background: '#f85149' }} />flagged bot ({bots})</span>
        <span>node size = reputation score</span>
      </div>
    </div>
  );
}
