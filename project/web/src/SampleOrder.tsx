import { useEffect, useState } from "react";

import type sample from "../../contracts/example.json";
import "./style.css";

// This read-only screen consumes the v1 synthetic example.
type Sample = typeof sample;
const money = (value: number) => "LKR " + value.toLocaleString("en-US");
const endpoint =
  (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") +
  "/api/v1/example";

function Plan({ data }: { data: Sample }) {
  const { brief, assessment } = data;
  return (
    <>
      <p className="label">Synthetic sample order</p>
      <h1>{brief.idea}</h1>
      <p>
        Buyer budget {money(brief.budget_lkr)} · Due in {brief.deadline_days}{" "}
        days
      </p>
      <section>
        <h2>Production plan</h2>
        <strong>{money(assessment.indicative_total_lkr)}</strong> indicative
        total
        <p>
          {assessment.status} · {assessment.reasons.join(" ")}
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Workshop</th>
                <th>Portfolio evidence</th>
                <th>Bags</th>
                <th>Days</th>
              </tr>
            </thead>
            <tbody>
              {assessment.assignments.map((a) => {
                const maker = data.catalogue.find(
                  (m) => m.maker_id === a.maker_id,
                );
                return (
                  <tr key={a.maker_id}>
                    <th scope="row">{a.maker_id}</th>
                    <td>{maker?.sample ?? "Unknown"}</td>
                    <td>{a.quantity}</td>
                    <td>{maker?.lead_days ?? "Unknown"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <details>
        <summary>How the agents reached this plan</summary>
        <ol>
          {data.trace.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ol>
      </details>
    </>
  );
}

export default function SampleOrder() {
  const [data, setData] = useState<Sample>();
  const [error, setError] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    fetch(endpoint, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("Request failed");
        return response.json();
      })
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [attempt]);
  return (
    <>
      <div>
        {data ? (
          <Plan data={data} />
        ) : error ? (
          <div role="alert">
            <h1>Sample unavailable</h1>
            <p>Check that the API is running, then try again.</p>
            <button onClick={() => retry(attempt + 1)}>Try again</button>
          </div>
        ) : (
          <p role="status">Loading sample order…</p>
        )}
      </div>
    </>
  );
}
