import { useEffect, useState } from 'react';
import { api } from '../api';

export default function ReputationTable() {
  const [rows, setRows] = useState([]);
  const [globalHash, setGlobalHash] = useState(null);
  const [err, setErr] = useState(null);
  const [limit, setLimit] = useState(40);

  useEffect(() => {
    api
      .reputation()
      .then((r) => {
        setRows(r.records);
        setGlobalHash(r.global_evidence_hash);
        setErr(null);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <div className="panel error">{err}</div>;
  if (!rows.length) return <div className="panel">Loading reputation scores…</div>;

  const visible = rows.slice(0, limit);

  return (
    <div className="panel">
      <h2>
        Reputation Scores <span className="muted">EigenTrust · 0–100</span>
      </h2>
      <div className="row" style={{ marginBottom: 12 }}>
        <span className="muted">show</span>
        {[20, 40, 100, 0].map((n) => (
          <button
            key={n}
            className={`action secondary ${limit === n ? 'active' : ''}`}
            style={limit === n ? { color: '#0d1117', background: '#58a6ff' } : {}}
            onClick={() => setLimit(n)}
          >
            {n === 0 ? 'all' : n}
          </button>
        ))}
      </div>
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>User</th>
            <th>Score</th>
            <th>Trust</th>
            <th>Bot prob.</th>
            <th>Type</th>
            <th>Evidence hash</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((r) => (
            <tr key={r.user_id}>
              <td>{r.rank}</td>
              <td>
                <span className="dot" style={{ background: r.is_bot ? '#d29922' : '#58a6ff' }} />
                {r.username}
              </td>
              <td>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ minWidth: 42 }}>{r.score.toFixed(1)}</span>
                  <div className="bar-wrap" style={{ width: 90 }}>
                    <div className="bar" style={{ width: `${r.score}%` }} />
                  </div>
                </div>
              </td>
              <td>{r.trust}</td>
              <td>{r.bot_probability.toFixed(3)}</td>
              <td>
                <span className={`tag ${r.is_bot ? 'bot' : 'human'}`}>
                  {r.is_bot ? 'bot' : 'human'}
                </span>
              </td>
              <td className="hash" title={r.evidence_hash}>
                {r.evidence_hash.slice(0, 16)}…
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {globalHash && (
        <p className="muted" style={{ marginTop: 12 }}>
          Global evidence hash: <span className="hash">{globalHash}</span>
        </p>
      )}
    </div>
  );
}
