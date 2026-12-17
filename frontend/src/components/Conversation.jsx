import { useEffect, useRef } from "react";
import Message from "./Message";

export default function Conversation({ messages, isLoading = false, loadingText = "Agent is thinking…" }) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <div
      className="flex flex-col gap-1 overflow-y-auto p-4 border border-gray-300 rounded-xl bg-white min-h-[300px] max-h-[50vh]"
      role="log"
      aria-label="Conversation with the College Grievance Agent"
    >
      {messages.map((m, i) => (
        <Message key={i} role={m.role} text={m.text} action={m.action} data={m.data} />
      ))}
      {isLoading && (
        <div className="self-start flex items-center gap-2 rounded-2xl bg-gray-100 px-4 py-3 text-sm text-gray-700" role="status" aria-live="polite">
          <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-gray-400 border-t-brand-600" aria-hidden="true" />
          <span>{loadingText}</span>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
