import { useEffect, useState } from "react";
import type { MakerPublic } from "./api";

type Outcome = {
  mode: string;
  question: string;
  steps: {
    skill: string;
    task: string;
    matches: {
      makerId: string;
      evidence: { workId: string | null; title: string; quote: string }[];
    }[];
  }[];
};

export function SkillResults({
  idea,
  makers,
  searchKey = 0,
}: {
  idea: string;
  makers: MakerPublic[];
  searchKey?: number;
}) {
  const [result, setResult] = useState<Outcome>();
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    setResult(undefined);
    setFailed(false);
    const payloadMakers = makers.map((m) => ({
      id: m.id,
      name: m.display_name,
      craft: m.craft,
      bio: `${m.services} ${m.bio}`.trim(),
      works: m.works.map((w) => ({
        id: w.id,
        title: w.title,
        description: w.description,
      })),
    }));
    fetch(
      (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000") +
        "/api/v1/discovery/skills",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: ctrl.signal,
        body: JSON.stringify({ idea, makers: payloadMakers }),
      },
    )
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setResult)
      .catch(() => {
        if (!ctrl.signal.aborted) setFailed(true);
      });
    return () => ctrl.abort();
  }, [idea, makers, attempt, searchKey]);

  if (failed)
    return (
      <p role="alert">
        Skill matching is unavailable.{" "}
        <button type="button" onClick={() => retry(attempt + 1)}>
          Retry
        </button>
      </p>
    );
  if (!result)
    return <p role="status">Checking skills and portfolio evidence…</p>;

  return (
    <div aria-live="polite">
      <h3>Skills for “{idea}”</h3>
      <small>
        {result.mode === "fixture"
          ? "Offline skill rules"
          : "Gemini interpretation"}{" "}
        · Individual skill preview only (sign in as a buyer for capacity,
        split, deadline & budget checks)
      </small>
      {result.question && <p>{result.question} Update your brief above.</p>}
      {result.steps.map((step, i) => (
        <article key={i}>
          <h3>{step.skill}</h3>
          <p>{step.task}</p>
          {!step.matches.length && <p>No supporting workshop evidence yet.</p>}
          {step.matches.map((m) => (
            <div key={m.makerId}>
              <a href={"#maker/" + m.makerId}>
                {makers.find((x) => x.id === m.makerId)?.display_name ??
                  m.makerId}
              </a>
              <ul>
                {m.evidence.map((e, j) => (
                  <li key={j}>
                    <b>{e.title}</b> · {e.quote}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </article>
      ))}
      {!!result.steps.length && (
        <p>
          Confirm materials, handoffs and availability with the suggested
          workshops.
        </p>
      )}
    </div>
  );
}
