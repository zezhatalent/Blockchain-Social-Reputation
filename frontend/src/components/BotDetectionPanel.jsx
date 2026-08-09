import { useEffect, useState } from 'react';
import { api } from '../api';

export default function BotDetectionPanel() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    api
      .bots()
      .then((d) => {
        setData(d);
        setErr(null);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <div className="panel error">{err}</div>;
  if (!data) return <div className="panel">Running bot detection…</div>;

  const ev = data.evaluation;
  const flaggedBots = data.flagged_users.filter((u) => u.cluster >= 0).length;
  const flaggedHumans = data.flagged_users.length - flaggedBots;

  return (
    <>
      <div className="grid">
        <div className="card">
          <div className="label">Precision</div>
          <div className="value good">{(ev.precision * 100).toFixed(1)}%</div>
        </div>
        <div className="card">
          <div className="label">Recall</div>
          <div className="value good">{(ev.recall * 100).toFixed(1)}%</div>
        </div>
        <div className="card">
          <div className="label">F1</div>
          <div className="value good">{ev.f1.toFixed(3)}</div>
        </div>
        <div className="card">
          <div className="label">True bots / flagged</div>
          <div className="value info">
            {ev.true_bots} / {ev.flagged}
          </div>
        </div>
        <div className="card">
          <div className="label">False positives (humans flagged)</div>
          <div className="value bad">{ev.false_positives}</div>
        </div>
      </div>

      <div className="panel">
        <h2>
          Communities <span className="muted">modularity clustering + coordination score</span>
        </h2>
        <table>
          <thead>
            <tr>
              <th>Community</th>
              <th>Size</th>
              <th>Temporal coordination</th>
              <th>Verdict</th>
            </tr>
          </thead>
          <tbody>
            {data.communities.map((c) => (
              <tr key={c.community_id}>
                <td>{c.community_id}</td>
                <td>{c.size}</td>
                <td>{c.coordination.toFixed(3)}</td>
                <td>
                  <span className={`tag ${c.coordination > 0.35 ? 'bot' : 'human'}`}>
                    {c.coordination > 0.35 ? 'coordinated pod' : 'organic'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">
          Coordination = mean pairwise Jaccard overlap of 1-hour activity
          time-bins inside the community. Coordinated bots fire at near-identical
          times; humans act at all hours.
        </p>
      </div>

      <div className="panel">
        <h2>
          Flagged Accounts{' '}
          <span className="muted">
            {data.flagged_users.length} flagged · {flaggedBots} real bots · {flaggedHumans} humans
          </span>
        </h2>
        <table>
          <thead>
            <tr>
              <th>User id</th>
              <th>Username</th>
              <th>Bot probability</th>
              <th>Reputation</th>
              <th>Cluster</th>
            </tr>
          </thead>
          <tbody>
            {data.flagged_users.map((u) => (
              <tr key={u.user_id}>
                <td>{u.user_id}</td>
                <td>{u.username}</td>
                <td>{u.bot_probability.toFixed(3)}</td>
                <td>{u.score.toFixed(1)}</td>
                <td>{u.cluster >= 0 ? u.cluster : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
