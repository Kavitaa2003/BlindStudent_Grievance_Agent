import { useEffect } from "react";

/**
 * Global keyboard shortcuts (spec section 21): M for mic, R for repeat,
 * S for stop, H for help. Ignored while typing inside a text field so
 * shortcuts never interfere with normal typing.
 */
export default function VoiceAssistant({ onMic, onRepeat, onStop, onHelp }) {
  useEffect(() => {
    const handler = (e) => {
      const tag = document.activeElement?.tagName;
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat || tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || document.activeElement?.isContentEditable) return;
      const key = e.key.toLowerCase();
      if (key === "m") onMic?.();
      if (key === "r") onRepeat?.();
      if (key === "s") onStop?.();
      if (key === "h") onHelp?.();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onMic, onRepeat, onStop, onHelp]);

  return null;
}
