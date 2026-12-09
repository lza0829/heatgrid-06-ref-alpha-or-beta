import React, { useCallback, useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.summary || data.detail || res.statusText);
  return data;
}

// 顶栏步骤条：命名刻意避开邻仓「一览/合取/对照/体检/说明」句式
const STEPS = [
  ["/", "场次装载"],
  ["/slice", "截面读数"],
  ["/cap", "帽内校核"],
  ["/dual", "双基准听边"],
  ["/walls", "边壁设定"],
  ["/spots", "热斑清单"],
  ["/sanitize", "访存巡检"],
  ["/pass", "通关并表"],
  ["/howto", "使用须知"],
];

function Sheet({ title, data, err, busy, onRun, runLabel, onReload }) {
  const verdict =
    data?.ok === true ? "本项过关" : data?.ok === false ? "本项未过" : "";
  return (
    <article className="sheet">
      <div className="sheet-head">
        <h1>{data?.title || title}</h1>
        {verdict && (
          <span className={`verdict ${data.ok ? "pass" : "fail"}`}>{verdict}</span>
        )}
      </div>
      {err && <p className="fault">{err}</p>}
      <p className="lead">{data?.summary || (busy ? "正在取数…" : "尚未取数")}</p>
      {!!data?.lines?.length && (
        <ol className="facts">
          {data.lines.map((line, i) => (
            <li key={i}>
              <span className="idx">{String(i + 1).padStart(2, "0")}</span>
              <span>{line}</span>
            </li>
          ))}
        </ol>
      )}
      {data?.report && <div className="memo">{data.report}</div>}
      {data?.table?.headers && (
        <table className="grid-table">
          <thead>
            <tr>
              {data.table.headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data.table.rows || []).map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="actions">
        {onRun && (
          <button type="button" disabled={busy} onClick={onRun}>
            {busy ? "执行中…" : runLabel || "执行"}
          </button>
        )}
        {onReload && (
          <button type="button" className="ghost" disabled={busy} onClick={onReload}>
            {busy ? "读取中…" : "重新读取"}
          </button>
        )}
      </div>
    </article>
  );
}

function usePage(path, method = "GET") {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setBusy(true);
    setErr("");
    try {
      const d = await api(path, method === "POST" ? { method: "POST", body: "{}" } : undefined);
      setData(d);
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }, [path, method]);
  useEffect(() => {
    if (method === "GET") load();
  }, [load, method]);
  return { data, err, busy, load };
}

function LoadPage() {
  const { data, err, busy, load } = usePage("/api/grid");
  return (
    <Sheet title="场次装载" data={data} err={err} busy={busy} onReload={load} />
  );
}

function SlicePage() {
  const { data, err, busy, load } = usePage("/api/profile", "POST");
  return (
    <Sheet
      title="截面读数"
      data={data}
      err={err}
      busy={busy}
      onRun={load}
      runLabel="推进并取样"
    />
  );
}

function CapPage() {
  const { data, err, busy, load } = usePage("/api/error");
  return <Sheet title="帽内校核" data={data} err={err} busy={busy} onReload={load} />;
}

function DualPage() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    setErr("");
    try {
      setData(await api("/api/listen"));
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const switchSide = async (side) => {
    setBusy(true);
    setErr("");
    try {
      setData(await api("/api/listen", { method: "POST", body: JSON.stringify({ side }) }));
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const current = data?.listen?.side;
  const fixtures = data?.dual?.fixtures || [];
  return (
    <article className="sheet">
      <div className="sheet-head">
        <h1>{data?.title || "双基准听边"}</h1>
        {data?.ok === true && <span className="verdict pass">所听边权威灯全过</span>}
        {data?.ok === false && data && <span className="verdict fail">所听边有灭灯</span>}
      </div>
      {err && <p className="fault">{err}</p>}
      <p className="lead">{data?.summary || (busy ? "正在取数…" : "尚未取数")}</p>

      <div className="side-bar" role="group" aria-label="听边换面">
        <span className="side-bar-label">持久化听边</span>
        <button
          type="button"
          className={`side-btn${current === "alpha" ? " active" : ""}`}
          disabled={busy}
          onClick={() => switchSide("alpha")}
        >
          听甲 · alpha
        </button>
        <button
          type="button"
          className={`side-btn${current === "beta" ? " active" : ""}`}
          disabled={busy}
          onClick={() => switchSide("beta")}
        >
          听乙 · beta
        </button>
        <button type="button" className="ghost" disabled={busy} onClick={load}>
          {busy ? "读取中…" : "重新读取"}
        </button>
      </div>

      {!!fixtures.length && (
        <div className="identity-cards">
          {fixtures.map((f) => (
            <div className="identity-card" key={f.fixture}>
              <p className="identity-title">{f.fixture}</p>
              <p>
                甲份 <code>{f.baselines.alpha.file}</code>
                <span className="sha">sha256:{f.baselines.alpha.sha256.slice(0, 12)}</span>
              </p>
              <p>
                乙份 <code>{f.baselines.beta.file}</code>
                <span className="sha">sha256:{f.baselines.beta.sha256.slice(0, 12)}</span>
              </p>
              <p className={`lamp-line ${f.lamp === "PASS" ? "pass-text" : "fail-text"}`}>
                权威灯（听{f.listen_cn}）：{f.lamp_cn} {f.lamp}
              </p>
            </div>
          ))}
        </div>
      )}

      {!!data?.lines?.length && (
        <ol className="facts">
          {data.lines.map((line, i) => (
            <li key={i}>
              <span className="idx">{String(i + 1).padStart(2, "0")}</span>
              <span>{line}</span>
            </li>
          ))}
        </ol>
      )}

      {data?.table?.headers && (
        <table className="grid-table">
          <thead>
            <tr>
              {data.table.headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data.table.rows || []).map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="actions">
        <p className="hint">
          换面写入 data/runs/listen_side.txt；冷启新进程仍认同一基准身份，两对双基准的过灭随同一听边对调，
          未听的另一份基准只作对照、不得单独改灯。
        </p>
      </div>
    </article>
  );
}

function WallsPage() {
  const { data, err, busy, load } = usePage("/api/boundary");
  return <Sheet title="边壁设定" data={data} err={err} busy={busy} onReload={load} />;
}

function SpotsPage() {
  const { data, err, busy, load } = usePage("/api/sources");
  return <Sheet title="热斑清单" data={data} err={err} busy={busy} onReload={load} />;
}

function SanitizePage() {
  const { data, err, busy, load } = usePage("/api/memory", "POST");
  return (
    <Sheet
      title="访存巡检"
      data={data}
      err={err}
      busy={busy}
      onRun={load}
      runLabel="开检"
    />
  );
}

function PassPage() {
  const { data, err, busy, load } = usePage("/api/suite", "POST");
  return (
    <Sheet
      title="通关并表"
      data={data}
      err={err}
      busy={busy}
      onRun={load}
      runLabel="并表裁定"
    />
  );
}

function HowtoPage() {
  const { data, err, busy, load } = usePage("/api/guide");
  return <Sheet title="使用须知" data={data} err={err} busy={busy} onReload={load} />;
}

export default function App() {
  return (
    <div className="bench">
      <header className="mast">
        <div>
          <p className="mast-brand">热格</p>
          <p className="mast-note">二维热场有限差分工作台：装载场次、读截面、校误差帽，并做访存巡检。</p>
        </div>
        <div className="mast-meta">
          heat field desk
          <br />
          port 9900
        </div>
      </header>
      <nav className="steps">
        {STEPS.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"}>
            {label}
          </NavLink>
        ))}
      </nav>
      <main className="workspace">
        <Routes>
          <Route path="/" element={<LoadPage />} />
          <Route path="/slice" element={<SlicePage />} />
          <Route path="/cap" element={<CapPage />} />
          <Route path="/dual" element={<DualPage />} />
          <Route path="/walls" element={<WallsPage />} />
          <Route path="/spots" element={<SpotsPage />} />
          <Route path="/sanitize" element={<SanitizePage />} />
          <Route path="/pass" element={<PassPage />} />
          <Route path="/howto" element={<HowtoPage />} />
        </Routes>
      </main>
    </div>
  );
}
