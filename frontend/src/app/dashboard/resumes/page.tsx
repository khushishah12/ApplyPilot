"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";
import type { ExtractedJsonShape, ResumeItem, ResumePortfolio } from "@/lib/types";

function formatBytes(bytes: number | null): string {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ResumesPage() {
  const [portfolio, setPortfolio] = useState<ResumePortfolio | null>(null);
  const [loading, setLoading] = useState(true);
  const [busySlot, setBusySlot] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Per-slot title draft
  const [slotTitles, setSlotTitles] = useState<Record<number, string>>({
    1: "",
    2: "",
    3: "",
  });

  // Review drawer state for extracted resume intelligence
  const [reviewResume, setReviewResume] = useState<ResumeItem | null>(null);
  const [draftExtracted, setDraftExtracted] = useState<ExtractedJsonShape>({});
  const [newSkillDraft, setNewSkillDraft] = useState("");
  const [confirming, setConfirming] = useState(false);

  const loadResumes = useCallback(async () => {
    try {
      const data = await api.listResumes();
      setPortfolio(data);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to load resumes."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadResumes();
  }, [loadResumes]);

  function openReview(resume: ResumeItem) {
    setReviewResume(resume);
    setDraftExtracted(
      JSON.parse(JSON.stringify(resume.extracted_data?.extracted_json || {}))
    );
  }

  async function handleUploadToSlot(slotNumber: number, file: File | undefined) {
    if (!file) return;
    setError(null);
    setSuccess(null);
    setBusySlot(slotNumber);
    try {
      const uploaded = await api.uploadResume({
        file,
        title: slotTitles[slotNumber]?.trim() || undefined,
        slotNumber,
      });
      await loadResumes();
      setSuccess(
        `Uploaded "${uploaded.file_name}" to Slot ${slotNumber} and extracted skills/sections for review.`
      );
      openReview(uploaded);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Resume upload failed.");
    } finally {
      setBusySlot(null);
    }
  }

  async function handleReplaceResume(resume: ResumeItem, file: File | undefined) {
    if (!file) return;
    setError(null);
    setSuccess(null);
    setBusySlot(resume.slot_number);
    try {
      const replaced = await api.replaceResume(resume.id, {
        file,
        title: slotTitles[resume.slot_number]?.trim() || resume.title,
      });
      await loadResumes();
      setSuccess(
        `Replaced Slot ${resume.slot_number} with version v${replaced.current_version}.`
      );
      openReview(replaced);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Resume replacement failed.");
    } finally {
      setBusySlot(null);
    }
  }

  async function handleSetPrimary(resume: ResumeItem) {
    setError(null);
    setSuccess(null);
    try {
      await api.updateResumeMetadata(resume.id, { is_primary: true });
      await loadResumes();
      setSuccess(`"${resume.title}" is now your primary resume.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to update primary resume.");
    }
  }

  async function handleDelete(resume: ResumeItem) {
    setError(null);
    setSuccess(null);
    setBusySlot(resume.slot_number);
    try {
      await api.deleteResume(resume.id);
      if (reviewResume?.id === resume.id) {
        setReviewResume(null);
      }
      await loadResumes();
      setSuccess(`Removed resume from Slot ${resume.slot_number}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to delete resume.");
    } finally {
      setBusySlot(null);
    }
  }

  async function handleDownload(resume: ResumeItem) {
    setError(null);
    try {
      const res = await api.getResumeDownloadUrl(resume.id);
      window.open(res.download_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to get download link."
      );
    }
  }

  function removeDraftSkill(normName: string) {
    setDraftExtracted((prev) => ({
      ...prev,
      skills: (prev.skills || []).filter((s) => s.normalized_name !== normName),
    }));
  }

  function addDraftSkill() {
    const cleaned = newSkillDraft.trim();
    if (!cleaned) return;
    setDraftExtracted((prev) => ({
      ...prev,
      skills: [
        ...(prev.skills || []),
        { name: cleaned, normalized_name: cleaned, category: "skill" },
      ],
    }));
    setNewSkillDraft("");
  }

  function removeDraftArrayItem(
    key: "education" | "projects" | "experience" | "certifications" | "achievements",
    index: number
  ) {
    setDraftExtracted((prev) => ({
      ...prev,
      [key]: (prev[key] || []).filter((_, idx) => idx !== index),
    }));
  }

  async function handleConfirmImport(markVerified: boolean) {
    if (!reviewResume) return;
    setConfirming(true);
    setError(null);
    setSuccess(null);

    try {
      // Save user's review edits first
      await api.updateExtractedResume(reviewResume.id, {
        extracted_json: draftExtracted,
        review_status: markVerified ? "verified" : "reviewed",
      });

      const result = await api.confirmExtractedResume(reviewResume.id, {
        skills: (draftExtracted.skills || []).map((s) => ({
          name: s.normalized_name || s.name,
          category: s.category,
        })),
        education: (draftExtracted.education || []).map((e) => ({
          institution: e.institution,
          degree: e.degree || null,
          branch: e.branch || null,
          start_year: e.start_year ?? null,
          graduation_year: e.graduation_year ?? null,
          cgpa: e.cgpa ?? null,
          grade_scale: e.grade_scale || null,
          description: e.description || null,
        })),
        projects: (draftExtracted.projects || []).map((p) => ({
          title: p.title,
          description: p.description || null,
          tech_stack: p.tech_stack || [],
          project_url: p.project_url || null,
          repo_url: p.repo_url || null,
          highlights: p.highlights || [],
        })),
        experience: (draftExtracted.experience || []).map((x) => ({
          company: x.company,
          title: x.title,
          experience_type: x.experience_type || (x.is_internship ? "internship" : "full_time"),
          is_internship: Boolean(x.is_internship),
          start_date: x.start_date || null,
          end_date: x.end_date || null,
          is_current: Boolean(x.is_current),
          description: x.description || null,
          achievements: x.achievements || [],
        })),
        certifications: (draftExtracted.certifications || []).map((c) => ({
          name: c.name,
          issuer: c.issuer || null,
          issue_date: c.issue_date || null,
          credential_url: c.credential_url || null,
        })),
        achievements: draftExtracted.achievements || [],
        mark_verified: markVerified,
      });

      await loadResumes();
      setReviewResume(null);
      setSuccess(
        `Imported ${result.skills_imported} skills, ${result.education_imported} education, ${result.experience_imported} experience, ${result.projects_imported} projects, and ${result.certifications_imported} certifications (${markVerified ? "verified" : "draft pending verification"}).`
      );
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to import extracted data."
      );
    } finally {
      setConfirming(false);
    }
  }

  if (loading) {
    return (
      <div className="py-12 text-center text-sm text-muted-foreground">
        Loading 3-slot resume portfolio...
      </div>
    );
  }

  const slotMap = new Map<number, ResumeItem>();
  for (const r of portfolio?.resumes || []) {
    slotMap.set(r.slot_number, r);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Resume Intelligence (3-Slot Portfolio)
          </h1>
          <p className="text-sm text-muted-foreground">
            Maintain exactly three active resumes (PDF or DOCX, max 10 MB) in
            Cloudflare R2 with spaCy extraction and human verification.
          </p>
        </div>
        <Badge variant={portfolio?.is_complete ? "success" : "warning"}>
          {portfolio?.active_count ?? 0} / 3 Active Resumes
        </Badge>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert variant="success">
          <CheckCircle2 className="h-4 w-4" />
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      {/* 3 Active Resume Slots */}
      <div className="grid gap-5 lg:grid-cols-3">
        {[1, 2, 3].map((slot) => {
          const resume = slotMap.get(slot);
          const isBusy = busySlot === slot;

          return (
            <Card key={slot} className="flex flex-col justify-between">
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="outline">Slot {slot}</Badge>
                  {resume ? (
                    <div className="flex items-center gap-1.5">
                      {resume.is_primary && (
                        <Badge variant="default" className="gap-1">
                          <Star className="h-3 w-3" />
                          Primary
                        </Badge>
                      )}
                      <Badge
                        variant={
                          resume.extracted_data?.review_status === "verified"
                            ? "success"
                            : "secondary"
                        }
                      >
                        v{resume.current_version}
                      </Badge>
                    </div>
                  ) : (
                    <Badge variant="warning">Empty Slot</Badge>
                  )}
                </div>

                <CardTitle className="pt-2 text-base">
                  {resume ? resume.title : `Upload Resume #${slot}`}
                </CardTitle>
                <CardDescription>
                  {resume
                    ? `${resume.file_name} • ${formatBytes(resume.file_size_bytes)}`
                    : "PDF or DOCX up to 10 MB"}
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-4">
                {resume ? (
                  <>
                    <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600 space-y-1">
                      <p>
                        <span className="font-medium text-slate-800">Parse:</span>{" "}
                        {resume.parse_status} (
                        {resume.extracted_data?.parser_engine || "pymupdf+spacy"})
                      </p>
                      <p>
                        <span className="font-medium text-slate-800">Review:</span>{" "}
                        {resume.extracted_data?.review_status || "pending_review"}
                      </p>
                      <p className="truncate" title={resume.r2_object_key || ""}>
                        <span className="font-medium text-slate-800">R2 Key:</span>{" "}
                        {resume.r2_object_key}
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="default"
                        onClick={() => openReview(resume)}
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Review Parsed
                      </Button>

                      {!resume.is_primary && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void handleSetPrimary(resume)}
                        >
                          <Star className="h-3.5 w-3.5" />
                          Make Primary
                        </Button>
                      )}

                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void handleDownload(resume)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </Button>

                      <label className="inline-flex cursor-pointer items-center">
                        <input
                          type="file"
                          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                          className="hidden"
                          disabled={isBusy}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            void handleReplaceResume(resume, f);
                            e.currentTarget.value = "";
                          }}
                        />
                        <span className="inline-flex h-8 items-center gap-1.5 rounded-md border border-input bg-background px-3 text-xs font-medium shadow-sm hover:bg-accent">
                          <RefreshCw className="h-3.5 w-3.5" />
                          {isBusy ? "Uploading..." : "Replace"}
                        </span>
                      </label>

                      <Button
                        size="sm"
                        variant="destructive"
                        disabled={isBusy}
                        onClick={() => void handleDelete(resume)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </Button>
                    </div>
                  </>
                ) : (
                  <div className="space-y-3">
                    <div className="space-y-1.5">
                      <Label htmlFor={`slot-title-${slot}`}>
                        Resume Label (optional)
                      </Label>
                      <Input
                        id={`slot-title-${slot}`}
                        placeholder={`e.g., ${
                          slot === 1
                            ? "Backend Engineering"
                            : slot === 2
                            ? "Full-Stack / Product"
                            : "ML / Systems"
                        }`}
                        value={slotTitles[slot] || ""}
                        onChange={(e) =>
                          setSlotTitles((prev) => ({
                            ...prev,
                            [slot]: e.target.value,
                          }))
                        }
                      />
                    </div>

                    <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-6 text-center transition-colors hover:border-primary hover:bg-primary/5">
                      <UploadCloud className="h-7 w-7 text-primary" />
                      <span className="mt-2 text-sm font-medium text-slate-800">
                        {isBusy
                          ? "Uploading & parsing..."
                          : "Choose PDF or DOCX"}
                      </span>
                      <span className="mt-1 text-xs text-muted-foreground">
                        Stored in Cloudflare R2 • Parsed via PyMuPDF / spaCy
                      </span>
                      <input
                        type="file"
                        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                        className="hidden"
                        disabled={isBusy}
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          void handleUploadToSlot(slot, f);
                          e.currentTarget.value = "";
                        }}
                      />
                    </label>
                  </div>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Extracted Data Review & Confirmation Panel */}
      {reviewResume && (
        <Card className="border-primary/40 shadow-md">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-lg">
                  <FileText className="h-5 w-5 text-primary" />
                  Review Extracted Data — {reviewResume.title}
                </CardTitle>
                <CardDescription>
                  Extracted details are never assumed accurate. Remove incorrect
                  items, add missing skills, and import to your profile.
                </CardDescription>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setReviewResume(null)}
                aria-label="Close review"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </CardHeader>

          <CardContent className="space-y-6">
            {/* Normalized Skills */}
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Extracted & Normalized Skills ({draftExtracted.skills?.length || 0})
              </h3>
              <div className="flex gap-2">
                <Input
                  placeholder="Add missing skill..."
                  value={newSkillDraft}
                  onChange={(e) => setNewSkillDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      addDraftSkill();
                    }
                  }}
                />
                <Button type="button" variant="secondary" onClick={addDraftSkill}>
                  Add skill
                </Button>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {(draftExtracted.skills || []).map((skill) => (
                  <Badge
                    key={skill.normalized_name}
                    variant="secondary"
                    className="gap-1.5 px-2.5 py-1"
                  >
                    {skill.normalized_name}
                    <span className="text-[10px] text-muted-foreground">
                      ({skill.category})
                    </span>
                    <button
                      type="button"
                      onClick={() => removeDraftSkill(skill.normalized_name)}
                      className="hover:text-destructive"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </Badge>
                ))}
              </div>
            </div>

            {/* Education */}
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Education ({draftExtracted.education?.length || 0})
              </h3>
              {(draftExtracted.education || []).length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No education entries detected. You can add them manually in
                  Profile & Verify.
                </p>
              ) : (
                <div className="space-y-2">
                  {(draftExtracted.education || []).map((edu, idx) => (
                    <div
                      key={`${edu.institution}-${idx}`}
                      className="flex items-start justify-between gap-3 rounded-lg border p-3 text-sm"
                    >
                      <div>
                        <p className="font-medium">{edu.institution}</p>
                        <p className="text-xs text-muted-foreground">
                          {[edu.degree, edu.branch, edu.graduation_year]
                            .filter(Boolean)
                            .join(" • ") || "Parsed degree details"}
                          {edu.cgpa != null ? ` • CGPA ${edu.cgpa}` : ""}
                        </p>
                      </div>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => removeDraftArrayItem("education", idx)}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Experience & Internships */}
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Experience & Internships ({draftExtracted.experience?.length || 0})
              </h3>
              {(draftExtracted.experience || []).map((exp, idx) => (
                <div
                  key={`${exp.company}-${idx}`}
                  className="flex items-start justify-between gap-3 rounded-lg border p-3 text-sm"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-medium">
                        {exp.title} — {exp.company}
                      </p>
                      {exp.is_internship && (
                        <Badge variant="secondary">Internship</Badge>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {[exp.start_date, exp.end_date].filter(Boolean).join(" – ")}
                    </p>
                    {exp.description && (
                      <p className="mt-1 text-xs text-slate-600">{exp.description}</p>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => removeDraftArrayItem("experience", idx)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>

            {/* Projects */}
            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Projects ({draftExtracted.projects?.length || 0})
              </h3>
              {(draftExtracted.projects || []).map((proj, idx) => (
                <div
                  key={`${proj.title}-${idx}`}
                  className="flex items-start justify-between gap-3 rounded-lg border p-3 text-sm"
                >
                  <div>
                    <p className="font-medium">{proj.title}</p>
                    {proj.description && (
                      <p className="text-xs text-slate-600">{proj.description}</p>
                    )}
                    {proj.tech_stack && proj.tech_stack.length > 0 && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        Tech: {proj.tech_stack.join(", ")}
                      </p>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => removeDraftArrayItem("projects", idx)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>

            {/* Certifications & Achievements */}
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Certifications ({draftExtracted.certifications?.length || 0})
                </h3>
                {(draftExtracted.certifications || []).map((cert, idx) => (
                  <div
                    key={`${cert.name}-${idx}`}
                    className="flex items-center justify-between rounded-lg border p-2.5 text-xs"
                  >
                    <span>
                      {cert.name}
                      {cert.issuer ? ` (${cert.issuer})` : ""}
                    </span>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => removeDraftArrayItem("certifications", idx)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Achievements ({draftExtracted.achievements?.length || 0})
                </h3>
                {(draftExtracted.achievements || []).map((ach, idx) => (
                  <div
                    key={`${ach}-${idx}`}
                    className="flex items-center justify-between rounded-lg border p-2.5 text-xs"
                  >
                    <span>{ach}</span>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => removeDraftArrayItem("achievements", idx)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap justify-end gap-3 border-t pt-4">
              <Button
                variant="outline"
                disabled={confirming}
                onClick={() => void handleConfirmImport(false)}
              >
                Import as Unverified Draft
              </Button>
              <Button
                disabled={confirming}
                onClick={() => void handleConfirmImport(true)}
              >
                <ShieldCheck className="h-4 w-4" />
                {confirming ? "Importing..." : "Confirm & Mark Verified"}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
