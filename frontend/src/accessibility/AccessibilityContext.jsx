import { createContext, useContext, useEffect, useState } from "react";

const AccessibilityContext = createContext(null);

const DEFAULTS = {
  speechToText: true,
  textToSpeech: true,
  autoSpeak: true,
  speechRate: 1.0,
  highContrast: false,
  largeText: false,
  reducedMotion: false,
  language: "en-US",
  onDeviceSpeech: false,
};

export function AccessibilityProvider({ children }) {
  const [settings, setSettings] = useState(() => {
    const saved = localStorage.getItem("accessibilitySettings");
    const restored = { ...DEFAULTS, ...(saved ? JSON.parse(saved) : {}) };
    if (localStorage.getItem("speechSettingsVersion") !== "2") {
      // Older builds defaulted to on-device mode, which many browsers do not support.
      restored.onDeviceSpeech = false;
      localStorage.setItem("speechSettingsVersion", "2");
    }
    return restored;
  });

  useEffect(() => {
    localStorage.setItem("accessibilitySettings", JSON.stringify(settings));
    document.documentElement.classList.toggle("high-contrast", settings.highContrast);
    document.documentElement.classList.toggle("large-text", settings.largeText);
    document.documentElement.classList.toggle("reduced-motion", settings.reducedMotion);
  }, [settings]);

  const updateSetting = (key, value) => setSettings((s) => ({ ...s, [key]: value }));

  return (
    <AccessibilityContext.Provider value={{ settings, updateSetting, setSettings }}>
      {children}
    </AccessibilityContext.Provider>
  );
}

export function useAccessibility() {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) throw new Error("useAccessibility must be used within AccessibilityProvider");
  return ctx;
}
