import { useEffect, useState } from 'react';
import { api } from './api';
import NetworkGraph from './components/NetworkGraph';
import ReputationTable from './components/ReputationTable';
import BotDetectionPanel from './components/BotDetectionPanel';
import AttackResults from './components/AttackResults';
import OnChainPanel from './components/OnChainPanel';
import './styles.css';

const TABS = ['graph', 'reputation', 'bots', 'attacks', 'onchain'];

export default function App() {
  const [tab, setTab] = useState('graph');
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .info()
      .then(setInfo)
      .catch((e) => setError(String(e)));
  }, []);

  const f1 = info?.bot_detection?.evaluation?.f1;

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>Bot-Resistant Social Reputation</h1>
          <p className="subtitle">
            Blockchain + graph-analysis reputation with on-chain evidence
          </p>
        </div>
        {info && (
          <div className="badges">
            <span className="badge">users {info.graph?.num_humans + info.graph?.num_bots}</span>
            <span className="badge">bots {info.graph?.num_bots}</span>
            <span className="badge">detection F1 {typeof f1 === 'number' ? f1 : '–'}</span>
          </div>
        )}
      </header>

      {error && (
        <div className="error">
          API unreachable: {error} — start the backend with <code>start.bat</code>
        </div>
      )}

      <nav className="tabs">
        {TABS.map((t) => (
          <button
            key={t}
            className={`tab ${tab === t ? 'active' : ''}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </nav>

      <main>
        {tab === 'graph' && <NetworkGraph />}
        {tab === 'reputation' && <ReputationTable />}
        {tab === 'bots' && <BotDetectionPanel />}
        {tab === 'attacks' && <AttackResults />}
        {tab === 'onchain' && <OnChainPanel />}
      </main>

      <footer className="foot">
        Module 5 · Public Verifier — on-chain evidence via SocialReputation.sol
      </footer>
    </div>
  );
}
