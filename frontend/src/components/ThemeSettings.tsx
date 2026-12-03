import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { BgColorsOutlined } from '@ant-design/icons';
import './ThemeSettings.css';

export type WorkspaceTheme = { background: string; accent: string };

const KEY = 'skyguard.ui-theme.v5';
const THEME_EVENT = 'skyguard:theme-change';
export const DEFAULT_THEME: WorkspaceTheme = { background: '#f2f5f3', accent: '#1b4332' };

export const THEME_PRESETS: Array<{ name: string; background: string; accent: string }> = [
  { name: '市政晴岚', background: '#f2f5f3', accent: '#1b4332' },
  { name: '日光晴空', background: '#f1f5f9', accent: '#0284c7' },
  { name: '黑曜战术', background: '#090d16', accent: '#0284c7' },
  { name: '极夜深蓝', background: '#080d1a', accent: '#38bdf8' },
];

export const ACCENT_SWATCHES: Array<{ name: string; hex: string }> = [
  { name: '深林绿', hex: '#1b4332' },
  { name: '政务靛蓝', hex: '#1e3a5f' },
  { name: '长江松青', hex: '#0f5c5c' },
  { name: '战术天蓝', hex: '#0284c7' },
  { name: '沉稳绛紫', hex: '#5b21b6' },
  { name: '朱砂砖红', hex: '#9f1239' },
  { name: '暖陶琥珀', hex: '#b45309' },
  { name: '冷静石墨', hex: '#334155' },
];

const validHex = (value: unknown): value is string => typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value);

function normalizeHex(raw: string): string | null {
  const trimmed = raw.trim();
  const prefixed = trimmed.startsWith('#') ? trimmed : `#${trimmed}`;
  return validHex(prefixed) ? prefixed.toLowerCase() : null;
}

export function luminance(hex: string) {
  const values = [1, 3, 5]
    .map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(v => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722;
}

function mix(a: string, b: string, weight: number) {
  return (
    '#' +
    [1, 3, 5]
      .map(i =>
        Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - weight) + parseInt(b.slice(i, i + 2), 16) * weight)
          .toString(16)
          .padStart(2, '0'),
      )
      .join('')
  );
}

function loadTheme(): WorkspaceTheme {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const saved = JSON.parse(raw);
      if (validHex(saved?.background) && validHex(saved?.accent)) return saved;
      return DEFAULT_THEME;
    }
    return DEFAULT_THEME;
  } catch {
    return DEFAULT_THEME;
  }
}

