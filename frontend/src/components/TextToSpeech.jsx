import AccessibleButton from "./AccessibleButton";
import { useSpeechSynthesis } from "../hooks/useSpeechSynthesis";
import { useAccessibility } from "../accessibility/AccessibilityContext";
import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";

/**
 * Reusable Read / Stop / Repeat controls. Automatically speaks new agent
 * text when autoSpeak is enabled (spec section 10).
 */
const TextToSpeech = forwardRef(function TextToSpeech({ text, onStatus }, ref) {
  const { settings } = useAccessibility();
  const { isSpeaking, isSupported, speak, stop, repeat } = useSpeechSynthesis({ rate: settings.speechRate, language: settings.language, onStatus });
  const lastSpoken = useRef(null);

  useEffect(() => {
    if (settings.textToSpeech && settings.autoSpeak && text && text !== lastSpoken.current) {
      lastSpoken.current = text;
      speak(text);
    }
  }, [text, settings.textToSpeech, settings.autoSpeak, speak]);

  useImperativeHandle(ref, () => ({ read: () => speak(text), stop, repeat }), [text, speak, stop, repeat]);

  if (!settings.textToSpeech) return null;

  return (
    <div className="flex gap-2 mt-2">
      <AccessibleButton ariaLabel="Read the latest response aloud" onClick={() => speak(text)} disabled={!isSupported || !text}>
        🔊 Read
      </AccessibleButton>
      <AccessibleButton ariaLabel="Stop speaking" variant="secondary" onClick={stop} disabled={!isSpeaking}>
        ⏹ Stop
      </AccessibleButton>
      <AccessibleButton ariaLabel="Repeat the last response" variant="secondary" onClick={repeat} disabled={!isSupported || !text}>
        ↻ Repeat
      </AccessibleButton>
      {!isSupported && <p role="alert">Text-to-speech isn't supported in this browser.</p>}
    </div>
  );
});

export default TextToSpeech;
