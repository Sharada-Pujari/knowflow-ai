import { useEffect, useState } from "react";
import { api } from "../api";
import { Bars } from "./Ask";

export default function Analytics() {
  const [datasets, setDatasets] = useState([]);
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh(preferId) {
    const rows = await api("/api/analytics/datasets");
    setDatasets(rows);
    const next = preferId || selected || rows[0]?.id || "";
    setSelected(next);
    return next;
  }

  useEffect(() => {
    refresh().catch((err) => setError(err.message));
  }, []);

  async function upload(event) {
    event.preventDefault();
    const file = event.target.file.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    const body = new FormData();
    body.set("file", file);
    try {
      const created = await api("/api/analytics/upload", { method: "POST", body });
      const id = await refresh(created.id);
      setResult(await api("/api/analytics/analyze", { method: "POST", json: { dataset_id: id } }));
      event.target.reset();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function analyze(event) {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      setResult(await api("/api/analytics/analyze", { method: "POST", json: { dataset_id: selected } }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold">Sales</h1>
      <p className="mt-1 text-sm text-zinc-400">Numbers are calculated from the spreadsheet. The model does not do the arithmetic.</p>
      <form className="mt-6 flex flex-wrap items-center gap-3" onSubmit={upload}>
        <input name="file" type="file" accept=".csv,.xlsx" required />
        <button className="rounded-lg bg-indigo-500 px-4 py-2 disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Working…" : "Upload and calculate"}
        </button>
      </form>
      {datasets.length > 0 && (
        <form className="mt-4 flex flex-wrap items-center gap-3" onSubmit={analyze}>
          <select className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2" value={selected} onChange={(event) => setSelected(event.target.value)}>
            {datasets.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>{dataset.filename}</option>
            ))}
          </select>
          <button className="rounded-lg border border-zinc-700 px-4 py-2" type="submit">Recalculate</button>
        </form>
      )}
      {error && <p className="mt-3 text-sm text-rose-300">{error}</p>}
      {result && (
        <div className="mt-6 space-y-4">
          <div className="grid gap-3 md:grid-cols-3">
            <Stat label="Revenue" value={result.revenue} />
            <Stat label="Average order value" value={result.average_order_value} />
            <Stat label="Valid orders" value={result.valid_orders} />
          </div>
          <div className="rounded-2xl border border-zinc-800 bg-zinc-900 p-4">
            <Bars title="Monthly revenue" rows={result.monthly_trend} labelKey="month" valueKey="revenue" />
            <Bars title="Product revenue" rows={result.product_performance} labelKey="product" valueKey="revenue" />
          </div>
          <div className="rounded-2xl border border-zinc-800 p-4">
            <h2 className="font-medium">Recommendations</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-zinc-300">
              {result.recommendations.map((item) => <li key={item}>{item}</li>)}
            </ul>
            {result.anomalies?.length > 0 && (
              <>
                <h2 className="mt-4 font-medium">Unusual orders</h2>
                <ul className="mt-2 text-sm text-zinc-300">
                  {result.anomalies.map((item) => (
                    <li key={`${item.order_date}-${item.product}-${item.revenue}`}>
                      {item.order_date} · {item.product} · {item.revenue}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900 px-4 py-3">
      <p className="text-xs uppercase tracking-wide text-zinc-500">{label}</p>
      <p className="mt-1 text-2xl">{value}</p>
    </div>
  );
}
