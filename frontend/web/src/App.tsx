import { useEffect, useState } from "react";
import { Onboarding } from "./components/Onboarding";
import { Features } from "./components/Features";

const STORAGE_KEY = "datasnap_onboarding";

type Phase = "loading" | "onboarding" | "features";

export function App() {
  const [phase, setPhase] = useState<Phase>("loading");
  const [name, setName] = useState<string | undefined>();

  // New people get the onboarding; returning ones skip straight to features.
  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        setName(JSON.parse(saved).name);
        setPhase("features");
        return;
      }
    } catch {
      /* ignore malformed storage */
    }
    setPhase("onboarding");
  }, []);

  const finish = (answers: Record<string, string>) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(answers));
    } catch {
      /* ignore */
    }
    setName(answers.name);
    setPhase("features");
  };

  const redo = () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
    setName(undefined);
    setPhase("onboarding");
  };

  if (phase === "loading") return null;
  if (phase === "onboarding") return <Onboarding onDone={finish} />;
  return <Features name={name} onRedo={redo} />;
}
