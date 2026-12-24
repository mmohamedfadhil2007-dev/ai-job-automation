"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, getAiHealth, getBackendHealth } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Pipeline" },
  { href: "/queue", label: "Review Queue" },
  { href: "/profile", label: "Profile" },
  { href: "/logs", label: "Agent Logs" },
];

export function Sidebar() {
  const pathname = usePathname();
  const [apiState, setApiState] = useState<"checking" | "online" | "offline">("checking");
  const [aiState, setAiState] = useState<"checking" | "ok" | "degraded" | "missing">("checking");

  const checkHealth = useCallback(async () => {
    setApiState("checking");
    setAiState("checking");
    try {
      await getBackendHealth();
      setApiState("online");
    } catch {
      setApiState("offline");
      setAiState("missing");
      return;
    }

    try {
      const res = await getAiHealth();
      setAiState(res.status === "ok" ? "ok" : "degraded");
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setAiState("missing");
      } else {
        setAiState("degraded");
      }
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  const dot = (state: string) => {
    if (state === "online" || state === "ok") return "bg-emerald-500";
    if (state === "degraded") return "bg-amber-500";
    if (state === "checking") return "bg-neutral-300";
    return "bg-red-500";
  };

  return (
    <aside className="flex w-full shrink-0 flex-col border-b border-neutral-200 bg-white md:min-h-screen md:w-56 md:border-b-0 md:border-r">
      <div className="border-b border-neutral-200 px-4 py-4">
        <div className="text-sm font-semibold tracking-tight text-neutral-900">
          Job Automation
        </div>
        <div className="mt-0.5 font-mono text-[11px] text-neutral-500">
          local console / port 8000
        </div>
      </div>

      <nav className="flex flex-1 gap-1 overflow-x-auto p-2 md:flex-col">
        {NAV_ITEMS.map((item) => {
          const active =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`whitespace-nowrap rounded-md px-3 py-2 text-sm transition-colors ${
                active
                  ? "bg-neutral-900 font-medium text-white"
                  : "text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="hidden border-t border-neutral-200 p-4 pb-16 text-xs text-neutral-600 md:block">
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span>Backend API</span>
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px]">
              <span className={`h-2 w-2 rounded-full ${dot(apiState)}`} />
              {apiState}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Agents 2 & 3</span>
            <span className="inline-flex items-center gap-1.5 font-mono text-[11px]">
              <span className={`h-2 w-2 rounded-full ${dot(aiState)}`} />
              {aiState === "missing" ? "unmerged" : aiState}
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void checkHealth()}
          className="mt-3 w-full rounded border border-neutral-200 bg-neutral-50 px-2 py-1 text-[11px] font-medium text-neutral-700 hover:bg-neutral-100"
        >
          Recheck services
        </button>
      </div>
    </aside>
  );
}
