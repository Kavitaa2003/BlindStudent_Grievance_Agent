import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import AccessibleButton from "./AccessibleButton";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";

/**
 * Microphone control + typed fallback input, so the agent stays usable
 * with no mic, an unsupported browser, or a user who simply prefers typing
 * (spec sections 9 and 35).
 */
const VoiceInput = forwardRef(function VoiceInput({ onSubmit, disabled, onListeningChange, onVoiceError, language = "en-US", onDeviceSpeech = true }, ref) {
  const [typedValue, setTypedValue] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const [onlineFallbackAvailable, setOnlineFallbackAvailable] = useState(false);
  const inputRef = useRef(null);

  const handleResult = useCallback((transcript) => {
    setErrorMessage("");
    setOnlineFallbackAvailable(false);
    setTypedValue(transcript);
    setAnnouncement(`I heard: ${transcript}. Review the text, then choose Send to submit it.`);
  }, []);

  const handleError = useCallback((code, message) => {
    setErrorMessage(message);
    if (code.startsWith("on-device-") || code === "language-pack-install-failed") {
      setOnlineFallbackAvailable(true);
      window.setTimeout(() => inputRef.current?.focus(), 0);
    }
    onVoiceError?.(message);
  }, [onVoiceError]);

  const { isListening, isSupported, start, stop } = useSpeechRecognition({
    onResult: handleResult,
    onError: handleError,
    language,
    onDeviceSpeech,
  });

  useEffect(() => {
    onListeningChange?.(isListening);
  }, [isListening, onListeningChange]);

  const beginListening = useCallback(() => {
    if (disabled || !isSupported) return;
    setErrorMessage("");
    start();
  }, [disabled, isSupported, start]);

  const endListening = useCallback(() => {
    stop();
  }, [stop]);

  useImperativeHandle(ref, () => ({
    startListening: beginListening,
    focusTypedInput: () => inputRef.current?.focus(),
  }), [beginListening]);

  const handleTypedSubmit = (e) => {
    e.preventDefault();
    if (!typedValue.trim()) return;
    onSubmit(typedValue.trim());
    setTypedValue("");
  };

  return (
    <div>
      <div className="flex flex-col items-center gap-2 mb-4">
        <AccessibleButton
          ariaLabel={isListening ? "Stop listening" : "Talk to agent"}
          onClick={isListening ? endListening : beginListening}
          disabled={disabled || !isSupported}
        >
          {isListening ? "⏺ Listening… (tap to stop)" : "🎤 Talk to Agent"}
        </AccessibleButton>
        {!isSupported && (
          <p role="alert" className="text-sm text-gray-600">
            Voice input isn't supported in this browser. Please type your request below.
          </p>
        )}
        {errorMessage && (
          <p role="alert" className="text-sm text-red-600">
            {errorMessage}
          </p>
        )}
        {onlineFallbackAvailable && (
          <div className="max-w-lg text-center" role="group" aria-label="Online speech recognition option">
            <p className="mb-2 text-sm">You can try the browser's online speech service. Your audio will be sent to that service for transcription.</p>
            <AccessibleButton variant="secondary" onClick={() => { setErrorMessage(""); setOnlineFallbackAvailable(false); start(false); }} disabled={disabled}>
              Try online speech recognition
            </AccessibleButton>
          </div>
        )}
      </div>

      <form onSubmit={handleTypedSubmit} className="flex gap-2">
        <label htmlFor="typed-message" className="sr-only">
          Type or review your message to the agent
        </label>
        <input
          id="typed-message"
          aria-describedby="voice-review-help"
          ref={inputRef}
          type="text"
          value={typedValue}
          onChange={(e) => setTypedValue(e.target.value)}
          placeholder="Or type your request here…"
          className="flex-1 border border-gray-400 rounded-lg px-3 py-2 focus-visible:outline-4"
          disabled={disabled}
        />
        <AccessibleButton ariaLabel="Send typed message" onClick={handleTypedSubmit} disabled={disabled || !typedValue.trim()}>
          Send
        </AccessibleButton>
      </form>
      <p id="voice-review-help" className="mt-2 text-sm text-gray-700">Spoken words appear here for you to review. Choose Send when you are ready.</p>
      {!onDeviceSpeech && <p className="mt-1 text-sm text-gray-700">Online speech mode sends audio to your browser's speech service for transcription.</p>}
      <div className="sr-only" role="status" aria-live="polite">{announcement}</div>
    </div>
  );
});

export default VoiceInput;
