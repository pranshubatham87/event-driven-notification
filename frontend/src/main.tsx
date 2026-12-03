import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Workflow = { id: string; name: string; status: string; schedule: string | null };

function App() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/v1/workflows", { credentials: "include" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Sign in to view workflows.");
        return response.json() as Promise<Workflow[]>;
      })
      .then(setWorkflows)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  return <main>
    <header><h1>PulseFlow</h1><p>Workflow operations</p></header>
    {error && <p className="error">{error}</p>}
    <section><h2>Workflows</h2>{workflows.length === 0 && !error ? <p>No workflows yet.</p> :
      <ul>{workflows.map((workflow) => <li key={workflow.id}><strong>{workflow.name}</strong><span>{workflow.status}</span></li>)}</ul>}</section>
  </main>;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
