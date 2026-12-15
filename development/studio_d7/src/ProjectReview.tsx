import {useRef, useState} from "react";
import {parseSnapshotJson} from "./snapshot-json";
import "./project-review.css";

type Step = {before:string; after:string; trigger:string};
type Report = {
  schema:string; project:string; files:Record<string,string>;
  glca:{start:string; goal:string; rooms:number; edges:number; route:Step[]};
  godot:{preset:string; scope:string};
  runtime_verified:false; may_dispatch:false; production_go:false;
};
const sources = ["project.godot","main.tscn","export_presets.cfg","data/retail_k001_runtime_transition_evidence_v1.json"];
const matches = (value:unknown, pattern:RegExp) => typeof value === "string" && pattern.test(value);
const room = (id:unknown) => matches(id,/^R[0-9]{1,6}$/);

export function readReview(text:string):Report {
  const r = parseSnapshotJson(text) as Report;
  const g = r?.glca;
  if (r?.schema !== "OpenRemaster.StudioProjectReview.v1" ||
      !matches(r.project,/^OpenAzrael[A-Za-z0-9 ._-]{0,110}$/) ||
      r.runtime_verified !== false || r.production_go !== false || r.may_dispatch !== false ||
      r.godot?.scope !== "PRESET_ONLY" || !matches(r.godot.preset,/^[A-Za-z0-9 ._-]{1,100}$/) ||
      !r.files || Object.keys(r.files).length !== sources.length ||
      !sources.every(key => matches(r.files[key],/^[a-f0-9]{64}$/)) ||
      !room(g?.start) || !room(g.goal) || g.start === g.goal ||
      !Number.isInteger(g.rooms) || g.rooms < 2 || g.rooms > 256 ||
      !Number.isInteger(g.edges) || g.edges < 0 || g.edges > 4096 ||
      !Array.isArray(g.route) || g.route.length >= g.rooms || g.route.length > g.edges) throw Error("Invalid report");
  const seen = new Set([g.start]);
  let cursor = g.start;
  for (const step of g.route) {
    if (step?.before !== cursor || !room(step.after) || seen.has(step.after) ||
        !matches(step.trigger,/^[A-Za-z0-9_-]{1,80}$/)) throw Error("Invalid route");
    seen.add(step.after);
    cursor = step.after;
  }
  if (g.route.length && cursor !== g.goal) throw Error("Incomplete route");
  return r;
}

type DevSession = {studioProjectRun?:(task:"glca"|"godot")=>Promise<string>};

export function ProjectReview({native=false}:{native?:boolean}) {
  const invoke = window.__TAURI_INTERNALS__?.invoke;
  const run:DevSession["studioProjectRun"] = native && invoke ? async task=>{
    const value = await invoke("project_session",{task});
    if (typeof value !== "string") throw Error("Invalid project result");
    return value;
  } : (window as DevSession).studioProjectRun;
  const [busy,setBusy] = useState(false);
  const [local,setLocal] = useState(false);
  async function launch(task:"glca"|"godot") {
    if (!run || busy) return;
    ++request.current;
    setBusy(true);
    setMessage(task==="glca" ? "Running GLCA…" : "Running Godot on the pinned PCK…");
    try {
      if (task==="glca") {
        setReport(null);
        setLocal(false);
        setReport(readReview(await run(task)));
        setLocal(true);
        setMessage("GLCA completed on the session snapshot.");
      } else {
        setMessage(await run(task));
      }
    } catch {
      setMessage("Run failed. Check the local DEV session log.");
    } finally {
      setBusy(false);
    }
  }
  const [report,setReport] = useState<Report|null>(null);
  const [message,setMessage] = useState("");
  const request = useRef(0);
  async function load(file?:File) {
    setLocal(false);
    const id = ++request.current;
    setReport(null);
    setMessage(file ? "Reading report…" : "");
    if (!file) return;
    try {
      if (file.size > 1048576) throw Error();
      const next = readReview(new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()));
      if (request.current === id) {setReport(next); setMessage("");}
    } catch {
      if (request.current === id) setMessage("Cannot read this report. Choose a valid OpenAzrael Studio review JSON file up to 1 MiB.");
    }
  }
  const g = report?.glca;
  return <section className="panel project-review" aria-labelledby="review-title">
    <div className="review-line"><div><div className="eyebrow">GLCA / Godot · {native ? "Desktop DEV session" : "Local report"}</div>
      <h2 id="review-title">{report?.project ?? "OpenAzrael project review"}</h2></div>
      <div className="review-actions">
        {run && <>
          <button className="top-button" disabled={busy} onClick={()=>void launch("glca")}>Run GLCA</button>
          <button className="top-button" disabled={busy || !local || !report?.glca.route.length} onClick={()=>void launch("godot")}>Run Godot route</button>
        </>}
        <label className="top-button">{report ? "Replace report" : "Open report"}
          <input disabled={busy} type="file" accept=".json,application/json" onChange={event=>{
            const file=event.target.files?.[0]; event.target.value=""; void load(file);
          }}/>
        </label>
        {report && <button disabled={busy} className="top-button" onClick={()=>void load()}>Clear</button>}
      </div>
    </div>
    <div role="status">{message}</div>
    {report && g ? <>
      <div className="review-grid">
        <div><h3>GLCA · Room connections</h3>
          <p>{g.rooms} rooms · {g.edges} directed triggers</p>
          <strong>{g.route.length ? [g.start,...g.route.map(step=>step.after)].join(" → ") : "No recorded route from "+g.start+" to "+g.goal}</strong>
          <ol>{g.route.map(step=><li key={step.before}>{step.before} → {step.after} <code>{step.trigger}</code></li>)}</ol>
        </div>
        <div><h3>Godot · Windows preset</h3><p>{report.godot.preset}</p>
          <strong>Preset matches DEV policy</strong>
          <p>Separate PCK · Console wrapper · Signing off</p>
          <p>Preset inspection does not verify the export.</p>
        </div>
      </div>
      <p>{local ? "GLCA checks connections in the snapshot. Godot tests movement separately in the selected export." :
        "Imported observations only. Studio has not authenticated the report or tested movement in the game."}</p>
      <details><summary>Source files and SHA-256</summary>{sources.map(key=><p key={key}>{key}<br/><code>{report.files[key]}</code></p>)}</details>
    </> : <p>Inspect room connections and Windows export settings. Files stay local.</p>}
    <details><summary>How to create a report</summary><p>From development/studio_d7, run the following command on a project snapshot.</p>
      <code>python -I -B tools/inspect_openazrael.py SNAPSHOT &gt; review.json</code>
    </details>
  </section>;
}
