"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  Bell,
  BookOpen,
  Bot,
  Camera,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Database,
  ExternalLink,
  FileCheck2,
  HelpCircle,
  Lock,
  Mail,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  XCircle,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, ApiError, getStoredToken } from "@/lib/api";
import type {
  ApplicationRunItem,
  ApplicationTrackerResponse,
  DiscoveredJob,
  GeneratedAnswerItem,
  GmailStatus,
  KnowledgeBaseStatus,
  MonitoringOverview,
  NotificationLogItem,
} from "@/lib/types";

const PRESET_QUESTIONS = [
  "Describe your relevant experience.",
  "Why are you suitable for this role?",
  "Explain your experience with Python.",
  "Describe a relevant project.",
  "Why are you interested in this company?",
  "Do you require visa sponsorship or have work authorization restrictions?",
];

const LIFECYCLE_STATUSES = [
  "DISCOVERED",
  "ANALYSED",
  "RECOMMENDED",
  "READY",
  "AWAITING_APPROVAL",
  "IN_PROGRESS",
  "APPLIED",
  "FAILED",
  "SUBMISSION_UNKNOWN",
  "ACTION_REQUIRED",
];

function statusBadgeVariant(
  status: string
): "default" | "success" | "secondary" | "warning" | "destructive" {
  switch (status) {
    case "APPROVED":
    case "VERIFIED":
    case "APPLIED":
    case "SENT":
    case "healthy":
      return "success";
    case "REJECTED":
    case "BLOCKED_SAFETY":
    case "FAILED":
    case "VALIDATION_FAILED":
    case "CANCELLED":
    case "error":
      return "destructive";
    case "REQUIRES_CONFIRMATION":
    case "NEEDS_USER_INPUT":
    case "NEEDS_HUMAN_INPUT":
    case "AWAITING_USER_APPROVAL":
    case "AWAITING_APPROVAL":
    case "ACTION_REQUIRED":
    case "SUBMISSION_UNKNOWN":
    case "SKIPPED_UNCONNECTED":
    case "degraded":
    case "warning":
      return "warning";
    default:
      return "secondary";
  }
}

function AuthenticatedScreenshotImg({
  runId,
  screenshotId,
  alt,
}: {
  runId: string;
  screenshotId: string;
  alt: string;
}) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    const token = getStoredToken();
    const url = api.getApplicationScreenshotUrl(runId, screenshotId);

    fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (!active || !blob) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {});

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [runId, screenshotId]);

  if (!src) {
    return (
      <div className="flex h-36 items-center justify-center rounded border bg-slate-100 text-xs text-muted-foreground">
        Loading screenshot...
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      className="max-h-72 w-full rounded border object-contain bg-white"
    />
  );
}

