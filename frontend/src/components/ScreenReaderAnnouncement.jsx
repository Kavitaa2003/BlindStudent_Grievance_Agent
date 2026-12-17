/**
 * A visually hidden, ARIA-live region for announcing agent state changes
 * (e.g. "Listening…", "Agent replied") to screen reader users who may not
 * be watching the visual conversation log.
 */
export default function ScreenReaderAnnouncement({ message }) {
  return (
    <div aria-live="polite" role="status" className="sr-only" style={{
      position: "absolute", width: 1, height: 1, padding: 0, margin: -1,
      overflow: "hidden", clip: "rect(0,0,0,0)", whiteSpace: "nowrap", border: 0,
    }}>
      {message}
    </div>
  );
}
