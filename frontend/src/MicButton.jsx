import { useEffect, useRef, useState } from "react";
import { transcribe } from "./api.js";

const MAX_SECONDS = 15;
const SILENT = 0.01; // the loudest moment of a recording with no voice in it
const FORMATS = ["audio/webm", "audio/mp4", "audio/ogg"];

/** Measures how loud the microphone is, so silence isn't mistaken for speech. */
function watchLoudness(stream, onLevel) {
  const audio = new AudioContext();
  const analyser = audio.createAnalyser();
  audio.createMediaStreamSource(stream).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  let loudest = 0;
  let measured = false;
  const timer = setInterval(() => {
    if (audio.state !== "running") return;
    analyser.getFloatTimeDomainData(samples);
    const level = samples.reduce((top, sample) => Math.max(top, Math.abs(sample)), 0);
    measured = true;
    loudest = Math.max(loudest, level);
    onLevel(level);
  }, 50);
  return () => {
    clearInterval(timer);
    audio.close();
    return measured && loudest < SILENT; // true if nothing was heard
  };
}

/** Reusable: records speech and hands the text to onText. It knows nothing about tickets. */
export default function MicButton({ onText, onError, disabled }) {
  const [state, setState] = useState("idle"); // idle, starting, recording or working
  const [level, setLevel] = useState(0);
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
    const stopWatching = watchLoudness(stream, setLevel);
    active.ondataavailable = (event) => chunks.push(event.data);
    active.onstop = async () => {
      clearTimeout(timer);
      const silent = stopWatching();
      setLevel(0);
      release(); // turns off the browser's recording light
      if (!mounted.current) return;
      if (silent) {
        setState("idle");
        return onError("The microphone is silent. Check that the right one is on and not muted.");
      }
      setState("working");
      try {
        const { text } = await transcribe(new Blob(chunks, { type: mimeType }));
        if (text) onText(text);
        else onError("I couldn't hear that clearly. Move closer to the microphone and try again.");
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
    <button type="button" style={{ "--level": Math.min(1, level * 3) }}
      className={recording ? "mic recording" : "mic"}
      disabled={disabled || state === "starting" || state === "working"}
      onClick={recording ? () => recorder.current.stop() : start}>
      {recording ? "Stop recording" : state === "working" ? "Listening back…" : "Speak"}
    </button>
  );
}
