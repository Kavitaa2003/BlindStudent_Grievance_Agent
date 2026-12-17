import { useCallback, useEffect, useRef, useState } from "react";
import { useDispatch } from "react-redux";
import { useNavigate } from "react-router-dom";
import Conversation from "./Conversation";
import VoiceInput from "./VoiceInput";
import TextToSpeech from "./TextToSpeech";
import ScreenReaderAnnouncement from "./ScreenReaderAnnouncement";
import AccessibleButton from "./AccessibleButton";
import VoiceAssistant from "./VoiceAssistant";
import { useSendAgentMessageMutation } from "../services/api";
import { useAccessibility } from "../accessibility/AccessibilityContext";
import { logout } from "../redux/authSlice";

const GREETING =
  "Hello. I am your College Grievance Agent. You can ask me to submit a grievance, check a grievance, " +
  "read your notifications, or help you with your complaints. How can I help you?";

/**
 * The primary screen (spec section 11): conversation-first voice assistant,
 * not a traditional dashboard. Talks to POST /api/agent/chat, which runs
 * the real tool-using agent on the backend.
 */
export default function AgentInterface() {
  const [messages, setMessages] = useState([{ role: "agent", text: GREETING }]);
  const [announcement, setAnnouncement] = useState("");
  const [loadingText, setLoadingText] = useState("Agent is thinking…");
  const [awaitingPrivacyChoice, setAwaitingPrivacyChoice] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [sendAgentMessage, { isLoading }] = useSendAgentMessageMutation();
  const { settings, updateSetting } = useAccessibility();
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const lastAgentText = messages.filter((m) => m.role === "agent").slice(-1)[0]?.text;
  const wsRef = useRef(null);
  const voiceInputRef = useRef(null);
  const textToSpeechRef = useRef(null);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) return;
    const wsProtocol = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${wsProtocol}://${window.location.host}/ws/notifications?token=${token}`);
    ws.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.type === "notification") {
        setMessages((prev) => [...prev, { role: "agent", text: payload.message }]);
        setAnnouncement(payload.message);
      }
    };
    wsRef.current = ws;
    return () => ws.close();
  }, []);

  const handleUserMessage = useCallback(
    async (text) => {
      setAwaitingPrivacyChoice(false);
      setMessages((prev) => [...prev, { role: "user", text }]);
      const isGrievanceListRequest = /\b(show|list|display|view)\s+my\s+(grievances?|complaints?)\b|\bwhat(?:'s| is)\s+the\s+status\s+of\s+my\s+(grievances?|complaints?)\b|\bstatus\s+of\s+my\s+(grievances?|complaints?)\b|\bwhat\s+(?:grievances?|complaints?)\s+have\s+i\b/i.test(text);
      setLoadingText(isGrievanceListRequest ? "Checking your grievances…" : "Agent is thinking…");
      setAnnouncement(isGrievanceListRequest ? "Checking your grievances…" : "Agent is thinking…");
      try {
        const result = await sendAgentMessage({ message: text, conversation_id: conversationId, language: settings.language }).unwrap();
        setConversationId(result.conversation_id);
        setMessages((prev) => [...prev, { role: "agent", text: result.response, action: result.action, data: result.data }]);
        setAwaitingPrivacyChoice(/submit this grievance anonymously|choose one: say anonymous/i.test(result.response));
        setAnnouncement(result.response);
      } catch (err) {
        const errText = "Sorry, I couldn't retrieve your response right now. Please check your connection and try again.";
        setMessages((prev) => [...prev, { role: "agent", text: errText }]);
        setAnnouncement(errText);
      }
    },
    [conversationId, sendAgentMessage, settings.language]
  );

  const handleVoiceError = useCallback((message) => {
    setMessages((prev) => [...prev, { role: "agent", text: message }]);
    setAnnouncement(message);
  }, []);

  const handleListeningChange = useCallback((listening) => {
    setAnnouncement(listening ? "Listening. Please speak now." : "Stopped listening.");
  }, []);

  const handleSpeechStatus = useCallback((message) => setAnnouncement(message), []);

  const showHelp = useCallback(() => {
    const message = "You can press M to talk, R to repeat my last response, S to stop speech, or H to hear this help again. You can also type a message and press Send.";
    setMessages((prev) => [...prev, { role: "agent", text: message }]);
    setAnnouncement(message);
  }, []);

  return (
    <main id="main-content" tabIndex="-1" className="max-w-2xl mx-auto p-4">
      <div className="flex justify-end mb-2">
        <AccessibleButton variant="secondary" ariaLabel="Log out" onClick={() => { dispatch(logout()); navigate("/login", { replace: true }); }}>
          Logout
        </AccessibleButton>
      </div>
      <h1 className="text-2xl font-bold text-center mb-1">College Grievance Agent</h1>
      <p className="text-center text-gray-600 mb-4">How can I help you?</p>

      <details className="mb-4 rounded-lg border border-gray-400 p-3">
        <summary className="cursor-pointer font-semibold">Accessibility and voice settings</summary>
        <div className="mt-3 grid gap-3">
          <label className="flex items-center gap-2"><input type="checkbox" checked={settings.largeText} onChange={(event) => updateSetting("largeText", event.target.checked)} /> Larger text</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={settings.highContrast} onChange={(event) => updateSetting("highContrast", event.target.checked)} /> High contrast</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={settings.autoSpeak} onChange={(event) => updateSetting("autoSpeak", event.target.checked)} /> Read agent replies aloud automatically</label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={settings.onDeviceSpeech} onChange={(event) => updateSetting("onDeviceSpeech", event.target.checked)} /> Prefer on-device speech recognition when supported</label>
          <label className="grid gap-1" htmlFor="speech-language">Voice language
            <select id="speech-language" value={settings.language} onChange={(event) => updateSetting("language", event.target.value)} className="rounded border border-gray-500 p-2">
              <option value="en-US">English</option><option value="hi-IN">Hindi</option><option value="mr-IN">Marathi</option>
            </select>
          </label>
          <p className="text-sm">Keyboard shortcuts: M starts or stops the microphone, R repeats the last reply, S stops speech, and H reads help. Shortcuts are inactive while typing in a text field.</p>
        </div>
      </details>

      <ScreenReaderAnnouncement message={announcement} />
      <VoiceAssistant
        onMic={() => voiceInputRef.current?.startListening()}
        onRepeat={() => textToSpeechRef.current?.repeat()}
        onStop={() => textToSpeechRef.current?.stop()}
        onHelp={showHelp}
      />

      <Conversation messages={messages} isLoading={isLoading} loadingText={loadingText} />

      {awaitingPrivacyChoice && (
        <div className="mt-3 flex flex-wrap justify-center gap-3" role="group" aria-label="Choose grievance submission privacy">
          <AccessibleButton disabled={isLoading} onClick={() => handleUserMessage("anonymous")}>Submit anonymously</AccessibleButton>
          <AccessibleButton variant="secondary" disabled={isLoading} onClick={() => handleUserMessage("identified")}>Submit as identified</AccessibleButton>
        </div>
      )}

      <TextToSpeech ref={textToSpeechRef} text={lastAgentText} onStatus={handleSpeechStatus} />

      <div className="mt-4">
        <VoiceInput
          ref={voiceInputRef}
          onSubmit={handleUserMessage}
          disabled={isLoading}
          onListeningChange={handleListeningChange}
          onVoiceError={handleVoiceError}
          language={settings.language}
          onDeviceSpeech={settings.onDeviceSpeech}
        />
      </div>

      <div className="mt-4 text-center">
        <AccessibleButton
          variant="secondary"
          ariaLabel="Show keyboard shortcuts help"
          onClick={showHelp}
        >
          H — Help
        </AccessibleButton>
      </div>
    </main>
  );
}
