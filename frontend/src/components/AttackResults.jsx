import { useEffect, useState } from 'react';
import { api } from '../api';

export default function AttackResults() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    api
      .attacks()
      .then((d) => {
        setData(d);
        setErr(null);
      })
      .catch((e) => setErr(String(e)));
  }, []);

  if (err) return <div className="panel error">{err}</div>;
  if (!data) return <div className="panel">Running attack simulation…</div>;

  const s = data.summary;

  return (
    <>
      <div className="grid">
        <div className="card">
          <div className="label">Reputation score change (avg)</div>
          <div className="value good">{s.avg_reputation_score_change_pct}%</div>
        </div>
        <div className="card">
          <div className="label">Naive follower-count change (avg)</div>
          <div className="value bad">+{s.avg_naive_popularity_change_pct}%</div>
        </div>
        <div className="card">
          <div className="label">Follower-attack resistance</div>
          <div className="value info">{s.avg_follower_attack_resistance}%</div>
        </div>
        <div className="card">
          <div className="label">Pod-attack resistance</div>
          <div className="value info">{s.avg_pod_attack_resistance}%</div>
        </div>
      </div>

      <div className="panel">
        <h2>
          Per-target attacks{' '}
          <span className="muted">
            resistance index = % of baseline score preserved
          </span>
        </h2>
        <table>
          <thead>
            <tr>
              <th>Target</th>
              <th>Baseline</th>
              <th>Follower attack</th>
              <th>Naive delta</th>
              <th>Follower resistance</th>
              <th>Engagement pod</th>
              <th>Naive delta</th>
              <th>Pod resistance</th>
            </tr>
          </thead>
          <tbody>
            {data.targets.map((t) => (
              <tr key={t.target}>
                <td>{t.username}</td>
                <td>{t.baseline_score.toFixed(2)}</td>
                <td>
                  {t.follower_attack.score_after.toFixed(2)}{' '}
                  <span className="muted">
                    ({t.follower_attack.score_delta_pct > 0 ? '+' : ''}
                    {t.follower_attack.score_delta_pct}%)
                  </span>
                </td>
                <td className={t.follower_attack.naive_popularity_delta_pct > 0 ? '' : ''}>
                  +{t.follower_attack.naive_popularity_delta_pct.toFixed(0)}%
                </td>
                <td>
                  <span className={`tag ${t.follower_attack.resistance_index > 90 ? 'human' : 'bot'}`}>
                    {t.follower_attack.resistance_index}%
                  </span>
                </td>
                <td>
                  {t.pod_attack.score_after.toFixed(2)}{' '}
                  <span className="muted">
                    ({t.pod_attack.score_delta_pct > 0 ? '+' : ''}
                    {t.pod_attack.score_delta_pct}%)
                  </span>
                </td>
                <td>+{t.pod_attack.naive_popularity_delta_pct.toFixed(0)}%</td>
                <td>
                  <span className={`tag ${t.pod_attack.resistance_index > 90 ? 'human' : 'bot'}`}>
                    {t.pod_attack.resistance_index}%
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">{s.interpretation}</p>
      </div>
    </>
  );
}
