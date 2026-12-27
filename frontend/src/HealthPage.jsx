import { useEffect, useState } from "react";
import { healthDetails, updateProblem } from "./api.js";
import ProblemCard from "./ProblemCard.jsx";

const REFRESH_SECONDS = 10;

function Tile({ name, value, bad }) {
  return (
    <div className={bad ? "bad" : undefined}>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}

export default function HealthPage() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    healthDetails(controller.signal).then(
      (details) => {
        setHealth(details);
        setError("");
      },
      (e) => e.name !== "AbortError" && setError(e.message),
    );
    const timer = setTimeout(() => setRefresh((n) => n + 1), REFRESH_SECONDS * 1000);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [refresh]);

  async function save(id, changes) {
    try {
      await updateProblem(id, changes);
    } catch (e) {
      setError(e.message);
      return false;
    }
    setRefresh((n) => n + 1);
    return true;
  }

  return (
    <div className="health">
      {error && <div className="error" role="alert">{error}</div>}
      {!health && !error && <p className="empty">Checking the app…</p>}
      {health && (
        <>
          <dl className="tiles">
            <Tile name="Open problems" value={health.open_problems} bad={health.open_problems > 0} />
            <Tile name="Database" value={health.database ? "Working" : "Down"} bad={!health.database} />
            <Tile name="Speech and AI" value={health.groq ? "Key added" : "No key"} />
            <Tile name="Version" value={health.version} />
            <Tile name="Running since" value={new Date(health.started_at).toLocaleString([], {
              day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
            })} />
          </dl>

          <h2>Problems</h2>
          {health.problems.length === 0 && (
            <p className="empty">
              {health.database ? "No problems recorded." : "Problems can't be read while the database is down."}
            </p>
          )}
          <ul>
            {health.problems.map((problem) => (
              <ProblemCard key={problem.id} problem={problem}
                onSave={(changes) => save(problem.id, changes)} />
            ))}
          </ul>

          <h2>Speed</h2>
          {health.speeds.length === 0 ? (
            <p className="empty">No requests since the app started.</p>
          ) : (
            <div className="table">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Route</th>
                    <th scope="col">Requests</th>
                    <th scope="col">Failed</th>
                    <th scope="col">Typical</th>
                    <th scope="col">Slowest 5%</th>
                  </tr>
                </thead>
                <tbody>
                  {health.speeds.map((speed) => (
                    <tr key={speed.route}>
                      <td>{speed.route}</td>
                      <td>{speed.requests}</td>
                      <td>{speed.failed}</td>
                      <td>{speed.typical_ms} ms</td>
                      <td>{speed.slow_ms} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
