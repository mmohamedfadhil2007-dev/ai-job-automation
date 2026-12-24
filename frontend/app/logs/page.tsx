"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { listAgentRuns } from "@/lib/api";
import type { AgentRun } from "@/lib/types";

const AGENT_OPTIONS = ["ALL", "agent1_search", "agent2_analysis", "agent3_prep", "agent4_apply"];

export default function LogsPage() {
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [agentName, setAgentName] = useState("ALL");
  const [jobId, setJobId] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listAgentRuns({ agentName, jobId });
      setRuns(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load logs.");
    } finally {
      setLoading(false);
    }
  }, [agentName, jobId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-neutral-900">Agent Logs</h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Execution history, token counts, latency, and errors across all agents.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-sm font-medium text-neutral-800 hover:bg-neutral-100"
        >
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-900">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-neutral-200 bg-white px-4 py-3">
        <div className="flex items-center gap-2 text-xs text-neutral-600">
          <label htmlFor="agent-filter">Agent</label>
          <select
            id="agent-filter"
            value={agentName}
            onChange={(e) => setAgentName(e.target.value)}
            className="rounded border border-neutral-300 bg-white px-2 py-1 font-mono text-xs"
          >
            {AGENT_OPTIONS.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2 text-xs text-neutral-600">
          <label htmlFor="job-filter">Job ID</label>
          <input
            id="job-filter"
            value={jobId}
            onChange={(e) => setJobId(e.target.value)}
            placeholder="e.g. mock_001"
            className="w-36 rounded border border-neutral-300 px-2 py-1 font-mono text-xs"
          />
        </div>
        <div className="ml-auto font-mono text-xs text-neutral-500">{runs.length} entries</div>
      </div>

      <section className="overflow-hidden rounded-lg border border-neutral-200 bg-white">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-neutral-200 bg-neutral-50 font-medium text-neutral-500">
                <th className="px-4 py-2.5">Time</th>
                <th className="px-3 py-2.5">Agent</th>
                <th className="px-3 py-2.5">Action</th>
                <th className="px-3 py-2.5">Job ID</th>
                <th className="px-3 py-2.5">Model</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5 text-right">Tokens (in/out)</th>
                <th className="px-4 py-2.5 text-right">Duration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 font-mono">
              {loading && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center font-sans text-sm text-neutral-500">
                    Loading logs...
                  </td>
                </tr>
              )}
              {!loading && runs.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center font-sans text-sm text-neutral-500">
                    No agent run entries found.
                  </td>
                </tr>
              )}
              {!loading &&
                runs.map((run) => {
                  const open = expandedId === run.id;
                  return (
                    <Fragment key={run.id}>
                      <tr
                        onClick={() => setExpandedId(open ? null : run.id)}
                        className="cursor-pointer hover:bg-neutral-50"
                      >
                        <td className="whitespace-nowrap px-4 py-2.5 text-neutral-600">
                          {new Date(run.created_at).toLocaleString()}
                        </td>
                        <td className="px-3 py-2.5 text-neutral-900">{run.agent_name}</td>
                        <td className="px-3 py-2.5 text-neutral-700">{run.action}</td>
                        <td className="px-3 py-2.5 text-neutral-600">{run.job_id ?? "-"}</td>
                        <td className="px-3 py-2.5 text-neutral-600">{run.model_name ?? "-"}</td>
                        <td className="px-3 py-2.5">
                          <StatusBadge status={run.status} />
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-neutral-700">
                          {run.prompt_tokens} / {run.eval_tokens}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-neutral-700">
                          {run.duration_ms} ms
                        </td>
                      </tr>
                      {open && (
                        <tr className="bg-neutral-50">
                          <td colSpan={8} className="px-4 py-3">
                            {run.error_message && (
                              <div className="mb-2 rounded border border-red-200 bg-red-50 px-3 py-2 text-red-800">
                                Error: {run.error_message}
                              </div>
                            )}
                            <pre className="overflow-x-auto rounded border border-neutral-200 bg-white p-3 text-[11px] text-neutral-700">
                              {JSON.stringify(run.meta, null, 2)}
                            </pre>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
