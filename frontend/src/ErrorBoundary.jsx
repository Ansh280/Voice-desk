import { Component } from "react";
import { reportBrowserError } from "./api.js";

/** Shows a message instead of a blank page when part of the screen crashes. */
export default class ErrorBoundary extends Component {
  state = { crashed: false };

  static getDerivedStateFromError() {
    return { crashed: true };
  }

  componentDidCatch(error, info) {
    reportBrowserError(error, info.componentStack?.trim().split("\n")[0]);
  }

  render() {
    if (!this.state.crashed) return this.props.children;
    return (
      <main>
        <h1>This page stopped working</h1>
        <p>The problem has been reported. Your saved tickets are safe.</p>
        <button onClick={() => window.location.reload()}>Reload the page</button>
      </main>
    );
  }
}
