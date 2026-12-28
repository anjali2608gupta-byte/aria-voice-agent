'use client';

import { useEffect, useState } from 'react';
import { useDataChannel, useRemoteParticipants, useRoomContext } from '@livekit/components-react';

// orders.py wale sample orders (sirf screen par dikhane ke liye)
const ORDERS = [
  ['ORD-101', '4321', 'Vitamin C Serum', 'Out for Delivery'],
  ['ORD-102', '8890', 'Sunscreen SPF 50', 'Delivered'],
  ['ORD-103', '1177', 'Face Wash + Toner', 'Processing'],
  ['ORD-104', '5602', 'Night Repair Cream', 'Delivered'],
  ['ORD-105', '7345', 'Skincare Gift Box', 'Shipped'],
  ['ORD-106', '2468', 'Rose Toner', 'Delivered'],
];
const KEY = 'aria-cancelled';

interface Handoff {
  customer: string;
  order_id: string;
  reason: string;
  summary: string;
}

export function DemoPanel() {
  const room = useRoomContext();
  const others = useRemoteParticipants(); // call mein Aria
  const [open, setOpen] = useState(false);
  const [cancelled, setCancelled] = useState<string[]>([]);
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  const [serviceError, setServiceError] = useState(false);

  // refresh ke baad bhi cancel orders yaad rakho
  useEffect(() => {
    try {
      setCancelled(JSON.parse(localStorage.getItem(KEY) ?? '[]'));
    } catch {}
  }, []);

  const save = (list: string[]) => {
    setCancelled(list);
    try {
      localStorage.setItem(KEY, JSON.stringify(list));
    } catch {}
  };

  // call shuru hote hi Aria ko batao ki kaun se order pehle cancel ho chuke
  useEffect(() => {
    if (others.length === 0) return;
    setHandoff(null);
    setServiceError(false);
    const timer = setTimeout(() => {
      let list = '[]';
      try {
        list = localStorage.getItem(KEY) ?? '[]';
      } catch {}
      room.localParticipant
        .publishData(new TextEncoder().encode(list), { reliable: true, topic: 'cancelled' })
        .catch(console.error);
    }, 400);
    return () => clearTimeout(timer);
  }, [others.length, room]);

  // Aria se cancel aur human transfer ki khabar
  useDataChannel('event', (msg) => {
    try {
      const event = JSON.parse(new TextDecoder().decode(msg.payload));
      if (event.type === 'cancelled') save([...new Set([...cancelled, event.order_id])]);
      if (event.type === 'handoff') setHandoff(event);
      if (event.type === 'error') setServiceError(true);
    } catch {}
  });

  return (
    <>
      <div className="fixed top-28 left-3 z-40 text-sm">
        <button className="bg-background rounded border px-3 py-1" onClick={() => setOpen(!open)}>
          Test orders
        </button>
        {open && (
          <div className="bg-background mt-2 max-h-[60vh] w-72 overflow-y-auto rounded border p-3 shadow">
            <p className="mb-2 opacity-60">Say the order ID and the phone digits.</p>
            {ORDERS.map(([id, phone, item, status]) => (
              <div key={id} className="mb-2">
                <p className="font-medium">
                  {id} · {phone}
                </p>
                <p>
                  {item}:{' '}
                  {cancelled.includes(id) ? (
                    <span className="text-red-500">Cancelled</span>
                  ) : (
                    status
                  )}
                </p>
              </div>
            ))}
            <button className="rounded border px-2 py-1" onClick={() => save([])}>
              Reset demo data
            </button>
            <p className="mt-1 text-xs opacity-60">Reset applies from the next call.</p>
          </div>
        )}
      </div>
      {serviceError && (
        <p
          role="alert"
          className="bg-background fixed top-14 left-1/2 z-[70] w-80 -translate-x-1/2 rounded border-2 border-red-500 p-3 text-center text-sm text-red-500"
        >
          The voice service is not responding. Please end the call and try again later.
        </p>
      )}
      {handoff && (
        <div className="bg-background fixed top-14 left-1/2 z-[60] w-80 -translate-x-1/2 rounded border-2 p-4 text-sm shadow-lg">
          <p className="mb-2 font-bold">Handed off to a human</p>
          <p>Customer: {handoff.customer}</p>
          <p>Order: {handoff.order_id}</p>
          <p>Reason: {handoff.reason}</p>
          <p>Summary: {handoff.summary}</p>
          <button className="mt-3 rounded border px-2 py-1" onClick={() => setHandoff(null)}>
            Close
          </button>
        </div>
      )}
    </>
  );
}
