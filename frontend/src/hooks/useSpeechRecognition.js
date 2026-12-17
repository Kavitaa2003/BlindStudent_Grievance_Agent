import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Wraps the browser Web Speech API (SpeechRecognition). Handles every
 * failure mode called out in the spec: no browser support, permission
 * denied, no microphone, recognition errors, and empty speech.
 */
export function useSpeechRecognition({ onResult, onError, language = "en-US", onDeviceSpeech = true } = {}) {
  const [isListening, setIsListening] = useState(false);
  const [isSupported, setIsSupported] = useState(true);
  const recognitionRef = useRef(null);
  const callbacksRef = useRef({ onResult, onError });

  useEffect(() => {
    callbacksRef.current = { onResult, onError };
  }, [onResult, onError]);

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setIsSupported(false);
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = language;

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim();
      if (!transcript) {
        callbacksRef.current.onError?.("empty-speech", "I didn't catch anything. Please try again.");
        return;
      }
      callbacksRef.current.onResult?.(transcript);
    };

    recognition.onerror = (event) => {
      setIsListening(false);
      if (event.error === "not-allowed" || event.error === "permission-denied") {
        callbacksRef.current.onError?.("permission-denied", "Microphone access is required for voice interaction. You can use the text input instead.");
      } else if (event.error === "no-speech") {
        callbacksRef.current.onError?.("empty-speech", "I didn't hear anything. Please try again.");
      } else if (event.error === "audio-capture") {
        callbacksRef.current.onError?.("no-microphone", "No microphone was found. You can type your request instead.");
      } else if (event.error === "network") {
        callbacksRef.current.onError?.("speech-service-unavailable", "Speech recognition could not connect in this browser. Check your internet connection, then try again or use the text input.");
      } else if (event.error === "service-not-allowed") {
        callbacksRef.current.onError?.("speech-service-unavailable", "Speech recognition is disabled by this browser. Please use Chrome or Edge, or type your request instead.");
      } else if (event.error === "aborted") {
        callbacksRef.current.onError?.("recognition-stopped", "Listening was stopped. Press Talk to Agent when you are ready to speak again.");
      } else {
        callbacksRef.current.onError?.("recognition-error", "I couldn't understand you. Please try again or type your request.");
      }
    };

    recognition.onend = () => setIsListening(false);

    recognitionRef.current = recognition;
    return () => recognition.abort();
  }, [language]);

  const start = useCallback(async (forceOnline = false) => {
    if (!recognitionRef.current) return;
    const recognition = recognitionRef.current;
    try {
      if (onDeviceSpeech && !forceOnline) {
        const supportsLocalProcessing = "processLocally" in recognition && typeof recognition.constructor.available === "function";
        if (!supportsLocalProcessing) {
          callbacksRef.current.onError?.("on-device-unavailable", "This browser does not support on-device speech recognition. Turn off ‘Keep speech recognition on this device’ to use the browser's online service, or type your request.");
          return;
        }

        let availability = await recognition.constructor.available({ langs: [language], processLocally: true, quality: "dictation" });
        if (availability === "downloadable" || availability === "downloading") {
          callbacksRef.current.onError?.("language-pack-installing", `Preparing the ${language} on-device speech pack. This may need an internet connection the first time.`);
          const installed = await recognition.constructor.install({ langs: [language], quality: "dictation" });
          if (!installed) throw new Error("language-pack-install-failed");
          availability = "available";
        }
        if (availability !== "available") {
          callbacksRef.current.onError?.("on-device-language-unavailable", `On-device speech recognition is not available for ${language} in this browser. Turn off ‘Keep speech recognition on this device’ to use the browser's online service, or type your request.`);
          return;
        }
        recognition.processLocally = true;
      } else if ("processLocally" in recognition) {
        recognition.processLocally = false;
      }
      recognition.start();
      setIsListening(true);
    } catch (error) {
      setIsListening(false);
      if (error?.name === "InvalidStateError") return;
      const message = error?.message === "language-pack-install-failed"
        ? `The ${language} on-device speech pack could not be installed. Check your internet connection and try again, turn off on-device recognition to use the browser service, or type your request.`
        : "Speech recognition could not start. Check microphone permission and try again, or type your request.";
      callbacksRef.current.onError?.("recognition-start-failed", message);
    }
  }, [language, onDeviceSpeech]);

  const stop = useCallback(() => {
    recognitionRef.current?.stop();
    setIsListening(false);
  }, []);

  return { isListening, isSupported, start, stop };
}
