import Link from 'next/link';

// har baar taaza data, cache nahi
export const dynamic = 'force-dynamic';

type Line = { time: string; speaker: string; text: string };

type Call = {
  call_id: string;
  created_at: string;
  customer_intent: string | null;
  order_id: string | null;
  customer_verified: boolean;
  resolution_status: string | null;
  tools_used: string[];
  handed_off_to_human: boolean;
  language: string | null;
  customer_sentiment: string | null;
  voice_settings: { speed?: number; tone?: string; reply_length?: string };
  call_summary: string | null;
  transcript: Line[];
};

// Ye sirf server par chalta hai, secret key browser tak nahi jaati
async function getCalls(): Promise<Call[] | null> {
  const url = process.env.SUPABASE_URL?.replace(/\/$/, '');
  const key = process.env.SUPABASE_SECRET_KEY;
  if (!url || !key) return null;
  try {
    const response = await fetch(`${url}/rest/v1/calls?select=*&order=created_at.desc&limit=1000`, {
      headers: { apikey: key },
      cache: 'no-store',
    });
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

function time(value: string) {
  return new Date(value).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
}

// manager dashboard (Option A)
function Dashboard({ calls }: { calls: Call[] }) {
  const resolved = calls.filter((c) => c.resolution_status === 'resolved').length;
  const followUp = calls.filter((c) => c.resolution_status !== 'resolved');

  const counts: Record<string, number> = {};
  for (const call of calls) {
    const reason = call.customer_intent ?? 'other';
    counts[reason] = (counts[reason] ?? 0) + 1;
  }
  const topReasons = Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3);

  return (
    <section className="space-y-3 rounded-lg border p-3 text-sm">
      <h2 className="font-semibold">Manager dashboard</h2>
      <div className="grid grid-cols-3 gap-2 text-center">
        <div>
          <div className="text-2xl font-semibold">{calls.length}</div>
          Calls handled
        </div>
        <div>
          <div className="text-2xl font-semibold">
            {Math.round((resolved / calls.length) * 100)}%
          </div>
          Resolved
        </div>
        <div>
          <div className="text-2xl font-semibold">{followUp.length}</div>
          Need follow-up
        </div>
      </div>

      <div>
        <b>Top reasons:</b> {topReasons.map(([name, count]) => `${name} (${count})`).join(', ')}
      </div>

      <details>
        <summary className="cursor-pointer font-semibold">Follow-up calls</summary>
        {followUp.map((call) => (
          <p key={call.call_id} className="mt-1">
            {time(call.created_at)} · {call.order_id ?? 'No order'} · {call.resolution_status}:{' '}
            {call.call_summary}
          </p>
        ))}
      </details>
    </section>
  );
}

export default async function CallsPage() {
  const calls = await getCalls();

  return (
    <div className="bg-background fixed inset-0 z-[100] overflow-y-auto p-4">
      <div className="mx-auto max-w-2xl space-y-3">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold">Past calls</h1>
          <Link href="/" className="text-sm underline">
            Back
          </Link>
        </div>

        {calls === null && (
          <p className="text-red-600">Could not load call history. Please refresh.</p>
        )}
        {calls?.length === 0 && <p>No calls yet.</p>}
        {calls && calls.length > 0 && <Dashboard calls={calls} />}

        {calls?.map((call) => (
          <details key={call.call_id} className="rounded-lg border p-3 text-sm">
            <summary className="cursor-pointer">
              <b>{time(call.created_at)}</b> · {call.customer_intent} · {call.resolution_status}
              <div className="mt-1">{call.call_summary}</div>
            </summary>

            <dl className="mt-3 grid grid-cols-2 gap-1 break-all">
              <dt>Call ID</dt>
              <dd>{call.call_id}</dd>
              <dt>Order ID</dt>
              <dd>{call.order_id ?? 'None'}</dd>
              <dt>Customer verified</dt>
              <dd>{call.customer_verified ? 'Yes' : 'No'}</dd>
              <dt>Handed off to human</dt>
              <dd>{call.handed_off_to_human ? 'Yes' : 'No'}</dd>
              <dt>Tools used</dt>
              <dd>{call.tools_used.join(', ') || 'None'}</dd>
              <dt>Language</dt>
              <dd>{call.language}</dd>
              <dt>Sentiment</dt>
              <dd>{call.customer_sentiment}</dd>
              <dt>Voice settings</dt>
              <dd>
                speed {call.voice_settings.speed}, {call.voice_settings.tone},{' '}
                {call.voice_settings.reply_length}
              </dd>
            </dl>

            <h2 className="mt-3 font-semibold">Transcript</h2>
            {call.transcript.map((line, index) => (
              <p key={index} className="mt-1">
                <span className="opacity-60">{time(line.time)}</span> <b>{line.speaker}:</b>{' '}
                {line.text}
              </p>
            ))}
          </details>
        ))}
      </div>
    </div>
  );
}
