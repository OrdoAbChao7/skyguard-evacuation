import { act, fireEvent, render, renderHook, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import ThemeSettings, { DEFAULT_THEME, useWorkspaceTheme } from '../ThemeSettings';

describe('ThemeSettings 自定义主题色', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('style');
  });

  afterEach(() => {
    localStorage.clear();
  });

  it('默认加载市政晴岚日间主题并保持安全四态语义色独立', () => {
    const { result } = renderHook(() => useWorkspaceTheme());
    expect(result.current.theme).toEqual(DEFAULT_THEME);
    expect(result.current.mode).toBe('light');
    const vars = result.current.style as Record<string, string>;
    expect(vars['--accent']).toBe('#1b4332');
    expect(vars['--ok']).toBe('#059669');
    expect(vars['--warn']).toBe('#b45309');
    expect(vars['--bad']).toBe('#dc2626');
    expect(vars['--degraded']).toBe('#7c3aed');
  });

  it('支持快捷主题色、Hex 直填与高亮度主题色下的文字对比度自适应', () => {
    render(<ThemeSettings />);
    const swatch = screen.getByRole('button', { name: '主题色 政务靛蓝' });
    act(() => {
      fireEvent.click(swatch);
    });
    expect(document.documentElement.style.getPropertyValue('--accent')).toBe('#1e3a5f');
    expect(document.documentElement.style.getPropertyValue('--rail-fg')).toBe('#f2f8f5');

    const hexInput = screen.getByLabelText('主题色色值');
    act(() => {
      fireEvent.change(hexInput, { target: { value: '#f59e0b' } });
    });
    expect(document.documentElement.style.getPropertyValue('--accent')).toBe('#f59e0b');
    // 高亮琥珀色栏底自动切为深色文字，保障可读性
    expect(document.documentElement.style.getPropertyValue('--rail-fg')).toBe('#0f1f17');
  });

  it('支持切换暗色预设并一键恢复默认配色', () => {
    render(<ThemeSettings />);
    act(() => {
      fireEvent.click(screen.getByRole('button', { name: /极夜深蓝/ }));
    });
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(document.documentElement.style.getPropertyValue('--bg')).toBe('#080d1a');

    act(() => {
      fireEvent.click(screen.getByRole('button', { name: '恢复默认配色' }));
    });
    expect(document.documentElement.dataset.theme).toBe('light');
    expect(document.documentElement.style.getPropertyValue('--accent')).toBe('#1b4332');
  });
});
