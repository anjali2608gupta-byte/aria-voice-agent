'use client';

import { useEffect, useState } from 'react';
import { useAgent, useDataChannel, useSessionContext } from '@livekit/components-react';

const LABELS: Record<string, string> = {
  listening: 'Listening',
  thinking: 'Thinking',
  speaking: 'Speaking',
};

export function CallStatus() {
  const { isConnected } = useSessionContext();
  const { state } = useAgent();
  const [times, setTimes] = useState<number[]>([]); // har reply ka time (seconds)

  // Aria har reply ke baad apna response time bhejti hai
  useDataChannel('latency', (msg) => {
    try {
      const { seconds } = JSON.parse(new TextDecoder().decode(msg.payload));
      setTimes((old) => [...old, Number(seconds)]);
    } catch {}
  });

  // call khatam hone par list saaf
  useEffect(() => {
    if (!isConnected) setTimes([]);
  }, [isConnected]);

  if (!isConnected) return null;

  return (
    <>
      <div className="bg-background fixed top-3 left-1/2 z-50 -translate-x-1/2 rounded-full border px-4 py-1 text-sm font-medium">
        {LABELS[state] ?? 'Connecting'}
      </div>
      {times.length > 0 && (
        <div className="bg-background fixed top-16 right-3 z-40 rounded border px-3 py-2 text-xs">
          <p className="font-medium">Response time</p>
          {times
            .map((t, i) => (
              <p key={i} className={t > 2 ? 'text-red-500' : ''}>
                Reply {i + 1}: {t.toFixed(1)}s
              </p>
            ))
            .slice(-4)}
        </div>
      )}
    </>
  );
}
