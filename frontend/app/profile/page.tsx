"use client";

import { useEffect, useState } from "react";
import { getProfile, saveProfile } from "@/lib/api";
import type { WorkMode } from "@/lib/types";

interface AnswerPair {
  key: string;
  value: string;
}

const DEMO_PROFILE = {
  full_name: "Alex Demo",
  email: "alex.demo@example.com",
  phone: "+91-90000-00000",
  location: "Remote",
  target_role: "Python Backend Developer",
  preferred_locations: "Remote, Bengaluru, Chennai",
  work_mode: "any" as WorkMode,
  years_experience: "1.0",
  skills: "Python, FastAPI, SQL, PostgreSQL, Docker, Git, REST APIs",
  resume_text:
    "Alex Demo - Python Backend Developer\nSkills: Python, FastAPI, SQL, PostgreSQL, Docker, Git, REST APIs\nExperience:\n- Built REST APIs with FastAPI and PostgreSQL handling structured JSON workflows.\n- Containerized backend services using Docker and automated endpoint checks with pytest.",
  answers: [
    { key: "notice_period", value: "Immediate" },
    { key: "expected_ctc", value: "Negotiable" },
    { key: "work_authorization", value: "Authorized to work in India" },
  ],
};

export default function ProfilePage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [preferredLocations, setPreferredLocations] = useState("");
  const [workMode, setWorkMode] = useState<WorkMode>("any");
  const [yearsExperience, setYearsExperience] = useState("0");
  const [skillsText, setSkillsText] = useState("");
  const [resumeText, setResumeText] = useState("");
  const [answers, setAnswers] = useState<AnswerPair[]>([
    { key: "notice_period", value: "" },
    { key: "expected_ctc", value: "" },
  ]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [banner, setBanner] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const p = await getProfile();
        if (p) {
          setFullName(p.full_name);
          setEmail(p.email);
          setPhone(p.phone ?? "");
          setLocation(p.location ?? "");
          setTargetRole(p.target_role);
          setPreferredLocations(p.preferred_locations.join(", "));
          setWorkMode((p.work_mode ?? "any") as WorkMode);
          setYearsExperience(String(p.years_experience));
          setSkillsText(p.skills.join(", "));
          setResumeText(p.resume_text);
          const pairs = Object.entries(p.default_answers ?? {}).map(([key, value]) => ({
            key,
            value,
          }));
          setAnswers(pairs.length ? pairs : [{ key: "notice_period", value: "" }]);
        }
      } catch (err) {
        setBanner({
          kind: "err",
          text: err instanceof Error ? err.message : "Could not load profile.",
        });
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  const parseCsv = (raw: string) =>
    raw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  const handleLoadDemo = () => {
    setFullName(DEMO_PROFILE.full_name);
    setEmail(DEMO_PROFILE.email);
    setPhone(DEMO_PROFILE.phone);
    setLocation(DEMO_PROFILE.location);
    setTargetRole(DEMO_PROFILE.target_role);
    setPreferredLocations(DEMO_PROFILE.preferred_locations);
    setWorkMode(DEMO_PROFILE.work_mode);
    setYearsExperience(DEMO_PROFILE.years_experience);
    setSkillsText(DEMO_PROFILE.skills);
    setResumeText(DEMO_PROFILE.resume_text);
    setAnswers(DEMO_PROFILE.answers);
    setBanner(null);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setBanner(null);

    const defaultAnswers: Record<string, string> = {};
    for (const row of answers) {
      if (row.key.trim() && row.value.trim()) {
        defaultAnswers[row.key.trim()] = row.value.trim();
      }
    }

    try {
      const saved = await saveProfile({
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim() || null,
        location: location.trim() || null,
        target_role: targetRole.trim(),
        preferred_locations: parseCsv(preferredLocations),
        work_mode: workMode,
        years_experience: Number(yearsExperience) || 0,
        skills: parseCsv(skillsText),
        resume_text: resumeText,
        default_answers: defaultAnswers,
      });
      setBanner({
        kind: "ok",
        text: `Saved profile for ${saved.full_name} (${new Date(saved.updated_at).toLocaleTimeString()}).`,
      });
    } catch (err) {
      setBanner({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to save profile.",
      });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="p-6 text-sm text-neutral-500">Loading profile...</div>;
  }

  const skillPills = parseCsv(skillsText);

  return (
    <form onSubmit={(e) => void handleSave(e)} className="mx-auto max-w-4xl space-y-5 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-neutral-900">
            Candidate Profile
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Source of truth used by Agent 2 matching, Agent 3 tailoring, and Agent 4 form fills.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleLoadDemo}
            className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100"
          >
            Fill Demo Values
          </button>
          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-neutral-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-neutral-800 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </div>

      {banner && (
        <div
          className={`rounded-md border px-3.5 py-2.5 text-sm ${
            banner.kind === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-red-200 bg-red-50 text-red-900"
          }`}
        >
          {banner.text}
        </div>
      )}

      <section className="grid gap-4 rounded-lg border border-neutral-200 bg-white p-5 sm:grid-cols-2">
        <div>
          <label className="block text-xs font-medium text-neutral-600">Full Name</label>
          <input
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-neutral-600">Email</label>
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-neutral-600">Phone</label>
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-neutral-600">Current Location</label>
          <input
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-neutral-600">Target Role</label>
          <input
            required
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-neutral-600">Work Mode</label>
            <select
              value={workMode}
              onChange={(e) => setWorkMode(e.target.value as WorkMode)}
              className="mt-1 w-full rounded-md border border-neutral-300 bg-white px-2.5 py-1.5 text-sm"
            >
              <option value="any">Any</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-neutral-600">Years Exp</label>
            <input
              type="number"
              step="0.5"
              min="0"
              value={yearsExperience}
              onChange={(e) => setYearsExperience(e.target.value)}
              className="mt-1 w-full rounded-md border border-neutral-300 px-2.5 py-1.5 font-mono text-sm"
            />
          </div>
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-neutral-600">
            Preferred Locations (comma-separated)
          </label>
          <input
            value={preferredLocations}
            onChange={(e) => setPreferredLocations(e.target.value)}
            placeholder="Remote, Bengaluru, Chennai"
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-neutral-600">
            Skills (comma-separated)
          </label>
          <input
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
            placeholder="Python, FastAPI, SQL, PostgreSQL, Docker"
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
          />
          {skillPills.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {skillPills.map((sk) => (
                <span
                  key={sk}
                  className="rounded border border-neutral-200 bg-neutral-100 px-2 py-0.5 text-xs text-neutral-700"
                >
                  {sk}
                </span>
              ))}
            </div>
          )}
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-neutral-600">Resume Text</label>
          <textarea
            rows={7}
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            className="mt-1 w-full rounded-md border border-neutral-300 px-3 py-2 font-mono text-xs leading-relaxed"
          />
        </div>
      </section>

      <section className="rounded-lg border border-neutral-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-neutral-900">Default Answers</h2>
            <p className="text-xs text-neutral-500">
              Checked before calling Ollama for screening questions.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setAnswers((prev) => [...prev, { key: "", value: "" }])}
            className="rounded border border-neutral-300 bg-white px-2.5 py-1 text-xs font-medium text-neutral-700 hover:bg-neutral-100"
          >
            Add row
          </button>
        </div>

        <div className="mt-3 space-y-2">
          {answers.map((row, idx) => (
            <div key={idx} className="grid grid-cols-12 gap-2">
              <input
                value={row.key}
                onChange={(e) =>
                  setAnswers((prev) =>
                    prev.map((item, i) => (i === idx ? { ...item, key: e.target.value } : item))
                  )
                }
                placeholder="notice_period"
                className="col-span-4 rounded-md border border-neutral-300 px-2.5 py-1.5 font-mono text-xs"
              />
              <input
                value={row.value}
                onChange={(e) =>
                  setAnswers((prev) =>
                    prev.map((item, i) => (i === idx ? { ...item, value: e.target.value } : item))
                  )
                }
                placeholder="Immediate"
                className="col-span-7 rounded-md border border-neutral-300 px-2.5 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={() => setAnswers((prev) => prev.filter((_, i) => i !== idx))}
                className="col-span-1 rounded-md border border-neutral-200 text-xs text-neutral-500 hover:bg-neutral-100 hover:text-neutral-900"
              >
                x
              </button>
            </div>
          ))}
        </div>
      </section>
    </form>
  );
}
