import { useState } from 'react';
import { api } from '../api';

export default function OnChainPanel() {
  const [userId, setUserId] = useState('');
  const [record, setRecord] = useState(null);
  const [verifyRes, setVerifyRes] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);

  async function lookup(id) {
    setBusy(true);
    setErr(null);
    setVerifyRes(null);
    try {
      const res = await api.onchain(id);
      setRecord(res);
    } catch (e) {
      setErr(String(e));
      setRecord(null);
    } finally {
      setBusy(false);
    }
  }

  async function anchor() {
    if (!userId) return;
    setBusy(true);
    setErr(null);
    try {
      await api.anchor(userId);
      const res = await api.onchain(userId);
      setRecord(res);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    if (!userId) return;
    setBusy(true);
    setErr(null);
    try {
      const res = await api.verify(userId);
      setVerifyRes(res);
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>
        On-Chain Verifier{' '}
        <span className="muted">simulated ledger backed by SocialReputation.sol</span>
      </h2>

      <div className="row">
        <input
          type="number"
          placeholder="user id (e.g. 0)"
          value={userId}
          onChange={(e) => setUserId(e.target.value)}
        />
        <button className="action" disabled={busy || userId === ''} onClick={() => lookup(userId)}>
          Look up
        </button>
        <button className="action secondary" disabled={busy || userId === ''} onClick={anchor}>
          Anchor now
        </button>
        <button className="action secondary" disabled={busy || userId === ''} onClick={verify}>
          Recompute & verify
        </button>
      </div>

      {err && <div className="error" style={{ marginTop: 12 }}>{err}</div>}

      {record && (
        <div style={{ marginTop: 16 }}>
          <p>
            <span className="tag human">{record.username}</span>{' '}
            <span className="muted">user {record.user_id}</span>
          </p>
          <p className="hash">address: {record.address}</p>
          {record.latest && (
            <div className="result-line">
              Latest block #{record.latest.block} · score{' '}
              <strong>{record.latest.score}</strong> · verifier{' '}
              {record.latest.verifier}
              <br />
              evidence: <span className="hash">{record.latest.evidence_hash}</span>
            </div>
          )}
          <table style={{ marginTop: 14 }}>
            <thead>
              <tr>
                <th>Block</th>
                <th>Score</th>
                <th>Evidence hash</th>
                <th>Timestamp</th>
                <th>Verifier</th>
              </tr>
            </thead>
            <tbody>
              {[...record.history]
                .slice()
                .reverse()
                .map((h) => (
                  <tr key={h.block}>
                    <td>{h.block}</td>
                    <td>{h.score}</td>
                    <td className="hash">{h.evidence_hash.slice(0, 18)}…</td>
                    <td>{new Date(h.timestamp * 1000).toLocaleString()}</td>
                    <td>{h.verifier}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}

      {verifyRes && (
        <div
          className={`result-line ${verifyRes.match ? 'ok' : 'fail'}`}
          style={{ marginTop: 14 }}
        >
          {verifyRes.match
            ? 'INTEGRITY OK — recomputed evidence hash matches the on-chain record.'
            : 'INTEGRITY FAILED — recomputed hash differs from the on-chain record.'}
          <br />
          recomputed: <span className="hash">{verifyRes.recomputed_hash}</span>
          <br />
          on-chain: <span className="hash">{verifyRes.onchain_latest}</span>
        </div>
      )}
    </div>
  );
}
