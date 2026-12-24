"use client";

import Link from "next/link";
import { Fragment, useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiError,
  analyzeAndPrepare,
  listJobs,
  prepareJobs,
  runSearch,
} from "@/lib/api";
import type { Job } from "@/lib/types";

const STATUS_FILTERS = [
  "ALL",
  "FOUND",
  "MATCHED",
  "PENDING_APPROVAL",
  "APPROVED",
  "SUBMITTED",
  "REJECTED",
  "SKIPPED",
  "FAILED",
];

export default function PipelinePage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [allJobs, setAllJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [minScore, setMinScore] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [useMockPortal, setUseMockPortal] = useState(true);
  const [useArbeitnow, setUseArbeitnow] = useState(false);
  const [filterByQuery, setFilterByQuery] = useState(false);

  const [busy, setBusy] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ kind: "ok" | "warn" | "err"; text: string } | null>(
    null
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const parsedMin = minScore.trim() ? Number(minScore) : undefined;
      const [filtered, total] = await Promise.all([
        listJobs({
          status: statusFilter,
          minScore: Number.isFinite(parsedMin) ? parsedMin : undefined,
        }),
        listJobs(),
      ]);
      setJobs(filtered);
      setAllJobs(total);
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load jobs.",
      });
    } finally {
      setLoading(false);
    }
  }, [statusFilter, minScore]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const countByStatus = (target: string) =>
    allJobs.filter((j) => j.status === target).length;

  const handleSearch = async () => {
    const sources: ("mock_portal" | "arbeitnow")[] = [];
    if (useMockPortal) sources.push("mock_portal");
    if (useArbeitnow) sources.push("arbeitnow");
    if (sources.length === 0) {
      setBanner({ kind: "warn", text: "Select at least one job source." });
      return;
    }

    setBusy("search");
    setBanner(null);
    try {
      const res = await runSearch({
        query: query.trim() || null,
        sources,
        filter_by_query: filterByQuery,
        max_results: 20,
      });
      const warn = res.errors.length ? ` Warnings: ${res.errors.join("; ")}` : "";
      setBanner({
        kind: res.errors.length ? "warn" : "ok",
        text: `Agent 1 complete: ${res.inserted_count} inserted, ${res.skipped_duplicates} skipped as duplicates.${warn}`,
      });
      await refresh();
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Search run failed.",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleAnalyzePrepare = async () => {
    setBusy("ai");
    setBanner(null);
    try {
      const res = await analyzeAndPrepare(10);
      setBanner({
        kind: "ok",
        text: `Analyzed ${res.analysis.analyzed_count} jobs (${res.analysis.matched_count} matched, ${res.analysis.rejected_count} rejected). Prepared ${res.preparation.prepared_count} application package(s).`,
      });
      await refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setBanner({
          kind: "warn",
          text: "Agents 2 & 3 (/api/ai/*) are not mounted yet. Merge feat/shahrukh-agent2-3 or use Seed Demo on the Review Queue page.",
        });
      } else {
        setBanner({
          kind: "err",
          text: err instanceof Error ? err.message : "Analyze & Prepare failed.",
        });
      }
    } finally {
      setBusy(null);
    }
  };

  const handlePrepareOne = async (jobId: string) => {
    setBusy(`prep_${jobId}`);
    setBanner(null);
    try {
      const res = await prepareJobs([jobId]);
      setBanner({
        kind: res.failed_count > 0 ? "warn" : "ok",
        text: `Prepared ${res.prepared_count} package(s) for ${jobId} (${res.failed_count} failed).`,
      });
      await refresh();
    } catch (err) {
      setBanner({
        kind: err instanceof ApiError && err.status === 404 ? "warn" : "err",
        text:
          err instanceof ApiError && err.status === 404
            ? "Agent 3 (/api/ai/prepare) is not mounted yet."
            : err instanceof Error
              ? err.message
              : "Failed to prepare job.",
      });
    } finally {
      setBusy(null);
    }
  };

  const stats = [
    { label: "Total Jobs", value: allJobs.length },
    { label: "Found", value: countByStatus("FOUND") },
    { label: "Matched", value: countByStatus("MATCHED") },
    { label: "Pending Review", value: countByStatus("PENDING_APPROVAL") },
    { label: "Submitted", value: countByStatus("SUBMITTED") },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-neutral-900">
            Job Pipeline
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Fetch postings, inspect extracted matches, and move jobs into the approval queue.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleAnalyzePrepare()}
          disabled={busy !== null}
          className="rounded-md border border-neutral-300 bg-white px-3.5 py-2 text-sm font-medium text-neutral-900 hover:bg-neutral-100 disabled:opacity-50"
        >
          {busy === "ai" ? "Running Agents 2 & 3..." : "Analyze & Prepare"}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-neutral-200 bg-neutral-200 sm:grid-cols-5">
        {stats.map((s) => (
          <div key={s.label} className="bg-white px-4 py-3">
            <div className="text-xs text-neutral-500">{s.label}</div>
            <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-neutral-900">
              {s.value}
            </div>
          </div>
        ))}
      </div>

      {banner && (
        <div
          className={`rounded-md border px-3.5 py-2.5 text-sm ${
            banner.kind === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : banner.kind === "warn"
                ? "border-amber-200 bg-amber-50 text-amber-900"
                : "border-red-200 bg-red-50 text-red-900"
          }`}
        >
          {banner.text}
        </div>
      )}

      <section className="rounded-lg border border-neutral-200 bg-white p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label
              htmlFor="search-query"
              className="block text-xs font-medium text-neutral-600"
            >
              Search keyword (optional)
            </label>
            <input
              id="search-query"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Python FastAPI"
              className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm focus:border-neutral-900 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-4 pb-1.5 text-sm text-neutral-700">
            <label className="inline-flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={useMockPortal}
                onChange={(e) => setUseMockPortal(e.target.checked)}
                className="rounded border-neutral-300"
              />
              mock_portal
            </label>
            <label className="inline-flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={useArbeitnow}
                onChange={(e) => setUseArbeitnow(e.target.checked)}
                className="rounded border-neutral-300"
              />
              arbeitnow
            </label>
            <label className="inline-flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={filterByQuery}
                onChange={(e) => setFilterByQuery(e.target.checked)}
                className="rounded border-neutral-300"
              />
              Filter by keyword
            </label>
          </div>

          <button
            type="button"
            onClick={() => void handleSearch()}
            disabled={busy !== null}
            className="rounded-md bg-neutral-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-neutral-800 disabled:opacity-50"
          >
            {busy === "search" ? "Fetching..." : "Fetch Jobs (Agent 1)"}
          </button>
        </div>
      </section>

      <section className="overflow-hidden rounded-lg border border-neutral-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-4 py-3">
          <div className="flex flex-wrap gap-1">
            {STATUS_FILTERS.map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded px-2 py-1 font-mono text-[11px] font-medium transition-colors ${
                  statusFilter === st
                    ? "bg-neutral-900 text-white"
                    : "text-neutral-600 hover:bg-neutral-100"
                }`}
              >
                {st}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2 text-xs text-neutral-600">
            <label htmlFor="min-score">Min score</label>
            <input
              id="min-score"
              type="number"
              min={0}
              max={100}
              value={minScore}
              onChange={(e) => setMinScore(e.target.value)}
              placeholder="0"
              className="w-16 rounded border border-neutral-300 px-2 py-1 font-mono text-xs"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-neutral-200 bg-neutral-50 text-xs font-medium text-neutral-500">
                <th className="px-4 py-2.5">Role / Company</th>
                <th className="px-3 py-2.5">Source</th>
                <th className="px-3 py-2.5">Mode</th>
                <th className="px-3 py-2.5">Apply</th>
                <th className="px-3 py-2.5 text-right">Score</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200">
              {loading && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-sm text-neutral-500">
                    Loading jobs...
                  </td>
                </tr>
              )}
              {!loading && jobs.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-sm text-neutral-500">
                    No jobs match this filter. Click Fetch Jobs (Agent 1) above to load postings.
                  </td>
                </tr>
              )}
              {!loading &&
                jobs.map((job) => {
                  const open = expandedId === job.id;
                  return (
                    <Fragment key={job.id}>
                      <tr className="hover:bg-neutral-50">
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => setExpandedId(open ? null : job.id)}
                            className="text-left"
                          >
                            <div className="font-medium text-neutral-900 hover:underline">
                              {job.title}
                            </div>
                            <div className="text-xs text-neutral-500">
                              {job.company}
                              {job.location ? ` / ${job.location}` : ""}
                              <span className="ml-2 font-mono text-[11px] text-neutral-400">
                                {job.id}
                              </span>
                            </div>
                          </button>
                        </td>
                        <td className="px-3 py-3 font-mono text-xs text-neutral-600">
                          {job.source}
                        </td>
                        <td className="px-3 py-3 text-xs text-neutral-600">
                          {job.work_mode ?? "-"}
                        </td>
                        <td className="px-3 py-3 font-mono text-xs text-neutral-600">
                          {job.apply_type}
                        </td>
                        <td className="px-3 py-3 text-right font-mono text-xs tabular-nums text-neutral-800">
                          {job.match_score !== null ? `${job.match_score}` : "-"}
                        </td>
                        <td className="px-3 py-3">
                          <StatusBadge status={job.status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          {job.status === "MATCHED" ? (
                            <button
                              type="button"
                              onClick={() => void handlePrepareOne(job.id)}
                              disabled={busy !== null}
                              className="rounded border border-neutral-300 bg-white px-2.5 py-1 text-xs font-medium text-neutral-800 hover:bg-neutral-100"
                            >
                              Prepare
                            </button>
                          ) : ["PENDING_APPROVAL", "APPROVED", "SUBMITTED", "FAILED", "SKIPPED"].includes(
                              job.status
                            ) ? (
                            <Link
                              href={`/queue?job=${encodeURIComponent(job.id)}`}
                              className="text-xs font-medium text-neutral-900 underline underline-offset-2 hover:text-neutral-600"
                            >
                              Review
                            </Link>
                          ) : (
                            <button
                              type="button"
                              onClick={() => setExpandedId(open ? null : job.id)}
                              className="text-xs text-neutral-500 hover:text-neutral-900"
                            >
                              {open ? "Hide" : "Details"}
                            </button>
                          )}
                        </td>
                      </tr>
                      {open && (
                        <tr className="bg-neutral-50">
                          <td colSpan={7} className="px-4 py-4 text-xs text-neutral-700">
                            <div className="grid gap-4 md:grid-cols-3">
                              <div className="md:col-span-2">
                                <div className="font-semibold text-neutral-900">
                                  Job description
                                </div>
                                <p className="mt-1 whitespace-pre-wrap leading-relaxed text-neutral-600">
                                  {job.jd_text}
                                </p>
                                <div className="mt-2">
                                  <a
                                    href={job.apply_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="font-mono text-[11px] text-neutral-900 underline"
                                  >
                                    {job.apply_url}
                                  </a>
                                </div>
                              </div>
                              <div className="space-y-3">
                                {job.match_reason && (
                                  <div>
                                    <div className="font-semibold text-neutral-900">
                                      Match reason
                                    </div>
                                    <p className="mt-0.5 text-neutral-600">{job.match_reason}</p>
                                  </div>
                                )}
                                {job.matched_skills.length > 0 && (
                                  <div>
                                    <div className="font-semibold text-neutral-900">
                                      Matched skills
                                    </div>
                                    <div className="mt-1 flex flex-wrap gap-1">
                                      {job.matched_skills.map((sk) => (
                                        <span
                                          key={sk}
                                          className="rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] text-emerald-800"
                                        >
                                          {sk}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                                {job.missing_skills.length > 0 && (
                                  <div>
                                    <div className="font-semibold text-neutral-900">
                                      Missing skills
                                    </div>
                                    <div className="mt-1 flex flex-wrap gap-1">
                                      {job.missing_skills.map((sk) => (
                                        <span
                                          key={sk}
                                          className="rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] text-amber-800"
                                        >
                                          {sk}
                                        </span>
                                      ))}
                                    </div>
                                  </div>
                                )}
                                {job.screening_questions.length > 0 && (
                                  <div>
                                    <div className="font-semibold text-neutral-900">
                                      Screening questions
                                    </div>
                                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-neutral-600">
                                      {job.screening_questions.map((q) => (
                                        <li key={q}>{q}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                              </div>
                            </div>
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
