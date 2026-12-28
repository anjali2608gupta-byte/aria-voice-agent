'use client';

import { useEffect, useState } from 'react';
import { useRemoteParticipants, useRoomContext } from '@livekit/components-react';

const DEFAULTS = {
  speed: 1,
  tone: 'friendly',
  voice: 'simran',
  language: 'auto',
  length: 'short',
  custom: '',
};
const KEY = 'aria-settings';

const SELECTS = [
  ['tone', 'Tone', ['friendly', 'formal', 'empathetic']],
  ['voice', 'Voice', ['simran', 'kavya']],
  ['language', 'Language', ['auto', 'en', 'hi', 'hinglish']],
  ['length', 'Reply length', ['short', 'detailed']],
] as const;

export function SettingsPanel() {
  const room = useRoomContext();
  const others = useRemoteParticipants(); // call mein Aria
  const [open, setOpen] = useState(false);
  const [settings, setSettings] = useState(DEFAULTS);
  const [loaded, setLoaded] = useState(false);

  // refresh ke baad settings yaad rakho
  useEffect(() => {
    try {
      setSettings({ ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') });
    } catch {}
    setLoaded(true);
  }, []);

  // badlav par save karo aur Aria ko bhejo
  useEffect(() => {
    if (!loaded) return;
    try {
      localStorage.setItem(KEY, JSON.stringify(settings));
    } catch {}
    if (others.length === 0) return;
    const timer = setTimeout(() => {
      room.localParticipant
        .publishData(new TextEncoder().encode(JSON.stringify(settings)), {
          reliable: true,
          topic: 'settings',
        })
        .catch(console.error);
    }, 400);
    return () => clearTimeout(timer);
  }, [settings, loaded, others.length, room]);

  const set = (key: string, value: string | number) => setSettings((s) => ({ ...s, [key]: value }));

  return (
    <div className="fixed top-16 left-3 z-50 text-sm">
      <button className="bg-background rounded border px-3 py-1" onClick={() => setOpen(!open)}>
        Voice settings
      </button>
      {open && (
        <div className="bg-background mt-2 flex w-64 flex-col gap-2 rounded border p-3 shadow">
          <label>
            Speed: {settings.speed.toFixed(1)}x
            <input
              type="range"
              min="0.7"
              max="1.3"
              step="0.1"
              className="w-full"
              value={settings.speed}
              onChange={(e) => set('speed', Number(e.target.value))}
            />
          </label>
          {SELECTS.map(([key, label, options]) => (
            <label key={key} className="flex justify-between gap-2">
              {label}
              <select
                className="bg-background rounded border px-1"
                value={settings[key]}
                onChange={(e) => set(key, e.target.value)}
              >
                {options.map((o) => (
                  <option key={o} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <div className="flex items-center justify-between gap-2">
            Preview
            {['simran', 'kavya'].map((name) => (
              <button
                key={name}
                className="rounded border px-2 py-1"
                onClick={() => new Audio(`/previews/${name}.wav`).play().catch(console.error)}
              >
                ▶ {name}
              </button>
            ))}
          </div>
          <label>
            Custom instructions
            <textarea
              className="w-full rounded border p-1"
              rows={3}
              maxLength={500}
              value={settings.custom}
              onChange={(e) => set('custom', e.target.value)}
            />
          </label>
          <button className="rounded border px-2 py-1" onClick={() => setSettings(DEFAULTS)}>
            Reset to default
          </button>
          <p className="opacity-60">Changes apply from Aria’s next reply.</p>
        </div>
      )}
    </div>
  );
}
