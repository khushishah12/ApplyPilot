"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Bookmark,
  Bot,
  Building2,
  Calendar,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  MapPin,
  Plus,
  Radar,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, ApiError } from "@/lib/api";
import type {
  DiscoveredJob,
  JobListResponse,
  JobRecommendationResponse,
  JobScanRunItem,
  JobSourceItem,
  RankThreeResumesResponse,
  StructuredJobData,
} from "@/lib/types";

function formatDate(iso: string | null): string {
  if (!iso) return "Recent";
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

function statusBadgeVariant(
  status: DiscoveredJob["status"]
): "default" | "success" | "secondary" | "warning" | "destructive" {
  switch (status) {
    case "DISCOVERED":
      return "default";
    case "ACTIVE":
      return "success";
    case "UPDATED":
      return "warning";
    case "EXPIRED":
    case "CLOSED":
    case "REMOVED":
      return "destructive";
    default:
      return "secondary";
  }
}

export default function JobDiscoveryPage() {
  const [feedMode, setFeedMode] = useState<"personalized" | "all" | "saved" | "sources">("personalized");
  const [jobsData, setJobsData] = useState<JobListResponse | null>(null);
  const [sources, setSources] = useState<JobSourceItem[]>([]);
  const [scans, setScans] = useState<JobScanRunItem[]>([]);
  const [selectedJob, setSelectedJob] = useState<DiscoveredJob | null>(null);
  const [structuredJob, setStructuredJob] = useState<StructuredJobData | null>(null);
  const [loadingStructured, setLoadingStructured] = useState(false);
  const [resumeRankings, setResumeRankings] = useState<RankThreeResumesResponse | null>(null);
  const [rankingResumes, setRankingResumes] = useState(false);
  const [recommendation, setRecommendation] = useState<JobRecommendationResponse | null>(null);
  const [recommending, setRecommending] = useState(false);
  const [feedbackResumeId, setFeedbackResumeId] = useState<string>("");
  const [feedbackComment, setFeedbackComment] = useState<string>("");
  const [feedbackSavedMsg, setFeedbackSavedMsg] = useState<string | null>(null);
  const [preparingApp, setPreparingApp] = useState(false);

  // Filters & sorting
  const [search, setSearch] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [employmentType, setEmploymentType] = useState("");
  const [roleCategory, setRoleCategory] = useState("");
  const [sourcePlatform, setSourcePlatform] = useState("");
  const [sortBy, setSortBy] = useState("posting_date");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // New source registration state
  const [srcName, setSrcName] = useState("");
  const [srcPlatform, setSrcPlatform] = useState("greenhouse");
  const [srcBoardId, setSrcBoardId] = useState("");
  const [srcUrl, setSrcUrl] = useState("");
  const [srcFreq, setSrcFreq] = useState("1440");

  const loadJobs = useCallback(async () => {
    if (feedMode === "sources") return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listJobs({
        search: search.trim() || undefined,
        location: locationFilter.trim() || undefined,
        work_mode: workMode || undefined,
        employment_type: employmentType || undefined,
        role_category: roleCategory || undefined,
        source_platform: sourcePlatform || undefined,
        personalized: feedMode === "personalized" ? true : undefined,
        saved_only: feedMode === "saved" ? true : undefined,
        sort_by: sortBy,
        sort_dir: sortBy === "company_name" ? "asc" : "desc",
        page,
        page_size: 10,
      });
      setJobsData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load discovered jobs.");
    } finally {
      setLoading(false);
    }
  }, [
    feedMode,
    search,
    locationFilter,
    workMode,
    employmentType,
    roleCategory,
    sourcePlatform,
    sortBy,
    page,
  ]);

  const loadSourcesAndScans = useCallback(async () => {
    try {
      const [srcRes, scanRes] = await Promise.all([
        api.listJobSources(),
        api.listJobScans(20),
      ]);
      setSources(srcRes);
      setScans(scanRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load discovery sources.");
    }
  }, []);

  useEffect(() => {
    if (feedMode === "sources") {
      setLoading(false);
      void loadSourcesAndScans();
    } else {
      void loadJobs();
    }
  }, [feedMode, loadJobs, loadSourcesAndScans]);

  useEffect(() => {
    setResumeRankings(null);
    setRecommendation(null);
    setFeedbackResumeId("");
    setFeedbackComment("");
    setFeedbackSavedMsg(null);
    if (!selectedJob) {
      setStructuredJob(null);
      return;
    }
    let active = true;
    setLoadingStructured(true);
    api
      .getStructuredJob(selectedJob.id)
      .then((res) => {
        if (active) setStructuredJob(res);
      })
      .catch(() => {
        if (active) setStructuredJob(null);
      })
      .finally(() => {
        if (active) setLoadingStructured(false);
      });
    return () => {
      active = false;
    };
  }, [selectedJob]);

  async function handleRankMyResumes(job: DiscoveredJob) {
    setRankingResumes(true);
    setError(null);
    try {
      const res = await api.rankResumesForJob(job.id, true);
      setResumeRankings(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to rank resumes for job.");
    } finally {
      setRankingResumes(false);
    }
  }

  async function handleRecommendResume(job: DiscoveredJob) {
    setRecommending(true);
    setError(null);
    setFeedbackSavedMsg(null);
    try {
      const res = await api.recommendResumeForJob(job.id);
      setRecommendation(res);
      if (res.recommended_resume_id) {
        setFeedbackResumeId(res.recommended_resume_id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to compute ML recommendation.");
    } finally {
      setRecommending(false);
    }
  }

  async function handleSubmitFeedback(job: DiscoveredJob, isUseful: boolean) {
    setError(null);
    try {
      const res = await api.submitRecommendationFeedback(job.id, {
        is_useful: isUseful,
        selected_resume_id: feedbackResumeId || null,
        feedback_comment: feedbackComment.trim() || null,
      });
      setFeedbackSavedMsg(
        `Saved ${res.is_useful ? "positive" : "correction"} feedback (${res.verification_status} for human review).`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to submit feedback.");
    }
  }

  async function handlePrepareApplication(job: DiscoveredJob) {
    setPreparingApp(true);
    setError(null);
    setSuccess(null);
    try {
      const run = await api.prepareApplication({
        discovered_job_id: job.id,
        mode: "assisted",
      });
      setSuccess(
        `Playwright application run prepared (${run.platform_detected} • ${run.status}). Open AI Assistant & Apps to review screenshots and approve submission.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to prepare automated application.");
    } finally {
      setPreparingApp(false);
    }
  }

  async function handleRunAutonomousScan() {
    setScanning(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await api.triggerAutonomousScan();
      setSuccess(
        `Autonomous scan complete across ${result.sources_scanned} source(s): ${result.jobs_created} new, ${result.jobs_updated} updated, ${result.jobs_deduplicated} deduplicated, ${result.personalized_matches} personalized matches.`
      );
      await Promise.all([loadJobs(), loadSourcesAndScans()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Autonomous scan failed.");
    } finally {
      setScanning(false);
    }
  }

  async function handleToggleSave(job: DiscoveredJob) {
    try {
      const updated = await api.saveJob(job.id);
      setJobsData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((item) => (item.id === job.id ? updated : item)),
            }
          : prev
      );
      if (selectedJob?.id === job.id) setSelectedJob(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to save job.");
    }
  }

  async function handleDismiss(job: DiscoveredJob) {
    try {
      await api.dismissJob(job.id);
      if (selectedJob?.id === job.id) setSelectedJob(null);
      await loadJobs();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to dismiss job.");
    }
  }

  async function handleAddSource(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    try {
      await api.createJobSource({
        name: srcName.trim(),
        platform: srcPlatform,
        board_identifier: srcBoardId.trim() || null,
        base_url: srcUrl.trim(),
        scan_frequency_minutes: Number.parseInt(srcFreq, 10) || 1440,
      });
      setSrcName("");
      setSrcBoardId("");
      setSrcUrl("");
      setSuccess("Registered new public discovery source.");
      await loadSourcesAndScans();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to register job source.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Autonomous Job Discovery
          </h1>
          <p className="text-sm text-muted-foreground">
            Jobs and internships discovered automatically from permitted boards,
            APIs, and feeds based on your profile — no manual URLs required.
          </p>
        </div>
        <Button onClick={() => void handleRunAutonomousScan()} disabled={scanning}>
          <RefreshCw className={`h-4 w-4 ${scanning ? "animate-spin" : ""}`} />
          {scanning ? "Scanning sources..." : "Run Autonomous Scan"}
        </Button>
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

      <Tabs
        value={feedMode}
        onValueChange={(val) => {
          setFeedMode(val as typeof feedMode);
          setPage(1);
        }}
        className="space-y-5"
      >
        <TabsList className="flex flex-wrap h-auto gap-1">
          <TabsTrigger value="personalized">Personalized For You</TabsTrigger>
          <TabsTrigger value="all">All Active Opportunities</TabsTrigger>
          <TabsTrigger value="saved">Saved</TabsTrigger>
          <TabsTrigger value="sources">Sources & Scan History</TabsTrigger>
        </TabsList>

        {feedMode !== "sources" && (
          <div className="space-y-5">
            {/* Filters & Sorting */}
            <Card>
              <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-6">
                <div className="relative lg:col-span-2">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                  <Input
                    className="pl-9"
                    placeholder="Search title, company, or skill..."
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setPage(1);
                    }}
                  />
                </div>
                <Input
                  placeholder="Location (e.g., Remote, NY)"
                  value={locationFilter}
                  onChange={(e) => {
                    setLocationFilter(e.target.value);
                    setPage(1);
                  }}
                />
                <select
                  value={workMode}
                  onChange={(e) => {
                    setWorkMode(e.target.value);
                    setPage(1);
                  }}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="">All Work Modes</option>
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </select>
                <select
                  value={employmentType}
                  onChange={(e) => {
                    setEmploymentType(e.target.value);
                    setPage(1);
                  }}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="">All Types</option>
                  <option value="internship">Internship</option>
                  <option value="full_time">Full-Time</option>
                  <option value="part_time">Part-Time</option>
                  <option value="contract">Contract</option>
                </select>
                <select
                  value={roleCategory}
                  onChange={(e) => {
                    setRoleCategory(e.target.value);
                    setPage(1);
                  }}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="">All Categories</option>
                  <option value="ai_ml_internship">AI/ML Internships</option>
                  <option value="data_science_internship">Data Science Internships</option>
                  <option value="data_engineering_internship">Data Engineering Internships</option>
                  <option value="software_engineering_internship">Software Engineering Internships</option>
                  <option value="software_engineering">Software Engineering</option>
                  <option value="ai_ml">AI / ML</option>
                </select>
                <select
                  value={sourcePlatform}
                  onChange={(e) => {
                    setSourcePlatform(e.target.value);
                    setPage(1);
                  }}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="">All Platforms</option>
                  <option value="greenhouse">Greenhouse</option>
                  <option value="lever">Lever</option>
                  <option value="remotive">Remotive</option>
                  <option value="arbeitnow">Arbeitnow</option>
                  <option value="rss_feed">RSS Feed</option>
                  <option value="career_page">Career Page</option>
                </select>
                <select
                  value={sortBy}
                  onChange={(e) => {
                    setSortBy(e.target.value);
                    setPage(1);
                  }}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="posting_date">Sort: Posting Date</option>
                  <option value="first_discovered_at">Sort: Recently Discovered</option>
                  <option value="company_name">Sort: Company (A-Z)</option>
                </select>
              </CardContent>
            </Card>

            {/* Job Feed */}
            {loading ? (
              <div className="py-12 text-center text-sm text-muted-foreground">
                Loading discovered opportunities...
              </div>
            ) : !jobsData || jobsData.items.length === 0 ? (
              <Card className="border-dashed">
                <CardContent className="flex flex-col items-center justify-center py-14 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    <Radar className="h-6 w-6" />
                  </div>
                  <h2 className="mt-4 text-base font-semibold text-slate-900">
                    No matching active jobs found yet
                  </h2>
                  <p className="mt-1.5 max-w-md text-sm text-muted-foreground">
                    Click &ldquo;Run Autonomous Scan&rdquo; above to discover
                    opportunities from enabled public boards and feeds, or relax
                    your filters.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-6 lg:grid-cols-3">
                <div className="space-y-4 lg:col-span-2">
                  {jobsData.items.map((job) => (
                    <Card
                      key={job.id}
                      className={`cursor-pointer transition-colors hover:border-primary/50 ${
                        selectedJob?.id === job.id ? "border-primary ring-1 ring-primary" : ""
                      }`}
                      onClick={() => setSelectedJob(job)}
                    >
                      <CardHeader className="pb-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <CardTitle className="text-base">{job.title}</CardTitle>
                            <CardDescription className="mt-1 flex flex-wrap items-center gap-3 text-xs">
                              <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                                <Building2 className="h-3.5 w-3.5" />
                                {job.company_name}
                              </span>
                              {job.location && (
                                <span className="inline-flex items-center gap-1">
                                  <MapPin className="h-3.5 w-3.5" />
                                  {job.location}
                                </span>
                              )}
                              <span className="inline-flex items-center gap-1">
                                <Calendar className="h-3.5 w-3.5" />
                                {formatDate(job.posting_date || job.first_discovered_at)}
                              </span>
                            </CardDescription>
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge variant={statusBadgeVariant(job.status)}>
                              {job.status}
                            </Badge>
                            <Badge variant="outline">{job.primary_source_platform}</Badge>
                          </div>
                        </div>
                      </CardHeader>

                      <CardContent className="space-y-3">
                        {job.discovery_reason && (
                          <p className="inline-flex items-center gap-1.5 rounded-md bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700">
                            <Sparkles className="h-3 w-3" />
                            {job.discovery_reason}
                          </p>
                        )}
                        <p className="line-clamp-2 text-xs text-slate-600">
                          {job.description}
                        </p>
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <div className="flex flex-wrap gap-1.5">
                            <Badge variant="secondary">{job.work_mode}</Badge>
                            <Badge variant="secondary">{job.employment_type}</Badge>
                            {job.required_skills.slice(0, 4).map((sk) => (
                              <Badge key={sk} variant="outline" className="text-[11px]">
                                {sk}
                              </Badge>
                            ))}
                          </div>
                          <div
                            className="flex items-center gap-1.5"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <Button
                              size="sm"
                              variant={job.is_saved ? "default" : "outline"}
                              onClick={() => void handleToggleSave(job)}
                            >
                              <Bookmark className="h-3.5 w-3.5" />
                              {job.is_saved ? "Saved" : "Save"}
                            </Button>
                            <Button size="sm" variant="outline" asChild>
                              <a
                                href={job.direct_apply_url || job.original_job_url}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                Apply
                                <ExternalLink className="h-3.5 w-3.5" />
                              </a>
                            </Button>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}

                  {/* Pagination */}
                  <div className="flex items-center justify-between pt-2 text-sm text-muted-foreground">
                    <span>
                      Showing page {jobsData.page} of {jobsData.total_pages} ({jobsData.total} active jobs)
                    </span>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={page <= 1}
                        onClick={() => setPage((p) => Math.max(1, p - 1))}
                      >
                        <ChevronLeft className="h-4 w-4" />
                        Prev
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={page >= jobsData.total_pages}
                        onClick={() => setPage((p) => p + 1)}
                      >
                        Next
                        <ChevronRight className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                </div>

                {/* Job Detail Drawer / Inspector */}
                <div>
                  {selectedJob ? (
                    <Card className="sticky top-20">
                      <CardHeader>
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <CardTitle className="text-base">{selectedJob.title}</CardTitle>
                            <CardDescription>
                              {selectedJob.company_name} • {selectedJob.primary_source_platform}
                            </CardDescription>
                          </div>
                          <Button
                            size="icon"
                            variant="ghost"
                            onClick={() => setSelectedJob(null)}
                          >
                            <X className="h-4 w-4" />
                          </Button>
                        </div>
                      </CardHeader>
                      <CardContent className="space-y-4 text-xs">
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant={statusBadgeVariant(selectedJob.status)}>
                            {selectedJob.status}
                          </Badge>
                          {selectedJob.internship_duration_months != null && (
                            <Badge variant="outline">
                              {selectedJob.internship_duration_months} mo duration
                            </Badge>
                          )}
                          {selectedJob.graduation_year_max != null && (
                            <Badge variant="outline">
                              Grad {selectedJob.graduation_year_min || ""}–{selectedJob.graduation_year_max}
                            </Badge>
                          )}
                          {selectedJob.compensation_min != null && (
                            <Badge variant="outline">
                              {selectedJob.compensation_currency || "USD"}{" "}
                              {selectedJob.compensation_min.toLocaleString()}
                              {selectedJob.compensation_max
                                ? `–${selectedJob.compensation_max.toLocaleString()}`
                                : "+"}
                            </Badge>
                          )}
                        </div>

                        <div className="max-h-52 overflow-y-auto whitespace-pre-line rounded-lg bg-slate-50 p-3 text-slate-700 leading-relaxed">
                          {structuredJob?.cleaned_description || selectedJob.description}
                        </div>

                        {loadingStructured ? (
                          <p className="text-muted-foreground">Extracting structured NLP fields...</p>
                        ) : structuredJob ? (
                          <div className="space-y-2.5 rounded-lg border bg-white p-3">
                            <div className="flex items-center justify-between">
                              <span className="font-semibold text-slate-800">
                                Structured NLP Intelligence
                              </span>
                              <Badge variant="outline">
                                Conf {Math.round(Number(structuredJob.overall_confidence) * 100)}%
                              </Badge>
                            </div>
                            {structuredJob.requirements && (
                              <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-600">
                                <span>
                                  Degree:{" "}
                                  {structuredJob.requirements.degree_status === "SPECIFIED"
                                    ? structuredJob.requirements.degree_requirements.join(", ")
                                    : "UNKNOWN"}
                                </span>
                                <span>
                                  Grad Year:{" "}
                                  {structuredJob.requirements.graduation_year_status === "SPECIFIED"
                                    ? structuredJob.requirements.graduation_year_min
                                    : "UNKNOWN"}
                                </span>
                                <span>
                                  Min CGPA:{" "}
                                  {structuredJob.requirements.cgpa_status === "SPECIFIED"
                                    ? structuredJob.requirements.min_cgpa
                                    : "UNKNOWN"}
                                </span>
                                <span>
                                  Experience:{" "}
                                  {structuredJob.requirements.experience_status === "SPECIFIED"
                                    ? `${structuredJob.requirements.min_experience_years}+ yrs`
                                    : "UNKNOWN"}
                                </span>
                              </div>
                            )}
                            {structuredJob.skills.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {structuredJob.skills.slice(0, 8).map((sk) => (
                                  <Badge
                                    key={sk.id}
                                    variant={
                                      sk.requirement_type === "required"
                                        ? "default"
                                        : "secondary"
                                    }
                                    className="text-[10px]"
                                  >
                                    {sk.normalized_name} ({sk.requirement_type})
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </div>
                        ) : null}

                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="default"
                            disabled={recommending}
                            onClick={() => void handleRecommendResume(selectedJob)}
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            {recommending ? "Evaluating fit..." : "Recommend Best Resume"}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={rankingResumes}
                            onClick={() => void handleRankMyResumes(selectedJob)}
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            {rankingResumes ? "Scoring 3 resumes..." : "Rank My 3 Resumes"}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={preparingApp}
                            onClick={() => void handlePrepareApplication(selectedJob)}
                          >
                            <Bot className="h-3.5 w-3.5" />
                            {preparingApp ? "Preparing..." : "Prepare Assisted Apply"}
                          </Button>
                          <Button size="sm" variant="outline" asChild>
                            <Link href="/dashboard/applications">Review Queue</Link>
                          </Button>
                          <Button size="sm" variant="outline" className="flex-1" asChild>
                            <a
                              href={selectedJob.direct_apply_url || selectedJob.original_job_url}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              Open Application
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleDismiss(selectedJob)}
                          >
                            Dismiss
                          </Button>
                        </div>

                        {recommendation && (
                          <div className="space-y-3 rounded-lg border bg-white p-3">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-slate-900">
                                ML Suitability & Eligibility Recommendation
                              </span>
                              <div className="flex flex-wrap gap-1.5">
                                <Badge
                                  variant={
                                    recommendation.eligibility_status === "ELIGIBLE"
                                      ? "success"
                                      : recommendation.eligibility_status === "INELIGIBLE"
                                      ? "destructive"
                                      : "warning"
                                  }
                                >
                                  {recommendation.eligibility_status}
                                </Badge>
                                <Badge variant="outline">
                                  {recommendation.suitability_label} (
                                  {Math.round(recommendation.calibrated_probability * 100)}% conf)
                                </Badge>
                              </div>
                            </div>

                            {recommendation.recommendation_status === "INELIGIBLE_ALL" ? (
                              <Alert variant="destructive">
                                <ShieldAlert className="h-4 w-4" />
                                <AlertDescription>{recommendation.explanation_summary}</AlertDescription>
                              </Alert>
                            ) : (
                              <div className="rounded-md bg-emerald-50/70 p-2.5 text-xs text-slate-800">
                                <p className="font-semibold text-emerald-900">
                                  Recommended: Slot {recommendation.recommended_slot_number} —{" "}
                                  {recommendation.recommended_resume_title} ({recommendation.suitability_score_pct}%)
                                </p>
                                <p className="mt-1 text-slate-700">{recommendation.explanation_summary}</p>
                              </div>
                            )}

                            {recommendation.missing_skills.length > 0 && (
                              <div className="space-y-1">
                                <p className="text-[11px] font-medium text-slate-700">Missing Required Skills</p>
                                <div className="flex flex-wrap gap-1">
                                  {recommendation.missing_skills.map((sk) => (
                                    <Badge key={sk} variant="destructive" className="text-[10px]">
                                      {sk}
                                    </Badge>
                                  ))}
                                </div>
                              </div>
                            )}

                            {(recommendation.strengths.length > 0 || recommendation.weaknesses.length > 0) && (
                              <div className="grid gap-2 text-[11px] sm:grid-cols-2">
                                <div className="space-y-1 rounded border p-2">
                                  <p className="font-semibold text-emerald-800">Strengths</p>
                                  {recommendation.strengths.map((s, idx) => (
                                    <p key={idx} className="text-slate-600">
                                      • {s}
                                    </p>
                                  ))}
                                </div>
                                <div className="space-y-1 rounded border p-2">
                                  <p className="font-semibold text-amber-800">Weaknesses / Gaps</p>
                                  {recommendation.weaknesses.length === 0 ? (
                                    <p className="text-slate-500">No major gaps detected.</p>
                                  ) : (
                                    recommendation.weaknesses.map((w, idx) => (
                                      <p key={idx} className="text-slate-600">
                                        • {w}
                                      </p>
                                    ))
                                  )}
                                </div>
                              </div>
                            )}

                            {recommendation.evaluations.length > 0 && (
                              <div className="space-y-1.5">
                                <p className="text-[11px] font-medium text-slate-700">
                                  All Active Resumes ({recommendation.model_version})
                                </p>
                                {recommendation.evaluations.map((ev) => (
                                  <div
                                    key={ev.resume_id}
                                    className="flex flex-wrap items-center justify-between gap-2 rounded border bg-slate-50 px-2.5 py-1.5 text-[11px]"
                                  >
                                    <span>
                                      #{ev.rank} Slot {ev.slot_number}: {ev.resume_title}
                                    </span>
                                    <div className="flex items-center gap-1.5">
                                      <Badge
                                        variant={
                                          ev.eligibility.status === "ELIGIBLE"
                                            ? "success"
                                            : ev.eligibility.status === "INELIGIBLE"
                                            ? "destructive"
                                            : "warning"
                                        }
                                        className="text-[10px]"
                                      >
                                        {ev.eligibility.status}
                                      </Badge>
                                      <Badge variant="secondary" className="text-[10px]">
                                        {ev.effective_label} • {ev.suitability_score_pct}%
                                      </Badge>
                                    </div>
                                  </div>
                                ))}
                              </div>
                            )}

                            <div className="space-y-2 border-t pt-2.5">
                              <p className="text-[11px] font-medium text-slate-700">
                                Recommendation Feedback (stored unverified for offline evaluation)
                              </p>
                              <div className="flex flex-wrap gap-2">
                                {recommendation.evaluations.length > 0 && (
                                  <select
                                    value={feedbackResumeId}
                                    onChange={(e) => setFeedbackResumeId(e.target.value)}
                                    className="h-8 rounded border border-input bg-transparent px-2 text-xs"
                                  >
                                    <option value="">Preferred resume (optional)</option>
                                    {recommendation.evaluations.map((ev) => (
                                      <option key={ev.resume_id} value={ev.resume_id}>
                                        Slot {ev.slot_number}: {ev.resume_title}
                                      </option>
                                    ))}
                                  </select>
                                )}
                                <Input
                                  placeholder="Optional feedback note..."
                                  value={feedbackComment}
                                  onChange={(e) => setFeedbackComment(e.target.value)}
                                  className="h-8 flex-1 text-xs"
                                />
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => void handleSubmitFeedback(selectedJob, true)}
                                >
                                  <ThumbsUp className="h-3.5 w-3.5" />
                                  Useful
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => void handleSubmitFeedback(selectedJob, false)}
                                >
                                  <ThumbsDown className="h-3.5 w-3.5" />
                                  Irrelevant
                                </Button>
                              </div>
                              {feedbackSavedMsg && (
                                <p className="text-[11px] text-emerald-700">{feedbackSavedMsg}</p>
                              )}
                            </div>
                          </div>
                        )}

                        {resumeRankings && (
                          <div className="space-y-2 rounded-lg border bg-slate-50 p-3">
                            <p className="font-semibold text-slate-800">
                              DL Resume Match Ranking ({resumeRankings.active_resumes_evaluated} active)
                            </p>
                            {resumeRankings.rankings.length === 0 ? (
                              <p className="text-muted-foreground">
                                Upload your 3 resumes in Resumes to score fit.
                              </p>
                            ) : (
                              <div className="space-y-1.5">
                                {resumeRankings.rankings.map((item) => (
                                  <div
                                    key={item.resume_id}
                                    className="flex items-center justify-between rounded border bg-white px-2.5 py-1.5"
                                  >
                                    <span>
                                      #{item.rank} Slot {item.slot_number}: {item.title}
                                    </span>
                                    <Badge variant={item.rank === 1 ? "success" : "secondary"}>
                                      {item.final_score_pct}%
                                    </Badge>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  ) : (
                    <Card className="border-dashed">
                      <CardContent className="py-12 text-center text-xs text-muted-foreground">
                        Select any discovered job card to inspect full requirements,
                        eligibility, and direct application links.
                      </CardContent>
                    </Card>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Sources & Scan History Tab */}
        <TabsContent value="sources" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Register Permitted Job Source</CardTitle>
              <CardDescription>
                Add official Greenhouse, Lever, public API, RSS feed, or
                robots.txt-compliant career page sources for scheduled scanning.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleAddSource} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <Input
                  placeholder="Source Name (e.g. Stripe Greenhouse)"
                  value={srcName}
                  onChange={(e) => setSrcName(e.target.value)}
                  required
                />
                <select
                  value={srcPlatform}
                  onChange={(e) => setSrcPlatform(e.target.value)}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="greenhouse">Greenhouse</option>
                  <option value="lever">Lever</option>
                  <option value="public_api">Public JSON API</option>
                  <option value="rss_feed">RSS / Atom Feed</option>
                  <option value="career_page">Official Career Page</option>
                </select>
                <Input
                  placeholder="Board Token / Site (optional)"
                  value={srcBoardId}
                  onChange={(e) => setSrcBoardId(e.target.value)}
                />
                <Input
                  type="url"
                  placeholder="https://boards-api.greenhouse.io/..."
                  value={srcUrl}
                  onChange={(e) => setSrcUrl(e.target.value)}
                  required
                />
                <div className="flex gap-2">
                  <Input
                    type="number"
                    min={15}
                    placeholder="Freq (min)"
                    value={srcFreq}
                    onChange={(e) => setSrcFreq(e.target.value)}
                  />
                  <Button type="submit">
                    <Plus className="h-4 w-4" />
                    Add
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Source Health Monitor ({sources.length})</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {sources.map((src) => (
                  <div
                    key={src.id}
                    className="flex items-start justify-between gap-3 rounded-lg border p-3 text-xs"
                  >
                    <div className="min-w-0 space-y-1">
                      <p className="font-semibold text-slate-900">{src.name}</p>
                      <p className="truncate text-muted-foreground">
                        {src.platform} • {src.base_url}
                      </p>
                      <p className="text-muted-foreground">
                        Every {src.scan_frequency_minutes} min • Last scan:{" "}
                        {src.last_scanned_at ? formatDate(src.last_scanned_at) : "Never"}
                      </p>
                      {src.last_error && (
                        <p className="text-destructive">{src.last_error}</p>
                      )}
                    </div>
                    <Badge
                      variant={
                        src.health_status === "healthy"
                          ? "success"
                          : src.health_status === "degraded"
                          ? "warning"
                          : "destructive"
                      }
                    >
                      {src.health_status}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Recent Scan History</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {scans.map((run) => (
                  <div
                    key={run.id}
                    className="flex items-center justify-between rounded-lg border p-3 text-xs"
                  >
                    <div>
                      <p className="font-medium">
                        {run.trigger_type} scan • {formatDate(run.started_at)}
                      </p>
                      <p className="text-muted-foreground">
                        Fetched {run.jobs_fetched} • +{run.jobs_created} new •{" "}
                        {run.jobs_updated} updated • {run.jobs_deduplicated} deduped
                      </p>
                    </div>
                    <Badge
                      variant={
                        run.status === "completed" || run.status === "skipped_unchanged"
                          ? "success"
                          : run.status === "failed"
                          ? "destructive"
                          : "secondary"
                      }
                    >
                      {run.status}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