export function computeThemeVars(theme: WorkspaceTheme): { vars: Record<string, string>; mode: 'dark' | 'light'; railBg: string } {
  const dark = luminance(theme.background) < 0.179;
  const isDefaultLight = theme.background === DEFAULT_THEME.background && theme.accent === DEFAULT_THEME.accent;
  const isCanonicalDark = theme.background === '#090d16' && theme.accent === '#0284c7';

  const foreground = isDefaultLight ? '#16241d' : dark ? '#e2e8f0' : '#0f172a';
  const surface = isDefaultLight
    ? '#ffffff'
    : isCanonicalDark
      ? '#0f1623'
      : dark
        ? mix(theme.background, '#7f9cc4', 0.055)
        : '#ffffff';
  const raised = isDefaultLight
    ? '#f6f9f7'
    : isCanonicalDark
      ? '#141e30'
      : dark
        ? mix(theme.background, '#9bb8df', 0.095)
        : mix(mix(theme.background, '#ffffff', 0.55), theme.accent, 0.04);
  const border = isDefaultLight
    ? '#dce6e0'
    : isCanonicalDark
      ? '#1e293b'
      : dark
        ? mix(theme.background, foreground, 0.16)
        : mix(mix(theme.background, foreground, 0.14), theme.accent, 0.08);
  const borderStrong = isDefaultLight
    ? '#bfd1c7'
    : isCanonicalDark
      ? '#334155'
      : dark
        ? mix(theme.background, foreground, 0.28)
        : mix(mix(theme.background, foreground, 0.24), theme.accent, 0.12);
  const line = isDefaultLight
    ? '#e6eee9'
    : dark
      ? '#162032'
      : mix('#e2e8f0', theme.accent, 0.06);
  const muted = isDefaultLight
    ? '#4d6558'
    : isCanonicalDark
      ? '#94a3b8'
      : mix(theme.background, foreground, 0.62);
  const faint = isDefaultLight
    ? '#677e71'
    : isCanonicalDark
      ? '#64748b'
      : mix(theme.background, foreground, dark ? 0.46 : 0.54);
  const accentText = luminance(theme.accent) > 0.36 ? '#04110f' : '#f0f9ff';

  const railBg = dark ? mix(theme.background, theme.accent, 0.2) : theme.accent;
  const railIsLight = luminance(railBg) > 0.36;
  const railFg = railIsLight ? '#0f1f17' : '#f2f8f5';
  const railMuted = railIsLight ? mix(railBg, '#0f1f17', 0.68) : mix(railBg, '#ffffff', 0.72);
  const railChipBg = railIsLight ? 'rgba(15, 31, 23, 0.10)' : 'rgba(255, 255, 255, 0.15)';
  const railFootBg = railIsLight ? 'rgba(15, 31, 23, 0.08)' : 'rgba(0, 0, 0, 0.18)';

  const vars: Record<string, string> = {
    '--bg': theme.background,
    '--panel': surface,
    '--panel-2': raised,
    '--text': foreground,
    '--muted': muted,
    '--faint': faint,
    '--border': border,
    '--border-strong': borderStrong,
    '--line': line,
    '--accent': theme.accent,
    '--accent-text': accentText,
    '--rail-bg': railBg,
    '--rail-fg': railFg,
    '--rail-muted': railMuted,
    '--rail-chip-bg': railChipBg,
    '--rail-foot-bg': railFootBg,
    '--ok': dark ? '#10b981' : '#059669',
    '--warn': dark ? '#f59e0b' : '#b45309',
    '--bad': dark ? '#ef4444' : '#dc2626',
    '--degraded': dark ? '#8b5cf6' : '#7c3aed',
    '--info': dark ? '#38bdf8' : '#0284c7',
  };

  return { vars, mode: dark ? 'dark' : 'light', railBg };
}

export function useWorkspaceTheme() {
  const [theme, setTheme] = useState<WorkspaceTheme>(loadTheme);
  const [storageError, setStorageError] = useState(false);

  useEffect(() => {
    const onStorage = () => setTheme(loadTheme());
    const onCustom = (event: Event) => {
      const detail = (event as CustomEvent<WorkspaceTheme>).detail;
      if (detail && validHex(detail.background) && validHex(detail.accent)) setTheme(detail);
    };
    window.addEventListener('storage', onStorage);
    window.addEventListener(THEME_EVENT, onCustom);
    return () => {
      window.removeEventListener('storage', onStorage);
      window.removeEventListener(THEME_EVENT, onCustom);
    };
  }, []);

  function update(next: WorkspaceTheme) {
    if (!validHex(next.background) || !validHex(next.accent)) return;
    setTheme(next);
    try {
      localStorage.setItem(KEY, JSON.stringify(next));
      setStorageError(false);
    } catch {
      setStorageError(true);
    }
    window.dispatchEvent(new CustomEvent<WorkspaceTheme>(THEME_EVENT, { detail: next }));
  }

  const { vars, mode, railBg } = computeThemeVars(theme);

  useEffect(() => {
    const root = document.documentElement;
    for (const [key, value] of Object.entries(vars)) {
      root.style.setProperty(key, value);
    }
    root.style.colorScheme = mode;
    root.dataset.theme = mode;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', railBg);
  }, [vars, mode, railBg]);

  const style = { ...vars, colorScheme: mode } as CSSProperties;
  return { theme, update, style, storageError, mode };
}

