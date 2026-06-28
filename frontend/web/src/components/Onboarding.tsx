import { useState } from "react";

interface Question {
  key: string;
  icon: string;
  prompt: string;
  placeholder: string;
  suggestions: string[];
}

const QUESTIONS: Question[] = [
  { key: "name", icon: "👋", prompt: "What should we call you?", placeholder: "Type your name", suggestions: [] },
  { key: "role", icon: "🧩", prompt: "What do you do?", placeholder: "Type or pick one", suggestions: ["Utility setup", "Job applications", "Data entry", "KYC / onboarding"] },
  { key: "data", icon: "📋", prompt: "What will you paste in?", placeholder: "Type or pick one", suggestions: ["Customer records", "Resumes", "Utility forms", "Gov. packets"] },
  { key: "target", icon: "🌐", prompt: "Where do you fill forms?", placeholder: "Type or pick one", suggestions: ["Provider portals", "LinkedIn / ATS", "Gov. sites", "Internal CRM"] },
  { key: "mode", icon: "🛡️", prompt: "How should the copilot act?", placeholder: "Type or pick one", suggestions: ["Ask before filling", "Fill, then I review", "Autopilot"] },
];

interface Props {
  onDone: (answers: Record<string, string>) => void;
}

export function Onboarding({ onDone }: Props) {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const q = QUESTIONS[step];
  const value = answers[q.key] ?? "";
  const isLast = step === QUESTIONS.length - 1;

  const setValue = (v: string) => setAnswers((a) => ({ ...a, [q.key]: v }));
  const next = () => (isLast ? onDone(answers) : setStep((s) => s + 1));
  const back = () => setStep((s) => Math.max(0, s - 1));

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-6">
      {/* 5 segment progress */}
      <div className="mb-16 flex gap-2">
        {QUESTIONS.map((_, i) => (
          <span
            key={i}
            className={[
              "h-1.5 w-10 rounded-full transition-colors duration-300",
              i <= step ? "bg-accent" : "bg-line",
            ].join(" ")}
          />
        ))}
      </div>

      {/* question (remounts per step → fade animation replays) */}
      <div key={q.key} className="fade-up flex w-full max-w-md flex-col items-center text-center">
        <div className="mb-6 grid h-16 w-16 place-items-center rounded-2xl bg-accent-soft text-3xl">
          {q.icon}
        </div>
        <h2 className="font-serif text-3xl font-semibold tracking-tight text-ink">{q.prompt}</h2>

        <input
          autoFocus
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && value.trim()) next();
          }}
          placeholder={q.placeholder}
          className="mt-8 w-full border-0 border-b-2 border-line-strong bg-transparent pb-2 text-center text-xl text-ink outline-none transition-colors placeholder:text-faint focus:border-accent2"
        />

        {q.suggestions.length > 0 && (
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            {q.suggestions.map((s) => (
              <button
                key={s}
                onClick={() => setValue(s)}
                className={[
                  "rounded-full border px-3 py-1 text-sm transition-colors",
                  value === s
                    ? "border-accent2 bg-accent-soft text-accent"
                    : "border-line text-muted hover:border-line-strong",
                ].join(" ")}
              >
                {s}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* nav */}
      <div className="mt-16 flex w-full max-w-md items-center justify-between">
        <button
          onClick={back}
          disabled={step === 0}
          className="text-sm text-muted transition-colors hover:text-ink disabled:opacity-0"
        >
          Back
        </button>
        <span className="text-xs text-faint">
          {step + 1} of {QUESTIONS.length}
        </span>
        <button
          onClick={next}
          disabled={!value.trim()}
          className="inline-flex h-10 items-center rounded-lg bg-accent px-6 text-sm font-medium text-paper transition hover:bg-accent2 disabled:opacity-40"
        >
          {isLast ? "Done" : "Next"}
        </button>
      </div>
    </div>
  );
}
