import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import TimeSegmentSwitch, { type TimeSegment } from './TimeSegmentSwitch';
import ThemeSettings from './ThemeSettings';
import './TopBar.css';

const pages = [
  ['/live', '现场总览'],
  ['/plan', '预案推演'],
  ['/replay', '决策回放'],
  ['/audit', '审计记录'],
  ['/sanyang', '三阳广场'],
] as const;

const segmentKey = 'skyguard-time-segment';
function savedSegment(): TimeSegment {
  const value = localStorage.getItem(segmentKey);
  return value === 'entry' || value === 'active' || value === 'exit' ? value : 'entry';
}

export default function TopBar({ showSegments = false, onSegmentChange }: { showSegments?: boolean; onSegmentChange?: (value: TimeSegment) => void }) {
  const [segment, setSegment] = useState<TimeSegment>(savedSegment);
  const [message] = useState('');
  const choose = (value: TimeSegment) => {
    localStorage.setItem(segmentKey, value);
    setSegment(value);
    onSegmentChange?.(value);
  };
  return (
    <header className="sg-topbar">
      <Link className="sg-brand" to="/live">
        <span className="sg-mark">S</span>
        <span>
          SKYGUARD
          <small>研究原型 · 辅助决策</small>
        </span>
      </Link>
      <nav aria-label="主导航">
        {pages.map(([to, label]) => (
          <NavLink key={to} to={to} className={({ isActive }) => (isActive ? 'active' : undefined)}>
            {label}
          </NavLink>
        ))}
      </nav>
      {showSegments ? <TimeSegmentSwitch value={segment} onChange={choose} /> : null}
      <div className="sg-top-actions">
        <span className="sg-local-tag">
          <i aria-hidden="true" />
          本地演示
        </span>
        <ThemeSettings />
        <Link className="sg-login" to="/login">
          登录
        </Link>
        {message ? (
          <span className="sg-top-message" role="status">
            {message}
          </span>
        ) : null}
      </div>
    </header>
  );
}
