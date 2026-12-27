import { useEffect, useRef, useState } from "react";
import { transcribe } from "./api.js";

const MAX_SECONDS = 15;
const FORMATS = ["audio/webm", "audio/mp4", "audio/ogg"];

/** Reusable: records speech and hands the text to onText. It knows nothing about tickets. */
export default function MicButton({ onText, onError, disabled }) {
  const [state, setState] = useState("idle"); // idle, starting, recording or working
  const recorder = useRef(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (recorder.current?.state === "recording") recorder.current.stop();
    };
  }, []);

  async function start() {
    onError("");
    setState("starting");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      setState("idle");
      return onError(
        error.name === "NotAllowedError"
          ? "The browser blocked the microphone. Allow it for this site, or type the command."
          : "No microphone was found. You can type the command instead.",
      );
    }
    const release = () => stream.getTracks().forEach((track) => track.stop());
    if (!mounted.current) return release();

    const chunks = [];
    const mimeType = FORMATS.find((format) => MediaRecorder.isTypeSupported(format));
    const active = new MediaRecorder(stream, { mimeType });
    const timer = setTimeout(() => active.stop(), MAX_SECONDS * 1000);
    active.ondataavailable = (event) => chunks.push(event.data);
    active.onstop = async () => {
      clearTimeout(timer);
      release(); // turns off the browser's recording light
      if (!mounted.current) return;
      setState("working");
      try {
        const { text } = await transcribe(new Blob(chunks, { type: mimeType }));
        if (text) onText(text);
        else onError("No speech was heard. Try again.");
      } catch (error) {
        onError(error.message);
      }
      setState("idle");
    };
    recorder.current = active;
    active.start();
    setState("recording");
  }

  const recording = state === "recording";
  return (
    <button type="button" className={recording ? "mic recording" : "mic"}
      disabled={disabled || state === "starting" || state === "working"}
      onClick={recording ? () => recorder.current.stop() : start}>
      {recording ? "Stop recording" : state === "working" ? "Listening back…" : "Speak"}
    </button>
  );
}
