import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import TimeSegmentSwitch, { type TimeSegment } from './TimeSegmentSwitch';
import './TopBar.css';

const pages = [['/plan', '预案推演'], ['/live', '现场总览'], ['/sanyang', '三阳广场'], ['/replay', '决策回放'], ['/audit', '审计记录']] as const;
const segmentKey = 'skyguard-time-segment';
function savedSegment(): TimeSegment {
  const value = localStorage.getItem(segmentKey);
  return value === 'entry' || value === 'active' || value === 'exit' ? value : 'entry';
}

export default function TopBar({ showSegments = false, onSegmentChange }: { showSegments?: boolean; onSegmentChange?: (value: TimeSegment) => void }) {
  const [segment, setSegment] = useState<TimeSegment>(savedSegment);
  const [message] = useState('');
  const choose = (value: TimeSegment) => { localStorage.setItem(segmentKey, value); setSegment(value); onSegmentChange?.(value); };
  return (
    <header className="sg-topbar">
      <Link className="sg-brand" to="/plan"><span className="sg-mark">S</span><span>SKYGUARD<small>研究原型 · 辅助决策</small></span></Link>
      {showSegments ? <TimeSegmentSwitch value={segment} onChange={choose} /> : null}
      <nav aria-label="主导航">{pages.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}</nav>
      <div className="sg-top-actions"><span className="sg-local-tag"><i />本地演示</span><Link className="sg-login" to="/login">登录</Link>{message ? <span className="sg-top-message" role="status">{message}</span> : null}</div>
    </header>
  );
}
