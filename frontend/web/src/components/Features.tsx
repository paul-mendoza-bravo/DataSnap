interface Feature {
  icon: string;
  title: string;
  desc: string;
}

const FEATURES: Feature[] = [
  { icon: "📋", title: "Paste anything", desc: "Structured JSON or messy text — parsed into a record locally." },
  { icon: "🔍", title: "Scan any form", desc: "Detects every field on the page, even inside shadow DOM." },
  { icon: "✍️", title: "Autofill", desc: "Maps your data to the form. You confirm before it fills." },
  { icon: "✦", title: "Snappy", desc: "Tell it what to do in plain language; it edits the mappings." },
  { icon: "🎯", title: "Confidence scoring", desc: "Flags uncertain matches for review instead of guessing." },
  { icon: "🔒", title: "Local & private", desc: "Data never leaves your machine. No upload, no LLM." },
];

interface Props {
  name?: string;
  onRedo: () => void;
}

export function Features({ name, onRedo }: Props) {
  return (
    <div className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center px-6 py-16">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent2">DataSnap</p>
          <h1 className="mt-3 font-serif text-4xl font-semibold tracking-tight text-ink">
            {name ? `Ready, ${name}.` : "Here's what you can do."}
          </h1>
          <p className="mt-2 text-sm text-muted">Scan a form, drop in your data, fill it in two clicks.</p>
        </div>
        <button onClick={onRedo} className="text-xs text-faint transition-colors hover:text-ink">
          Redo setup
        </button>
      </div>

      <div className="mt-10 grid grid-cols-1 gap-x-10 gap-y-7 sm:grid-cols-2">
        {FEATURES.map((f) => (
          <div key={f.title} className="flex items-start gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-accent-soft text-lg">
              {f.icon}
            </span>
            <div>
              <h3 className="text-sm font-semibold text-ink">{f.title}</h3>
              <p className="mt-0.5 text-sm leading-relaxed text-muted">{f.desc}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-12">
        <a
          href="http://localhost:8000/app.html"
          className="inline-flex h-11 items-center rounded-lg bg-accent px-6 text-sm font-medium text-paper transition hover:bg-accent2"
        >
          Open the workspace →
        </a>
      </div>
    </div>
  );
}
