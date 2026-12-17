import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Wraps the browser SpeechSynthesis API for reading agent responses aloud,
 * with configurable rate/voice and Read / Stop / Repeat controls.
 */
export function useSpeechSynthesis({ rate = 1.0, voiceName = null, language = "en-US", onStatus } = {}) {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isSupported] = useState(() => "speechSynthesis" in window);
  const lastTextRef = useRef("");

  useEffect(() => {
    return () => window.speechSynthesis?.cancel();
  }, []);

  const speak = useCallback(
    (text) => {
      if (!isSupported || !text) return;
      window.speechSynthesis.cancel();
      lastTextRef.current = text;
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = rate;
      utterance.lang = language;
      if (voiceName) {
        const voice = window.speechSynthesis.getVoices().find((v) => v.name === voiceName);
        if (voice) utterance.voice = voice;
      }
      utterance.onstart = () => {
        setIsSpeaking(true);
        onStatus?.("Speech is playing.");
      };
      utterance.onend = () => {
        setIsSpeaking(false);
        onStatus?.("Speech completed.");
      };
      utterance.onerror = () => {
        setIsSpeaking(false);
        onStatus?.("Speech could not be played. The response is still available in the conversation.");
      };
      window.speechSynthesis.speak(utterance);
    },
    [isSupported, rate, voiceName, language, onStatus]
  );

  const stop = useCallback(() => {
    window.speechSynthesis?.cancel();
    setIsSpeaking(false);
    onStatus?.("Speech stopped.");
  }, [onStatus]);

  const repeat = useCallback(() => {
    if (lastTextRef.current) speak(lastTextRef.current);
  }, [speak]);

  return { isSpeaking, isSupported, speak, stop, repeat };
}
