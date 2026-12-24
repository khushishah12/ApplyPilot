import type {
  ApplicationPreference,
  ApplicationRunItem,
  ApplicationTrackerResponse,
  AuthTokenResponse,
  CertificationItem,
  ComprehensiveProfile,
  DiscoveredJob,
  EducationItem,
  ExperienceItem,
  ExtractedJsonShape,
  ExtractedResumeData,
  GeneratedAnswerItem,
  GmailStatus,
  HealthStatus,
  JobListResponse,
  JobRecommendationResponse,
  JobScanRunItem,
  JobSourceItem,
  KnowledgeBaseStatus,
  ManualScanResponse,
  MonitoringOverview,
  NotificationLogItem,
  ProjectItem,
  RankThreeResumesResponse,
  RecommendationFeedbackResponse,
  ResumeItem,
  ResumePortfolio,
  StructuredJobData,
  User,
  UserProfile,
  UserSkill,
} from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") ||
  "http://localhost:8000/api/v1";

const TOKEN_STORAGE_KEY = "applypilot_access_token";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers);
  const isFormData =
    typeof FormData !== "undefined" && options.body instanceof FormData;

  if (!isFormData && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // Ignore JSON parsing failure on non-JSON error responses
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => apiRequest<HealthStatus>("/health"),

  register: (payload: {
    email: string;
    password: string;
    full_name: string;
  }) =>
    apiRequest<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: () =>
    apiRequest<{ message: string }>("/auth/logout", {
      method: "POST",
    }),

  me: () => apiRequest<User>("/auth/me"),

  updateMe: (payload: { full_name: string }) =>
    apiRequest<User>("/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  changePassword: (payload: {
    current_password: string;
    new_password: string;
  }) =>
    apiRequest<{ message: string }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Profile & Verification
  getProfile: () => apiRequest<UserProfile>("/profile"),

  getCompleteProfile: () => apiRequest<ComprehensiveProfile>("/profile/complete"),

  updateProfile: (
    payload: Omit<
      UserProfile,
      "id" | "user_id" | "verified_at" | "created_at" | "updated_at"
    >
  ) =>
    apiRequest<UserProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  verifyProfile: (is_verified: boolean) =>
    apiRequest<UserProfile>("/profile/verify", {
      method: "POST",
      body: JSON.stringify({ is_verified }),
    }),

  // Preferences
  getPreferences: () => apiRequest<ApplicationPreference>("/preferences"),

  updatePreferences: (
    payload: Omit<
      ApplicationPreference,
      "id" | "user_id" | "created_at" | "updated_at"
    >
  ) =>
    apiRequest<ApplicationPreference>("/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Profile Entities
  createSkill: (payload: {
    name: string;
    category?: string;
    proficiency?: string | null;
    is_verified?: boolean;
  }) =>
    apiRequest<UserSkill>("/profile/skills", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateSkill: (
    id: string,
    payload: {
      name?: string;
      proficiency?: string | null;
      is_verified?: boolean;
    }
  ) =>
    apiRequest<UserSkill>(`/profile/skills/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteSkill: (id: string) =>
    apiRequest<void>(`/profile/skills/${id}`, { method: "DELETE" }),

  createEducation: (payload: {
    institution: string;
    degree?: string | null;
    branch?: string | null;
    start_year?: number | null;
    graduation_year?: number | null;
    cgpa?: number | null;
    grade_scale?: string | null;
    description?: string | null;
    is_verified?: boolean;
  }) =>
    apiRequest<EducationItem>("/profile/education", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateEducation: (
    id: string,
    payload: Partial<
      Omit<
        EducationItem,
        "id" | "user_id" | "source" | "source_resume_id" | "verified_at" | "created_at" | "updated_at"
      >
    >
  ) =>
    apiRequest<EducationItem>(`/profile/education/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteEducation: (id: string) =>
    apiRequest<void>(`/profile/education/${id}`, { method: "DELETE" }),

  createProject: (payload: {
    title: string;
    role?: string | null;
    description?: string | null;
    tech_stack?: string[];
    project_url?: string | null;
    repo_url?: string | null;
    highlights?: string[];
    is_verified?: boolean;
  }) =>
    apiRequest<ProjectItem>("/profile/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateProject: (
    id: string,
    payload: Partial<
      Omit<
        ProjectItem,
        "id" | "user_id" | "source" | "source_resume_id" | "verified_at" | "created_at" | "updated_at"
      >
    >
  ) =>
    apiRequest<ProjectItem>(`/profile/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteProject: (id: string) =>
    apiRequest<void>(`/profile/projects/${id}`, { method: "DELETE" }),

  createExperience: (payload: {
    company: string;
    title: string;
    experience_type?: "full_time" | "internship" | "part_time" | "contract" | "freelance";
    is_internship?: boolean;
    location?: string | null;
    start_date?: string | null;
    end_date?: string | null;
    is_current?: boolean;
    description?: string | null;
    achievements?: string[];
    is_verified?: boolean;
  }) =>
    apiRequest<ExperienceItem>("/profile/experience", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateExperience: (
    id: string,
    payload: Partial<
      Omit<
        ExperienceItem,
        "id" | "user_id" | "source" | "source_resume_id" | "verified_at" | "created_at" | "updated_at"
      >
    >
  ) =>
    apiRequest<ExperienceItem>(`/profile/experience/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteExperience: (id: string) =>
    apiRequest<void>(`/profile/experience/${id}`, { method: "DELETE" }),

  createCertification: (payload: {
    name: string;
    issuer?: string | null;
    issue_date?: string | null;
    expiry_date?: string | null;
    credential_id?: string | null;
    credential_url?: string | null;
    is_verified?: boolean;
  }) =>
    apiRequest<CertificationItem>("/profile/certifications", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCertification: (
    id: string,
    payload: Partial<
      Omit<
        CertificationItem,
        "id" | "user_id" | "source" | "source_resume_id" | "verified_at" | "created_at" | "updated_at"
      >
    >
  ) =>
    apiRequest<CertificationItem>(`/profile/certifications/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteCertification: (id: string) =>
    apiRequest<void>(`/profile/certifications/${id}`, { method: "DELETE" }),

  // Resumes (3-slot R2 + parsing + verification)
  listResumes: () => apiRequest<ResumePortfolio>("/resumes"),

  uploadResume: (params: {
    file: File;
    title?: string;
    slotNumber?: number;
    isPrimary?: boolean;
  }) => {
    const form = new FormData();
    form.append("file", params.file);
    if (params.title) form.append("title", params.title);
    if (params.slotNumber != null) form.append("slot_number", String(params.slotNumber));
    if (params.isPrimary != null) form.append("is_primary", String(params.isPrimary));
    return apiRequest<ResumeItem>("/resumes", { method: "POST", body: form });
  },

  replaceResume: (resumeId: string, params: { file: File; title?: string }) => {
    const form = new FormData();
    form.append("file", params.file);
    if (params.title) form.append("title", params.title);
    return apiRequest<ResumeItem>(`/resumes/${resumeId}/replace`, {
      method: "PUT",
      body: form,
    });
  },

  updateResumeMetadata: (
    resumeId: string,
    payload: { title?: string; is_primary?: boolean }
  ) =>
    apiRequest<ResumeItem>(`/resumes/${resumeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteResume: (resumeId: string) =>
    apiRequest<void>(`/resumes/${resumeId}`, { method: "DELETE" }),

  getResumeDownloadUrl: (resumeId: string) =>
    apiRequest<{
      resume_id: string;
      file_name: string;
      download_url: string;
      expires_in: number;
    }>(`/resumes/${resumeId}/download`),

  updateExtractedResume: (
    resumeId: string,
    payload: {
      extracted_json: ExtractedJsonShape;
      review_status: "pending_review" | "reviewed" | "verified";
    }
  ) =>
    apiRequest<ExtractedResumeData>(`/resumes/${resumeId}/extracted`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  confirmExtractedResume: (
    resumeId: string,
    payload: {
      skills: Array<{ name: string; category?: string }>;
      education: Array<{
        institution: string;
        degree?: string | null;
        branch?: string | null;
        start_year?: number | null;
        graduation_year?: number | null;
        cgpa?: number | null;
        grade_scale?: string | null;
        description?: string | null;
      }>;
      projects: Array<{
        title: string;
        description?: string | null;
        tech_stack?: string[];
        project_url?: string | null;
        repo_url?: string | null;
        highlights?: string[];
      }>;
      experience: Array<{
        company: string;
        title: string;
        experience_type?: "full_time" | "internship" | "part_time" | "contract" | "freelance";
        is_internship?: boolean;
        start_date?: string | null;
        end_date?: string | null;
        is_current?: boolean;
        description?: string | null;
        achievements?: string[];
      }>;
      certifications: Array<{
        name: string;
        issuer?: string | null;
        issue_date?: string | null;
        credential_url?: string | null;
      }>;
      achievements: string[];
      mark_verified: boolean;
    }
  ) =>
    apiRequest<{
      resume_id: string;
      review_status: string;
      skills_imported: number;
      education_imported: number;
      projects_imported: number;
      experience_imported: number;
      certifications_imported: number;
      achievements_imported: number;
    }>(`/resumes/${resumeId}/confirm`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Job Discovery (Phase 3)
  listJobs: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") {
        qs.set(k, String(v));
      }
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<JobListResponse>(`/jobs${suffix}`);
  },

  saveJob: (jobId: string) =>
    apiRequest<DiscoveredJob>(`/jobs/${jobId}/save`, { method: "POST" }),

  dismissJob: (jobId: string) =>
    apiRequest<DiscoveredJob>(`/jobs/${jobId}/dismiss`, { method: "POST" }),

  triggerAutonomousScan: (payload?: { source_id?: string; use_async_worker?: boolean }) =>
    apiRequest<ManualScanResponse>("/jobs/discover/scan", {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),

  listJobSources: () => apiRequest<JobSourceItem[]>("/jobs/sources"),

  createJobSource: (payload: {
    name: string;
    platform: string;
    board_identifier?: string | null;
    base_url: string;
    scan_frequency_minutes?: number;
  }) =>
    apiRequest<JobSourceItem>("/jobs/sources", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateJobSource: (
    sourceId: string,
    payload: { is_enabled?: boolean; scan_frequency_minutes?: number }
  ) =>
    apiRequest<JobSourceItem>(`/jobs/sources/${sourceId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listJobScans: (limit = 20) =>
    apiRequest<JobScanRunItem[]>(`/jobs/scans?limit=${limit}`),

  getStructuredJob: (jobId: string) =>
    apiRequest<StructuredJobData>(`/jobs/${jobId}/structured`),

  rankResumesForJob: (jobId: string, useReranker = true) =>
    apiRequest<RankThreeResumesResponse>(`/ml/rank-resumes/${jobId}`, {
      method: "POST",
      body: JSON.stringify({ use_reranker: useReranker }),
    }),

  // Phase 6 ML Recommendations, Eligibility & Feedback
  recommendResumeForJob: (jobId: string) =>
    apiRequest<JobRecommendationResponse>(`/recommendations/jobs/${jobId}`, {
      method: "POST",
    }),

  submitRecommendationFeedback: (
    jobId: string,
    payload: {
      is_useful: boolean;
      selected_resume_id?: string | null;
      corrected_suitability_label?: number | null;
      feedback_comment?: string | null;
    }
  ) =>
    apiRequest<RecommendationFeedbackResponse>(`/recommendations/jobs/${jobId}/feedback`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Phase 7 RAG Application Assistant
  getKnowledgeBaseStatus: () =>
    apiRequest<KnowledgeBaseStatus>("/assistant/knowledge-base"),

  rebuildKnowledgeBase: () =>
    apiRequest<KnowledgeBaseStatus>("/assistant/knowledge-base/rebuild", {
      method: "POST",
    }),

  askApplicationQuestion: (payload: {
    question_text: string;
    discovered_job_id?: string | null;
    top_k?: number;
    use_gemini?: boolean;
  }) =>
    apiRequest<GeneratedAnswerItem>("/assistant/ask", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listGeneratedAnswers: (limit = 50) =>
    apiRequest<GeneratedAnswerItem[]>(`/assistant/answers?limit=${limit}`),

  reviewGeneratedAnswer: (
    answerId: string,
    payload: {
      decision: "APPROVED" | "REJECTED" | "EDITED";
      edited_answer_text?: string | null;
      reviewer_note?: string | null;
      confirmed_sensitive?: boolean;
    }
  ) =>
    apiRequest<GeneratedAnswerItem>(`/assistant/answers/${answerId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Phase 8 Automated Job Application Engine
  prepareApplication: (payload: {
    discovered_job_id: string;
    resume_id?: string | null;
    mode?: "assisted" | "automatic";
    authorize_auto_submit?: boolean;
  }) =>
    apiRequest<ApplicationRunItem>("/applications/prepare", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listApplicationRuns: (limit = 30) =>
    apiRequest<ApplicationRunItem[]>(`/applications/runs?limit=${limit}`),

  approveAndSubmitApplicationRun: (runId: string) =>
    apiRequest<ApplicationRunItem>(`/applications/runs/${runId}/approve-submit`, {
      method: "POST",
      body: JSON.stringify({ confirmed_approval: true }),
    }),

  cancelApplicationRun: (runId: string) =>
    apiRequest<ApplicationRunItem>(`/applications/runs/${runId}/cancel`, {
      method: "POST",
    }),

  getApplicationScreenshotUrl: (runId: string, screenshotId: string) =>
    `${API_BASE_URL}/applications/runs/${runId}/screenshots/${screenshotId}`,

  // Phase 9 Application Tracker, Notifications & Monitoring
  getApplicationTracker: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") {
        qs.set(k, String(v));
      }
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<ApplicationTrackerResponse>(`/applications/tracker${suffix}`);
  },

  resolveUnknownApplication: (
    applicationId: string,
    payload: { resolution: "APPLIED" | "FAILED"; notes?: string }
  ) =>
    apiRequest<{ application_id: string; status: string }>(
      `/applications/${applicationId}/resolve-unknown`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  getGmailStatus: () => apiRequest<GmailStatus>("/notifications/gmail/status"),

  getGmailConnectUrl: () =>
    apiRequest<{ authorization_url: string }>("/notifications/gmail/connect-url"),

  disconnectGmail: () =>
    apiRequest<void>("/notifications/gmail/disconnect", { method: "DELETE" }),

  listNotifications: (limit = 30) =>
    apiRequest<NotificationLogItem[]>(`/notifications?limit=${limit}`),

  getMonitoringOverview: () =>
    apiRequest<MonitoringOverview>("/monitoring/overview"),
};
