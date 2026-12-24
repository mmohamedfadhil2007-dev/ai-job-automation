"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  approveApplication,
  listApplications,
  listJobs,
  seedDemo,
  skipApplication,
  submitApplication,
} from "@/lib/api";
import type { ApplicationRow, Job, SubmitResponse } from "@/lib/types";

function QueueContent() {
  const searchParams = useSearchParams();
  const initialJobParam = searchParams.get("job");

  const [apps, setApps] = useState<ApplicationRow[]>([]);
  const [jobsById, setJobsById] = useState<Record<string, Job>>({});
  const [selectedJobId, setSelectedJobId] = useState<string | null>(initialJobParam);
  const [headless, setHeadless] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [lastSubmit, setLastSubmit] = useState<SubmitResponse | null>(null);
  const [banner, setBanner] = useState<{ kind: "ok" | "warn" | "err"; text: string } | null>(
    null
  );

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [appRows, jobRows] = await Promise.all([listApplications(), listJobs()]);
      const map: Record<string, Job> = {};
      for (const j of jobRows) map[j.id] = j;
      setApps(appRows);
      setJobsById(map);
      setSelectedJobId((prev) => {
        if (prev && appRows.some((a) => a.job_id === prev)) return prev;
        if (initialJobParam && appRows.some((a) => a.job_id === initialJobParam)) {
          return initialJobParam;
        }
        return appRows[0]?.job_id ?? null;
      });
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to load applications.",
      });
    } finally {
      setLoading(false);
    }
  }, [initialJobParam]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const selectedApp = apps.find((a) => a.job_id === selectedJobId) ?? null;
  const selectedJob = selectedApp ? jobsById[selectedApp.job_id] : undefined;

  const handleSeedDemo = async () => {
    setBusy("seed");
    setBanner(null);
    setLastSubmit(null);
    try {
      const res = await seedDemo();
      setBanner({
        kind: "ok",
        text: `Seeded demo package for ${res.job_id} with status ${res.status} (approval reset to false).`,
      });
      setSelectedJobId(res.job_id);
      await refresh();
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Seed demo failed.",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleApprove = async (jobId: string) => {
    setBusy("approve");
    setBanner(null);
    try {
      await approveApplication(jobId);
      setBanner({
        kind: "ok",
        text: `Approved ${jobId}. Submit Application is now unlocked.`,
      });
      await refresh();
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Approval failed.",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleSkip = async (jobId: string) => {
    setBusy("skip");
    setBanner(null);
    try {
      await skipApplication(jobId);
      setBanner({ kind: "warn", text: `Skipped ${jobId}.` });
      await refresh();
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Skip failed.",
      });
    } finally {
      setBusy(null);
    }
  };

  const handleSubmit = async (jobId: string) => {
    setBusy("submit");
    setBanner(null);
    setLastSubmit(null);
    try {
      const res = await submitApplication(jobId, headless);
      setLastSubmit(res);
      setBanner({
        kind: res.status === "SUBMITTED" ? "ok" : "err",
        text: `${jobId}: ${res.status} - ${res.submission_result}`,
      });
      await refresh();
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Submission failed.",
      });
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-neutral-900">
            Review & Approval Queue
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Inspect each tailored package. Agent 4 submits only after explicit approval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex items-center gap-1.5 text-xs text-neutral-600">
            <input
              type="checkbox"
              checked={headless}
              onChange={(e) => setHeadless(e.target.checked)}
              className="rounded border-neutral-300"
            />
            Headless browser
          </label>
          <button
            type="button"
            onClick={() => void handleSeedDemo()}
            disabled={busy !== null}
            className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-sm font-medium text-neutral-900 hover:bg-neutral-100 disabled:opacity-50"
          >
            {busy === "seed" ? "Seeding..." : "Seed Demo (mock_001)"}
          </button>
        </div>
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

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="overflow-hidden rounded-lg border border-neutral-200 bg-white lg:col-span-4">
          <div className="border-b border-neutral-200 px-4 py-2.5 text-xs font-medium text-neutral-500">
            Applications ({apps.length})
          </div>
          {loading ? (
            <div className="px-4 py-8 text-center text-sm text-neutral-500">Loading...</div>
          ) : apps.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-neutral-500">
              Queue is empty. Fetch jobs on Pipeline and click Seed Demo (mock_001) to test.
            </div>
          ) : (
            <div className="divide-y divide-neutral-200">
              {apps.map((app) => {
                const job = jobsById[app.job_id];
                const active = app.job_id === selectedJobId;
                return (
                  <button
                    key={app.id}
                    type="button"
                    onClick={() => {
                      setSelectedJobId(app.job_id);
                      setLastSubmit(null);
                    }}
                    className={`w-full px-4 py-3 text-left transition-colors ${
                      active ? "bg-neutral-100" : "hover:bg-neutral-50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium text-neutral-900">
                          {job?.title ?? app.job_id}
                        </div>
                        <div className="truncate text-xs text-neutral-500">
                          {job?.company ?? "Unknown"} / {job?.apply_type ?? "unknown"}
                        </div>
                      </div>
                      <StatusBadge status={app.status} />
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-neutral-200 bg-white lg:col-span-8">
          {!selectedApp ? (
            <div className="px-6 py-16 text-center text-sm text-neutral-500">
              Select an application package to review.
            </div>
          ) : (
            <div className="divide-y divide-neutral-200">
              <div className="flex flex-wrap items-start justify-between gap-4 p-5">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-semibold text-neutral-900">
                      {selectedJob?.title ?? selectedApp.job_id}
                    </h2>
                    <StatusBadge status={selectedApp.status} />
                  </div>
                  <div className="mt-1 text-xs text-neutral-500">
                    {selectedJob?.company ?? "-"} / {selectedJob?.location ?? "-"} /{" "}
                    <span className="font-mono">{selectedApp.job_id}</span>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void handleSkip(selectedApp.job_id)}
                    disabled={busy !== null || selectedApp.status === "SUBMITTED"}
                    className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-40"
                  >
                    Skip
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleApprove(selectedApp.job_id)}
                    disabled={
                      busy !== null ||
                      selectedApp.user_approved ||
                      selectedApp.status === "SUBMITTED"
                    }
                    className="rounded-md border border-teal-300 bg-teal-50 px-3 py-1.5 text-sm font-medium text-teal-900 hover:bg-teal-100 disabled:opacity-40"
                  >
                    {selectedApp.user_approved ? "Approved" : "Approve"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSubmit(selectedApp.job_id)}
                    disabled={
                      busy !== null ||
                      !selectedApp.user_approved ||
                      selectedApp.status === "SUBMITTED"
                    }
                    className="rounded-md bg-neutral-900 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-neutral-800 disabled:opacity-40"
                  >
                    {busy === "submit" ? "Submitting..." : "Submit Application"}
                  </button>
                </div>
              </div>

              <div className="px-5 py-3 text-xs">
                {selectedApp.status === "SUBMITTED" ? (
                  <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-emerald-900">
                    Submitted: {selectedApp.submission_result ?? "Completed."}
                  </div>
                ) : selectedApp.user_approved ? (
                  <div className="rounded border border-teal-200 bg-teal-50 px-3 py-2 text-teal-900">
                    Approval confirmed. Ready to launch Playwright or generate the email draft.
                  </div>
                ) : (
                  <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
                    Human approval required: click Approve after verifying the text below to unlock submission.
                  </div>
                )}
              </div>

              <div className="space-y-5 p-5 text-sm">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
                    Tailored Summary
                  </h3>
                  <p className="mt-1.5 leading-relaxed text-neutral-800">
                    {selectedApp.tailored_summary ?? "No summary drafted."}
                  </p>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
                    Tailored Resume Bullets
                  </h3>
                  {selectedApp.tailored_bullets.length === 0 ? (
                    <p className="mt-1.5 text-neutral-500">No bullets attached.</p>
                  ) : (
                    <ul className="mt-1.5 list-disc space-y-1 pl-5 text-neutral-800">
                      {selectedApp.tailored_bullets.map((b) => (
                        <li key={b}>{b}</li>
                      ))}
                    </ul>
                  )}
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
                    Cover Note
                  </h3>
                  <div className="mt-1.5 whitespace-pre-wrap rounded-md border border-neutral-200 bg-neutral-50 p-3 text-sm leading-relaxed text-neutral-800">
                    {selectedApp.cover_note ?? "No cover note drafted."}
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
                    Screening Answers
                  </h3>
                  {Object.keys(selectedApp.answers).length === 0 ? (
                    <p className="mt-1.5 text-neutral-500">No pre-filled answers.</p>
                  ) : (
                    <div className="mt-1.5 divide-y divide-neutral-200 rounded-md border border-neutral-200">
                      {Object.entries(selectedApp.answers).map(([q, a]) => (
                        <div key={q} className="px-3 py-2">
                          <div className="text-xs font-medium text-neutral-600">{q}</div>
                          <div className="mt-0.5 text-sm text-neutral-900">{a}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="grid gap-3 border-t border-neutral-200 pt-4 text-xs sm:grid-cols-2">
                  <div>
                    <span className="text-neutral-500">Tailored PDF:</span>{" "}
                    <span className="font-mono text-neutral-800">
                      {selectedApp.tailored_resume_path ?? "-"}
                    </span>
                  </div>
                  <div>
                    <span className="text-neutral-500">Screenshot:</span>{" "}
                    <span className="font-mono text-neutral-800">
                      {lastSubmit?.screenshot_path ?? selectedApp.screenshot_path ?? "-"}
                    </span>
                  </div>
                  {lastSubmit?.draft_path && (
                    <div className="sm:col-span-2">
                      <span className="text-neutral-500">Email draft:</span>{" "}
                      <span className="font-mono text-neutral-800">{lastSubmit.draft_path}</span>
                    </div>
                  )}
                </div>

                {lastSubmit && lastSubmit.callback_warnings.length > 0 && (
                  <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <div className="font-semibold">Callback warnings</div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {lastSubmit.callback_warnings.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function QueuePage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-neutral-500">Loading queue...</div>}>
      <QueueContent />
    </Suspense>
  );
}
