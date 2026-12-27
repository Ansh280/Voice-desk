import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import ErrorBoundary from "./ErrorBoundary.jsx";
import { reportBrowserError } from "./api.js";
import "./styles.css";

// Errors outside React's rendering, such as in a click handler.
window.addEventListener("error", (event) => {
  const file = event.filename?.split("/").pop();
  reportBrowserError(event.error || event.message, file && `${file}:${event.lineno}`);
});
window.addEventListener("unhandledrejection", (event) => reportBrowserError(event.reason));

createRoot(document.getElementById("root"), {
  // ErrorBoundary reports these, so they aren't reported twice.
  onCaughtError: (error) => console.error(error),
}).render(
  <ErrorBoundary>
    <App />
  </ErrorBoundary>,
);