export default function ThemeSettings() {
  const { theme, update, storageError } = useWorkspaceTheme();
  const detailsRef = useRef<HTMLDetailsElement>(null);
  const [accentDraft, setAccentDraft] = useState(theme.accent);
  const [bgDraft, setBgDraft] = useState(theme.background);

  useEffect(() => {
    setAccentDraft(theme.accent);
    setBgDraft(theme.background);
  }, [theme.accent, theme.background]);

  useEffect(() => {
    const closeOnOutside = (event: PointerEvent) => {
      const element = detailsRef.current;
      if (element?.open && !element.contains(event.target as Node)) element.open = false;
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && detailsRef.current?.open) {
        detailsRef.current.open = false;
        detailsRef.current.querySelector('summary')?.focus();
      }
    };
    document.addEventListener('pointerdown', closeOnOutside);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutside);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, []);

  return (
    <details className="sg-theme" ref={detailsRef}>
      <summary>
        <BgColorsOutlined aria-hidden="true" />
        <span>主题色</span>
        <i className="sg-theme-dot" style={{ background: theme.accent }} aria-hidden="true" />
      </summary>
      <div className="sg-theme-pop">
        <strong>自定义主题色</strong>
        <p>全站即时生效并自动保存。安全四态语义色保持独立，不受主题覆盖。</p>

        <div className="sg-theme-section">快捷主题色</div>
        <div className="sg-theme-swatches" role="group" aria-label="快捷主题色">
          {ACCENT_SWATCHES.map(swatch => {
            const active = theme.accent.toLowerCase() === swatch.hex.toLowerCase();
            return (
              <button
                key={swatch.hex}
                type="button"
                className="sg-theme-swatch"
                title={`${swatch.name} (${swatch.hex})`}
                aria-label={`主题色 ${swatch.name}`}
                aria-pressed={active}
                style={{ '--swatch': swatch.hex } as CSSProperties}
                onClick={() => update({ ...theme, accent: swatch.hex })}
              />
            );
          })}
        </div>

        <div className="sg-theme-section">整体风格预设</div>
        <div className="sg-theme-presets">
          {THEME_PRESETS.map(preset => (
            <button
              key={preset.name}
              type="button"
              aria-pressed={theme.background === preset.background && theme.accent === preset.accent}
              onClick={() => update({ background: preset.background, accent: preset.accent })}
            >
              <i style={{ background: preset.background, borderColor: preset.accent }} aria-hidden="true" />
              <span>{preset.name}</span>
            </button>
          ))}
        </div>

        <div className="sg-theme-row">
          <span>主题色</span>
          <input
            aria-label="主题色色值"
            className="sg-theme-hex"
            type="text"
            spellCheck={false}
            maxLength={7}
            value={accentDraft}
            onChange={e => {
              setAccentDraft(e.target.value);
              const parsed = normalizeHex(e.target.value);
              if (parsed) update({ ...theme, accent: parsed });
            }}
            onBlur={() => setAccentDraft(theme.accent)}
          />
          <input
            aria-label="自定义主题色"
            type="color"
            value={theme.accent}
            onChange={e => update({ ...theme, accent: e.target.value })}
          />
        </div>

        <div className="sg-theme-row">
          <span>背景色</span>
          <input
            aria-label="背景色色值"
            className="sg-theme-hex"
            type="text"
            spellCheck={false}
            maxLength={7}
            value={bgDraft}
            onChange={e => {
              setBgDraft(e.target.value);
              const parsed = normalizeHex(e.target.value);
              if (parsed) update({ ...theme, background: parsed });
            }}
            onBlur={() => setBgDraft(theme.background)}
          />
          <input
            aria-label="自定义背景色"
            type="color"
            value={theme.background}
            onChange={e => update({ ...theme, background: e.target.value })}
          />
        </div>

        {storageError ? <p className="sg-theme-error">浏览器无法保存设置，本次预览仍有效。</p> : null}
        <button type="button" className="sg-theme-reset" onClick={() => update(DEFAULT_THEME)}>
          恢复默认配色
        </button>
      </div>
    </details>
  );
}
