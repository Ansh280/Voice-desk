import { useEffect, useState } from "react";
import HealthPage from "./HealthPage.jsx";
import TicketsPage from "./TicketsPage.jsx";

export default function App() {
  const [page, setPage] = useState(window.location.hash);

  useEffect(() => {
    const change = () => setPage(window.location.hash);
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);

  const onHealth = page === "#health";
  return (
    <main>
      <header>
        <div>
          <h1>VoiceDesk</h1>
          <p>Support tickets for the team</p>
        </div>
        <nav aria-label="Pages">
          <a href="#tickets" aria-current={onHealth ? undefined : "page"}>Tickets</a>
          <a href="#health" aria-current={onHealth ? "page" : undefined}>Health</a>
        </nav>
      </header>
      {onHealth ? <HealthPage /> : <TicketsPage />}
    </main>
  );
}