export default function ApplicationAssistantPage() {
  const [kbStatus, setKbStatus] = useState<KnowledgeBaseStatus | null>(null);
  const [answers, setAnswers] = useState<GeneratedAnswerItem[]>([]);
  const [jobs, setJobs] = useState<DiscoveredJob[]>([]);
  const [runs, setRuns] = useState<ApplicationRunItem[]>([]);

  // Phase 9 Tracker state
  const [tracker, setTracker] = useState<ApplicationTrackerResponse | null>(null);
  const [trackerSearch, setTrackerSearch] = useState("");
  const [trackerStatus, setTrackerStatus] = useState("");
  const [trackerSortBy, setTrackerSortBy] = useState("created_at");
  const [trackerPage, setTrackerPage] = useState(1);

  // Phase 9 Notifications & Monitoring state
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [notifications, setNotifications] = useState<NotificationLogItem[]>([]);
  const [monitoring, setMonitoring] = useState<MonitoringOverview | null>(null);

  const [questionText, setQuestionText] = useState("");
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [autoJobId, setAutoJobId] = useState<string>("");
  const [autoMode, setAutoMode] = useState<"assisted" | "automatic">("assisted");
  const [authorizeAuto, setAuthorizeAuto] = useState(false);

  const [draftEdits, setDraftEdits] = useState<Record<string, string>>({});
  const [confirmChecks, setConfirmChecks] = useState<Record<string, boolean>>({});
  const [reviewerNotes, setReviewerNotes] = useState<Record<string, string>>({});

  const [loading, setLoading] = useState(true);
  const [rebuilding, setRebuilding] = useState(false);
  const [asking, setAsking] = useState(false);
  const [preparingRun, setPreparingRun] = useState(false);
  const [busyRunId, setBusyRunId] = useState<string | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadTracker = useCallback(async () => {
    try {
      const res = await api.getApplicationTracker({
        search: trackerSearch.trim() || undefined,
        status: trackerStatus || undefined,
        sort_by: trackerSortBy,
        sort_dir: trackerSortBy === "company_name" ? "asc" : "desc",
        page: trackerPage,
        page_size: 10,
      });
      setTracker(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load application tracker.");
    }
  }, [trackerSearch, trackerStatus, trackerSortBy, trackerPage]);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [kbRes, ansRes, jobsRes, runsRes, gmailRes, notifRes, monRes] = await Promise.all([
        api.getKnowledgeBaseStatus(),
        api.listGeneratedAnswers(30),
        api.listJobs({ page: 1, page_size: 20 }),
        api.listApplicationRuns(30),
        api.getGmailStatus(),
        api.listNotifications(30),
        api.getMonitoringOverview(),
      ]);
      setKbStatus(kbRes);
      setAnswers(ansRes);
      setJobs(jobsRes.items);
      setRuns(runsRes);
      setGmailStatus(gmailRes);
      setNotifications(notifRes);
      setMonitoring(monRes);
      if (jobsRes.items.length > 0) {
        setAutoJobId((prev) => prev || jobsRes.items[0].id);
      }
      const initialEdits: Record<string, string> = {};
      for (const a of ansRes) {
        initialEdits[a.id] = a.final_answer_text;
      }
      setDraftEdits(initialEdits);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load application workspace.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    void loadTracker();
  }, [loadTracker]);

  async function handleRebuildKb() {
    setRebuilding(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await api.rebuildKnowledgeBase();
      setKbStatus(res);
      setSuccess(
        `Indexed ${res.total_documents} verified document(s) into ${res.total_chunks} chunk(s) (FAISS v${res.active_index_version}).`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to rebuild knowledge base.");
    } finally {
      setRebuilding(false);
    }
  }

  async function handleAskQuestion(e: React.FormEvent) {
    e.preventDefault();
    if (!questionText.trim()) return;
    setAsking(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await api.askApplicationQuestion({
        question_text: questionText.trim(),
        discovered_job_id: selectedJobId || null,
        top_k: 5,
        use_gemini: true,
      });
      setAnswers((prev) => [created, ...prev]);
      setDraftEdits((prev) => ({ ...prev, [created.id]: created.final_answer_text }));
      setQuestionText("");
      const updatedKb = await api.getKnowledgeBaseStatus();
      setKbStatus(updatedKb);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to generate grounded answer.");
    } finally {
      setAsking(false);
    }
  }

  async function handleReview(
    answer: GeneratedAnswerItem,
    decision: "APPROVED" | "REJECTED" | "EDITED"
  ) {
    setReviewingId(answer.id);
    setError(null);
    setSuccess(null);
    try {
      const updated = await api.reviewGeneratedAnswer(answer.id, {
        decision,
        edited_answer_text: draftEdits[answer.id] ?? answer.final_answer_text,
        reviewer_note: reviewerNotes[answer.id]?.trim() || null,
        confirmed_sensitive: Boolean(confirmChecks[answer.id]),
      });
      setAnswers((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setDraftEdits((prev) => ({ ...prev, [updated.id]: updated.final_answer_text }));
      setSuccess(`Answer marked ${updated.approval_status}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to save answer review.");
    } finally {
      setReviewingId(null);
    }
  }

  async function handlePrepareApplicationRun(e: React.FormEvent) {
    e.preventDefault();
    if (!autoJobId) return;
    setPreparingRun(true);
    setError(null);
    setSuccess(null);
    try {
      const run = await api.prepareApplication({
        discovered_job_id: autoJobId,
        mode: autoMode,
        authorize_auto_submit: autoMode === "automatic" ? authorizeAuto : false,
      });
      setRuns((prev) => [run, ...prev]);
      setSuccess(`Application run ${run.status} on platform '${run.platform_detected}'.`);
      await Promise.all([loadTracker(), loadWorkspace()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to prepare application run.");
    } finally {
      setPreparingRun(false);
    }
  }

  async function handleApproveSubmit(runId: string) {
    setBusyRunId(runId);
    setError(null);
    setSuccess(null);
    try {
      const updated = await api.approveAndSubmitApplicationRun(runId);
      setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setSuccess(
        updated.submission_verified
          ? `Application verified as APPLIED: ${updated.submission_confirmation_text || "Confirmed"}`
          : `Application run ended with status: ${updated.status}`
      );
      await Promise.all([loadTracker(), loadWorkspace()]);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to approve & submit application.");
    } finally {
      setBusyRunId(null);
    }
  }

  async function handleCancelRun(runId: string) {
    setBusyRunId(runId);
    setError(null);
    try {
      const updated = await api.cancelApplicationRun(runId);
      setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      await loadTracker();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to cancel run.");
    } finally {
      setBusyRunId(null);
    }
  }

  async function handleResolveUnknown(applicationId: string, resolution: "APPLIED" | "FAILED") {
    setError(null);
    try {
      await api.resolveUnknownApplication(applicationId, {
        resolution,
        notes: `Resolved by user as ${resolution} after evidence inspection.`,
      });
      setSuccess(`Application status updated to ${resolution}.`);
      await loadTracker();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to resolve unknown application.");
    }
  }

  async function handleConnectGmail() {
    setError(null);
    try {
      const res = await api.getGmailConnectUrl();
      window.open(res.authorization_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Gmail OAuth is not configured.");
    }
  }

  async function handleDisconnectGmail() {
    setError(null);
    try {
      await api.disconnectGmail();
      setGmailStatus((prev) =>
        prev ? { ...prev, connected: false, account_email: null, scopes: [] } : prev
      );
      setSuccess("Disconnected Gmail OAuth notifications.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to disconnect Gmail.");
    }
  }

  const actionRequiredCount =
    (tracker?.status_counts.ACTION_REQUIRED || 0) +
    (tracker?.status_counts.SUBMISSION_UNKNOWN || 0) +
    (tracker?.status_counts.AWAITING_APPROVAL || 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Applications, Verification & Assistant
          </h1>
          <p className="text-sm text-muted-foreground">
            Track application lifecycle states, verify Playwright submissions, manage
            Gmail notifications, and review RAG-grounded application answers.
          </p>
        </div>
        <Button onClick={() => void handleRebuildKb()} disabled={rebuilding}>
          <RefreshCw className={`h-4 w-4 ${rebuilding ? "animate-spin" : ""}`} />
          {rebuilding ? "Indexing Verified Data..." : "Sync Verified Knowledge Base"}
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

      {actionRequiredCount > 0 && (
        <Alert className="border-amber-200 bg-amber-50 text-amber-900">
          <ShieldAlert className="h-4 w-4" />
          <AlertDescription>
            {actionRequiredCount} application(s) require your review, approval, or manual
            verification (`AWAITING_APPROVAL`, `ACTION_REQUIRED`, or `SUBMISSION_UNKNOWN`).
          </AlertDescription>
        </Alert>
      )}

      <Tabs defaultValue="tracker" className="space-y-5">
        <TabsList className="flex flex-wrap h-auto gap-1">
          <TabsTrigger value="tracker">
            Application Tracker ({tracker?.total ?? 0})
          </TabsTrigger>
          <TabsTrigger value="automation">
            Automation Queue ({runs.length})
          </TabsTrigger>
          <TabsTrigger value="assistant">
            RAG Assistant ({answers.length})
          </TabsTrigger>
          <TabsTrigger value="ops">
            Notifications & Monitoring ({notifications.length})
          </TabsTrigger>
        </TabsList>

        {/* PHASE 9: Application Tracking Dashboard */}
        <TabsContent value="tracker" className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Verified Applied</CardDescription>
                <CardTitle className="text-2xl text-emerald-700">
                  {tracker?.status_counts.APPLIED ?? 0}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Action Required</CardDescription>
                <CardTitle className="text-2xl text-amber-700">
                  {tracker?.status_counts.ACTION_REQUIRED ?? 0}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Submission Unknown</CardDescription>
                <CardTitle className="text-2xl text-amber-700">
                  {tracker?.status_counts.SUBMISSION_UNKNOWN ?? 0}
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Failed</CardDescription>
                <CardTitle className="text-2xl text-destructive">
                  {tracker?.status_counts.FAILED ?? 0}
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardContent className="grid gap-3 pt-5 md:grid-cols-4">
              <div className="relative md:col-span-2">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search company or job title..."
                  value={trackerSearch}
                  onChange={(e) => {
                    setTrackerSearch(e.target.value);
                    setTrackerPage(1);
                  }}
                  className="pl-8"
                />
              </div>
              <select
                value={trackerStatus}
                onChange={(e) => {
                  setTrackerStatus(e.target.value);
                  setTrackerPage(1);
                }}
                className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
              >
                <option value="">All Lifecycle States</option>
                {LIFECYCLE_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
              <select
                value={trackerSortBy}
                onChange={(e) => setTrackerSortBy(e.target.value)}
                className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
              >
                <option value="created_at">Sort: Recent</option>
                <option value="applied_at">Sort: Date Applied</option>
                <option value="company_name">Sort: Company</option>
                <option value="status">Sort: Status</option>
              </select>
            </CardContent>
          </Card>

          <div className="space-y-3">
            {!tracker || tracker.items.length === 0 ? (
              <Card className="border-dashed">
                <CardContent className="py-10 text-center text-sm text-muted-foreground">
                  No applications tracked yet. Prepare an application from Job Discovery
                  or the Automation Queue tab.
                </CardContent>
              </Card>
            ) : (
              tracker.items.map((item) => (
                <Card key={item.application_id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">
                          {item.job_title} — {item.company_name}
                        </CardTitle>
                        <CardDescription className="text-xs">
                          Resume: {item.resume_title || "N/A"} • Discovered:{" "}
                          {item.discovered_at
                            ? new Date(item.discovered_at).toLocaleDateString()
                            : "N/A"}{" "}
                          • Applied:{" "}
                          {item.applied_at
                            ? new Date(item.applied_at).toLocaleString()
                            : "Not yet"}
                        </CardDescription>
                      </div>
                      <Badge variant={statusBadgeVariant(item.status)}>{item.status}</Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2.5 text-xs">
                    {item.failure_reason && (
                      <Alert variant="destructive">
                        <AlertCircle className="h-4 w-4" />
                        <AlertDescription>
                          {item.failure_reason} (Last step: {item.last_completed_step || "N/A"})
                        </AlertDescription>
                      </Alert>
                    )}

                    {item.confirmation_text && (
                      <p className="rounded bg-emerald-50 p-2 text-emerald-900">
                        Confirmation: {item.confirmation_text}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
                      {item.direct_apply_url && (
                        <a
                          href={item.direct_apply_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-primary hover:underline"
                        >
                          Direct Apply URL <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {item.screenshots.map((s) => (
                        <Badge key={s.id} variant="outline" className="text-[10px]">
                          Screenshot: {s.stage} {s.r2_object_key ? "(R2)" : "(Local)"}
                        </Badge>
                      ))}
                    </div>

                    {item.status === "SUBMISSION_UNKNOWN" && (
                      <div className="flex flex-wrap gap-2 border-t pt-2">
                        <span className="self-center font-medium text-amber-800">
                          Verify inbox/screenshot before retrying:
                        </span>
                        <Button
                          size="sm"
                          onClick={() => void handleResolveUnknown(item.application_id, "APPLIED")}
                        >
                          Confirm Applied
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          onClick={() => void handleResolveUnknown(item.application_id, "FAILED")}
                        >
                          Mark Failed
                        </Button>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))
            )}

            {tracker && tracker.total_pages > 1 && (
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  Page {tracker.page} of {tracker.total_pages} ({tracker.total} total)
                </span>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={tracker.page <= 1}
                    onClick={() => setTrackerPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Prev
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={tracker.page >= tracker.total_pages}
                    onClick={() => setTrackerPage((p) => p + 1)}
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            )}
          </div>
        </TabsContent>

        {/* PHASE 8: Playwright Automated Application Review & Execution */}
        <TabsContent value="automation" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bot className="h-4 w-4 text-primary" />
                Launch Playwright Application Engine
              </CardTitle>
              <CardDescription>
                Supports Greenhouse, Lever, and compatible generic HTML forms.
                Never bypasses CAPTCHA, OTP, login verification, or anti-bot walls.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handlePrepareApplicationRun} className="space-y-3">
                <div className="grid gap-3 md:grid-cols-3">
                  <div className="space-y-1 md:col-span-2">
                    <Label htmlFor="auto-job">Target Discovered Job</Label>
                    <select
                      id="auto-job"
                      value={autoJobId}
                      onChange={(e) => setAutoJobId(e.target.value)}
                      className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                      required
                    >
                      <option value="">Select a discovered job...</option>
                      {jobs.map((j) => (
                        <option key={j.id} value={j.id}>
                          {j.title} — {j.company_name} ({j.primary_source_platform})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="auto-mode">Execution Mode</Label>
                    <select
                      id="auto-mode"
                      value={autoMode}
                      onChange={(e) => setAutoMode(e.target.value as "assisted" | "automatic")}
                      className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                    >
                      <option value="assisted">Assisted (Review Before Submit)</option>
                      <option value="automatic">Automatic (Authorized Only)</option>
                    </select>
                  </div>
                </div>

                {autoMode === "automatic" && (
                  <label className="flex items-center gap-2 text-xs font-medium text-slate-800">
                    <input
                      type="checkbox"
                      checked={authorizeAuto}
                      onChange={(e) => setAuthorizeAuto(e.target.checked)}
                    />
                    I authorize automatic submission when all fields pass using verified data and approved RAG answers
                  </label>
                )}

                <Button type="submit" disabled={preparingRun || !autoJobId}>
                  <Send className="h-4 w-4" />
                  {preparingRun
                    ? "Running Playwright Browser Workflow..."
                    : autoMode === "assisted"
                    ? "Prepare & Capture Review Screenshot"
                    : "Run Authorized Automatic Apply"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-4">
            {runs.length === 0 && !loading ? (
              <Card className="border-dashed">
                <CardContent className="py-10 text-center text-sm text-muted-foreground">
                  No automated application runs yet. Select a job above or click
                  &ldquo;Prepare Assisted Apply&rdquo; on any job in Job Discovery.
                </CardContent>
              </Card>
            ) : (
              runs.map((run) => (
                <Card key={run.id}>
                  <CardHeader className="pb-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <CardTitle className="text-base">
                          {run.platform_detected.toUpperCase()} • {run.mode} mode
                        </CardTitle>
                        <CardDescription className="truncate text-xs">
                          {run.application_url}
                        </CardDescription>
                      </div>
                      <Badge variant={statusBadgeVariant(run.status)}>{run.status}</Badge>
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-4">
                    {run.safety_block_reason && (
                      <Alert variant="destructive">
                        <ShieldAlert className="h-4 w-4" />
                        <AlertDescription>
                          Safety halt ({run.safety_block_type}): {run.safety_block_reason}
                        </AlertDescription>
                      </Alert>
                    )}

                    {run.unresolved_questions.length > 0 && (
                      <Alert className="border-amber-200 bg-amber-50 text-amber-900">
                        <HelpCircle className="h-4 w-4" />
                        <AlertDescription>
                          Stopped for human input on {run.unresolved_questions.length} question(s):{" "}
                          {run.unresolved_questions.map((q) => q.label).join(", ")}
                        </AlertDescription>
                      </Alert>
                    )}

                    {run.validation_errors.length > 0 && (
                      <Alert variant="destructive">
                        <AlertCircle className="h-4 w-4" />
                        <AlertDescription>
                          Validation: {run.validation_errors.join(" | ")}
                        </AlertDescription>
                      </Alert>
                    )}

                    {run.submission_confirmation_text && (
                      <Alert variant="success">
                        <CheckCircle2 className="h-4 w-4" />
                        <AlertDescription>
                          Verified Confirmation: {run.submission_confirmation_text}
                        </AlertDescription>
                      </Alert>
                    )}

                    {run.field_mappings.length > 0 && (
                      <div className="space-y-1.5 rounded-lg border bg-slate-50 p-3">
                        <p className="text-xs font-semibold text-slate-800">
                          Mapped Fields ({run.field_mappings.length})
                        </p>
                        <div className="grid gap-1.5 sm:grid-cols-2">
                          {run.field_mappings.map((m) => (
                            <div
                              key={m.field_id}
                              className="flex items-center justify-between rounded border bg-white px-2.5 py-1.5 text-xs"
                            >
                              <span className="truncate font-medium">
                                {m.label || m.field_id}
                              </span>
                              <Badge variant="outline" className="text-[10px]">
                                {m.source_kind}
                              </Badge>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {run.screenshots.length > 0 && (
                      <div className="space-y-2">
                        <p className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                          <Camera className="h-3.5 w-3.5 text-primary" />
                          Captured Screenshots ({run.screenshots.length})
                        </p>
                        <div className="grid gap-3 md:grid-cols-2">
                          {run.screenshots.map((shot) => (
                            <div key={shot.id} className="space-y-1 rounded border p-2">
                              <div className="flex items-center justify-between text-[11px] font-medium">
                                <span>Stage: {shot.stage}</span>
                                <span className="text-muted-foreground">
                                  {new Date(shot.captured_at).toLocaleTimeString()}
                                </span>
                              </div>
                              <AuthenticatedScreenshotImg
                                runId={run.id}
                                screenshotId={shot.id}
                                alt={`${shot.stage} screenshot`}
                              />
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {(run.status === "AWAITING_USER_APPROVAL" ||
                      run.status === "VALIDATION_FAILED" ||
                      run.status === "NEEDS_HUMAN_INPUT") && (
                      <div className="flex flex-wrap gap-2 border-t pt-3">
                        <Button
                          size="sm"
                          disabled={busyRunId === run.id || run.status !== "AWAITING_USER_APPROVAL"}
                          onClick={() => void handleApproveSubmit(run.id)}
                        >
                          <ThumbsUp className="h-3.5 w-3.5" />
                          {busyRunId === run.id ? "Submitting..." : "Approve & Submit Application"}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busyRunId === run.id}
                          onClick={() => void handleCancelRun(run.id)}
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Cancel
                        </Button>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </TabsContent>

        {/* PHASE 7: RAG Knowledge Base & Grounded Answer Review */}
        <TabsContent value="assistant" className="space-y-5">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Database className="h-4 w-4 text-primary" />
                  Verified Knowledge Namespace
                </CardTitle>
                <div className="flex flex-wrap gap-2">
                  <Badge variant="outline">
                    <Lock className="mr-1 h-3 w-3" />
                    {kbStatus?.namespace || "User Isolated"}
                  </Badge>
                  <Badge variant="secondary">
                    FAISS v{kbStatus?.active_index_version ?? 0}
                  </Badge>
                  <Badge variant={kbStatus && kbStatus.total_chunks > 0 ? "success" : "warning"}>
                    {kbStatus?.total_documents ?? 0} verified docs • {kbStatus?.total_chunks ?? 0} chunks
                  </Badge>
                </div>
              </div>
              <CardDescription>
                Only verified items (Profile verified flag, reviewed/verified resumes,
                and confirmed education, skills, projects, experience, and certifications)
                are indexed.
              </CardDescription>
            </CardHeader>
            {kbStatus && kbStatus.documents.length > 0 ? (
              <CardContent className="flex flex-wrap gap-1.5 pt-0">
                {kbStatus.documents.map((doc) => (
                  <Badge key={doc.id} variant="outline" className="text-[11px]">
                    <FileCheck2 className="mr-1 h-3 w-3 text-emerald-600" />
                    {doc.source_type}: {doc.title} ({doc.chunk_count})
                  </Badge>
                ))}
              </CardContent>
            ) : !loading ? (
              <CardContent className="pt-0">
                <Alert>
                  <HelpCircle className="h-4 w-4" />
                  <AlertDescription>
                    No verified records indexed yet. Verify your Profile, Skills, Projects,
                    or Resumes, then click &ldquo;Sync Verified Knowledge Base&rdquo;.
                  </AlertDescription>
                </Alert>
              </CardContent>
            ) : null}
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Sparkles className="h-4 w-4 text-primary" />
                Ask an Application Question
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-1.5">
                {PRESET_QUESTIONS.map((preset) => (
                  <Button
                    key={preset}
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-7 text-xs"
                    onClick={() => setQuestionText(preset)}
                  >
                    {preset}
                  </Button>
                ))}
              </div>

              <form onSubmit={handleAskQuestion} className="space-y-3">
                <div className="grid gap-3 md:grid-cols-3">
                  <div className="space-y-1 md:col-span-2">
                    <Label htmlFor="app-question">Application Question</Label>
                    <Input
                      id="app-question"
                      placeholder="e.g. Describe your relevant experience..."
                      value={questionText}
                      onChange={(e) => setQuestionText(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="target-job">Target Job (optional)</Label>
                    <select
                      id="target-job"
                      value={selectedJobId}
                      onChange={(e) => setSelectedJobId(e.target.value)}
                      className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                    >
                      <option value="">General Application</option>
                      {jobs.map((j) => (
                        <option key={j.id} value={j.id}>
                          {j.title} — {j.company_name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <Button type="submit" disabled={asking}>
                  <Send className="h-4 w-4" />
                  {asking ? "Retrieving Sources & Generating..." : "Generate Grounded Answer"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-4">
            {answers.map((ans) => (
              <Card key={ans.id}>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1">
                      <CardTitle className="text-base">{ans.question_text}</CardTitle>
                      <CardDescription className="text-xs">
                        Category: {ans.question_category} • Model: {ans.model_identifier}
                      </CardDescription>
                    </div>
                    <Badge variant={statusBadgeVariant(ans.approval_status)}>
                      {ans.approval_status}
                    </Badge>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  {ans.needs_user_input && ans.missing_info_prompt && (
                    <Alert className="border-amber-200 bg-amber-50 text-amber-900">
                      <HelpCircle className="h-4 w-4" />
                      <AlertDescription>{ans.missing_info_prompt}</AlertDescription>
                    </Alert>
                  )}

                  {ans.requires_confirmation && (
                    <Alert className="border-amber-200 bg-amber-50 text-amber-900">
                      <ShieldAlert className="h-4 w-4" />
                      <AlertDescription>
                        {ans.confirmation_reason ||
                          "Requires explicit confirmation before approval."}
                      </AlertDescription>
                    </Alert>
                  )}

                  <textarea
                    rows={4}
                    value={draftEdits[ans.id] ?? ans.final_answer_text}
                    onChange={(e) =>
                      setDraftEdits((prev) => ({ ...prev, [ans.id]: e.target.value }))
                    }
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-sm leading-relaxed"
                  />

                  <div className="space-y-2 rounded-lg border bg-slate-50 p-3">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                      <BookOpen className="h-3.5 w-3.5 text-primary" />
                      Retrieved Verified Sources ({ans.sources.length})
                    </p>
                    {ans.sources.map((src) => (
                      <div key={src.id} className="rounded border bg-white p-2 text-xs">
                        <div className="flex items-center justify-between font-medium">
                          <span>
                            [{src.source_type}] {src.source_title}
                          </span>
                          <Badge variant="outline" className="text-[10px]">
                            {Math.round(src.similarity_score * 100)}% match
                          </Badge>
                        </div>
                        <p className="mt-1 text-slate-600">{src.source_snippet}</p>
                      </div>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
                    <div className="flex flex-wrap items-center gap-3">
                      {ans.requires_confirmation && (
                        <label className="flex items-center gap-1.5 text-xs font-medium">
                          <input
                            type="checkbox"
                            checked={Boolean(confirmChecks[ans.id])}
                            onChange={(e) =>
                              setConfirmChecks((prev) => ({
                                ...prev,
                                [ans.id]: e.target.checked,
                              }))
                            }
                          />
                          Confirm sensitive/subjective answer
                        </label>
                      )}
                      <Input
                        placeholder="Optional reviewer note..."
                        value={reviewerNotes[ans.id] || ""}
                        onChange={(e) =>
                          setReviewerNotes((prev) => ({ ...prev, [ans.id]: e.target.value }))
                        }
                        className="h-8 w-56 text-xs"
                      />
                    </div>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={reviewingId === ans.id}
                        onClick={() => void handleReview(ans, "EDITED")}
                      >
                        Save Edit
                      </Button>
                      <Button
                        size="sm"
                        disabled={
                          reviewingId === ans.id ||
                          (ans.requires_confirmation && !confirmChecks[ans.id])
                        }
                        onClick={() => void handleReview(ans, "APPROVED")}
                      >
                        <ThumbsUp className="h-3.5 w-3.5" />
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        disabled={reviewingId === ans.id}
                        onClick={() => void handleReview(ans, "REJECTED")}
                      >
                        <ThumbsDown className="h-3.5 w-3.5" />
                        Reject
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        {/* PHASE 9: Gmail OAuth Notifications & System Monitoring */}
        <TabsContent value="ops" className="space-y-5">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Mail className="h-4 w-4 text-primary" />
                  Gmail API OAuth 2.0 Notifications
                </CardTitle>
                <Badge variant={gmailStatus?.connected ? "success" : "secondary"}>
                  {gmailStatus?.connected ? `Connected: ${gmailStatus.account_email}` : "Not Connected"}
                </Badge>
              </div>
              <CardDescription>
                Receive structured emails for APPLIED, FAILED, ACTION_REQUIRED, and
                SUBMISSION_UNKNOWN outcomes. Tokens are encrypted at rest in Neon.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {gmailStatus?.connected ? (
                <Button size="sm" variant="outline" onClick={() => void handleDisconnectGmail()}>
                  Disconnect Gmail
                </Button>
              ) : (
                <Button
                  size="sm"
                  disabled={!gmailStatus?.oauth_configured}
                  onClick={() => void handleConnectGmail()}
                >
                  Connect Gmail OAuth 2.0
                </Button>
              )}
              {!gmailStatus?.oauth_configured && (
                <span className="self-center text-xs text-muted-foreground">
                  Set `GOOGLE_CLIENT_ID` & `GOOGLE_CLIENT_SECRET` in `.env` to enable live Gmail OAuth.
                </span>
              )}
            </CardContent>
          </Card>

          {monitoring && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Activity className="h-4 w-4 text-primary" />
                  System, Worker & Model Performance Monitoring
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                  <div className="rounded border p-3">
                    <p className="text-muted-foreground">Healthy Discovery Sources</p>
                    <p className="mt-1 text-lg font-bold">
                      {monitoring.discovery_sources_healthy} / {monitoring.discovery_sources_total}
                    </p>
                  </div>
                  <div className="rounded border p-3">
                    <p className="text-muted-foreground">ML Inferences Logged</p>
                    <p className="mt-1 text-lg font-bold">{monitoring.ml_inference_count}</p>
                  </div>
                  <div className="rounded border p-3">
                    <p className="text-muted-foreground">Automation Failures</p>
                    <p className="mt-1 text-lg font-bold">{monitoring.automation_failure_count}</p>
                  </div>
                  <div className="rounded border p-3">
                    <p className="text-muted-foreground">Active Recommendation Model</p>
                    <p className="mt-1 truncate text-sm font-semibold">
                      {monitoring.active_recommendation_model || "Default"}
                    </p>
                  </div>
                </div>

                {monitoring.workers.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-xs font-semibold">Celery Worker Heartbeats</p>
                    {monitoring.workers.map((w) => (
                      <div
                        key={w.worker_name}
                        className="flex items-center justify-between rounded border px-3 py-1.5 text-xs"
                      >
                        <span>
                          {w.worker_name} ({w.task_name})
                        </span>
                        <div className="flex items-center gap-2">
                          <span>ok: {w.processed_count} / fail: {w.failure_count}</span>
                          <Badge variant={statusBadgeVariant(w.status)}>{w.status}</Badge>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Bell className="h-4 w-4 text-primary" />
                Notification Delivery Log ({notifications.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {notifications.length === 0 ? (
                <p className="text-xs text-muted-foreground">No notifications recorded yet.</p>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className="rounded border p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2 font-medium">
                      <span>{n.subject}</span>
                      <Badge variant={statusBadgeVariant(n.delivery_status)}>
                        {n.delivery_status} ({n.channel})
                      </Badge>
                    </div>
                    <pre className="mt-1.5 whitespace-pre-wrap text-[11px] text-slate-600">
                      {n.body_text}
                    </pre>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
