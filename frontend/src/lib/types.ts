export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface UserProfile {
  id: string;
  user_id: string;
  headline: string | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  summary: string | null;
  years_of_experience: number | null;
  skills: string[];
  work_authorization: string | null;
  requires_sponsorship: boolean;
  university: string | null;
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  cgpa: string | number | null;
  achievements: string[];
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export type RemotePreference = "remote" | "hybrid" | "onsite" | "any";

export interface ApplicationPreference {
  id: string;
  user_id: string;
  target_roles: string[];
  preferred_locations: string[];
  remote_preference: RemotePreference;
  employment_types: string[];
  min_salary: number | null;
  expected_stipend: number | null;
  salary_currency: string;
  internship_availability: string | null;
  internship_duration_months: number | null;
  experience_levels: string[];
  excluded_companies: string[];
  auto_apply_enabled: boolean;
  daily_application_limit: number;
  match_threshold: number;
  created_at: string;
  updated_at: string;
}

export interface UserSkill {
  id: string;
  user_id: string;
  name: string;
  normalized_name: string;
  category: string;
  proficiency: string | null;
  source: string;
  source_resume_id: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EducationItem {
  id: string;
  user_id: string;
  institution: string;
  degree: string | null;
  branch: string | null;
  start_year: number | null;
  graduation_year: number | null;
  cgpa: string | number | null;
  grade_scale: string | null;
  description: string | null;
  source: string;
  source_resume_id: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectItem {
  id: string;
  user_id: string;
  title: string;
  role: string | null;
  description: string | null;
  tech_stack: string[];
  project_url: string | null;
  repo_url: string | null;
  highlights: string[];
  source: string;
  source_resume_id: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperienceItem {
  id: string;
  user_id: string;
  company: string;
  title: string;
  experience_type: "full_time" | "internship" | "part_time" | "contract" | "freelance";
  is_internship: boolean;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  description: string | null;
  achievements: string[];
  source: string;
  source_resume_id: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CertificationItem {
  id: string;
  user_id: string;
  name: string;
  issuer: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  credential_id: string | null;
  credential_url: string | null;
  source: string;
  source_resume_id: string | null;
  is_verified: boolean;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ResumeVersionItem {
  id: string;
  resume_id: string;
  version_number: number;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  r2_object_key: string;
  checksum_sha256: string | null;
  parse_status: string;
  created_at: string;
}

export interface ExtractedJsonShape {
  contact?: {
    name?: string | null;
    email?: string | null;
    phone?: string | null;
    linkedin_url?: string | null;
    github_url?: string | null;
    portfolio_url?: string | null;
  };
  education?: Array<{
    institution: string;
    degree?: string | null;
    branch?: string | null;
    start_year?: number | null;
    graduation_year?: number | null;
    cgpa?: number | null;
    grade_scale?: string | null;
    description?: string | null;
  }>;
  skills?: Array<{
    name: string;
    normalized_name: string;
    category: string;
  }>;
  technical_tools?: string[];
  projects?: Array<{
    title: string;
    description?: string | null;
    tech_stack?: string[];
    project_url?: string | null;
    repo_url?: string | null;
    highlights?: string[];
  }>;
  experience?: Array<{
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
  internships?: Array<Record<string, unknown>>;
  certifications?: Array<{
    name: string;
    issuer?: string | null;
    issue_date?: string | null;
    credential_url?: string | null;
  }>;
  achievements?: string[];
}

export interface ExtractedResumeData {
  id: string;
  resume_id: string;
  resume_version_id: string | null;
  extraction_status: string;
  parser_engine: string;
  raw_text: string | null;
  extracted_json: ExtractedJsonShape;
  review_status: "pending_review" | "reviewed" | "verified";
  error_message: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ResumeItem {
  id: string;
  user_id: string;
  slot_number: number;
  title: string;
  file_name: string | null;
  mime_type: string | null;
  file_size_bytes: number | null;
  r2_object_key: string | null;
  checksum_sha256: string | null;
  is_active: boolean;
  is_primary: boolean;
  current_version: number;
  parse_status: string;
  created_at: string;
  updated_at: string;
  versions: ResumeVersionItem[];
  extracted_data: ExtractedResumeData | null;
}

export interface ResumePortfolio {
  resumes: ResumeItem[];
  active_count: number;
  required_count: number;
  max_active_resumes: number;
  is_complete: boolean;
}

export interface ComprehensiveProfile {
  user: User;
  profile: UserProfile;
  preferences: ApplicationPreference;
  skills: UserSkill[];
  education: EducationItem[];
  projects: ProjectItem[];
  experience: ExperienceItem[];
  certifications: CertificationItem[];
  active_resume_count: number;
  required_resume_count: number;
  resumes_complete: boolean;
}

export interface HealthStatus {
  status: string;
  service: string;
  environment: string;
  database: string;
  database_latency_ms: number | null;
  database_error: string | null;
}

export interface DiscoveredJob {
  id: string;
  title: string;
  company_name: string;
  description: string;
  location: string | null;
  work_mode: string;
  employment_type: string;
  role_category: string | null;
  required_skills: string[];
  preferred_skills: string[];
  education_requirements: string[];
  graduation_year_min: number | null;
  graduation_year_max: number | null;
  min_cgpa: string | number | null;
  min_experience_years: number | null;
  max_experience_years: number | null;
  internship_duration_months: number | null;
  compensation_min: number | null;
  compensation_max: number | null;
  compensation_currency: string | null;
  compensation_period: string | null;
  posting_date: string | null;
  deadline: string | null;
  original_job_url: string;
  direct_apply_url: string | null;
  primary_source_platform: string;
  source_identifier: string | null;
  status: "DISCOVERED" | "ACTIVE" | "UPDATED" | "EXPIRED" | "CLOSED" | "REMOVED";
  first_discovered_at: string;
  last_seen_at: string;
  discovery_reason: string | null;
  matched_criteria: Record<string, unknown> | null;
  is_saved: boolean;
  is_dismissed: boolean;
}

export interface JobListResponse {
  items: DiscoveredJob[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface JobSourceItem {
  id: string;
  name: string;
  platform: string;
  board_identifier: string | null;
  base_url: string;
  is_enabled: boolean;
  respect_robots_txt: boolean;
  rate_limit_rpm: number;
  scan_frequency_minutes: number;
  health_status: string;
  consecutive_failures: number;
  last_scanned_at: string | null;
  next_scan_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobScanRunItem {
  id: string;
  job_source_id: string | null;
  user_id: string | null;
  trigger_type: string;
  status: string;
  celery_task_id: string | null;
  jobs_fetched: number;
  jobs_created: number;
  jobs_updated: number;
  jobs_deduplicated: number;
  jobs_expired_or_closed: number;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface ManualScanResponse {
  mode: "celery_queued" | "direct_sync";
  celery_task_id: string | null;
  sources_scanned: number;
  jobs_created: number;
  jobs_updated: number;
  jobs_deduplicated: number;
  jobs_expired_or_closed: number;
  personalized_matches: number;
  scan_runs: JobScanRunItem[];
}

export interface StructuredJobSkill {
  id: string;
  raw_mention: string;
  normalized_name: string;
  skill_type: string;
  category: string;
  requirement_type: "required" | "preferred" | "optional";
  confidence: string | number;
}

export interface StructuredJobRequirement {
  id: string;
  degree_requirements: string[];
  degree_status: string;
  graduation_year_min: number | null;
  graduation_year_max: number | null;
  graduation_year_status: string;
  min_cgpa: string | number | null;
  cgpa_status: string;
  min_experience_years: number | null;
  max_experience_years: number | null;
  experience_status: string;
  location_restrictions: string[];
  location_status: string;
  work_mode: string;
  internship_duration_months: number | null;
  internship_duration_status: string;
  hard_requirements: string[];
  preferred_summary: string[];
  confidence: string | number;
}

export interface StructuredJobData {
  id: string;
  discovered_job_id: string;
  model_version: string;
  taxonomy_version: string;
  extraction_status: string;
  normalized_title: string;
  company_name: string;
  location_extracted: string;
  work_mode_extracted: string;
  overall_confidence: string | number;
  cleaned_description: string;
  original_description: string;
  processed_at: string;
  requirements: StructuredJobRequirement | null;
  skills: StructuredJobSkill[];
  responsibilities: Array<{ id: string; order_index: number; description: string }>;
  qualifications: Array<{
    id: string;
    qualification_type: string;
    order_index: number;
    description: string;
  }>;
}

export interface RankedResumeMatch {
  resume_id: string;
  slot_number: number;
  title: string;
  rank: number;
  bi_encoder_score: number;
  cross_encoder_score: number | null;
  final_score_pct: number;
  model_version: string;
}

export interface RankThreeResumesResponse {
  job_id: string;
  job_title: string;
  company_name: string;
  active_resumes_evaluated: number;
  best_resume_id: string | null;
  best_score_pct: number | null;
  rankings: RankedResumeMatch[];
}

export interface EligibilityRuleCheck {
  criterion: string;
  status: "PASS" | "FAIL" | "UNKNOWN";
  required_value: string;
  candidate_value: string;
  reason: string;
}

export interface EligibilitySummary {
  status: "ELIGIBLE" | "INELIGIBLE" | "UNKNOWN";
  passed_rules: string[];
  failed_rules: string[];
  unknown_rules: string[];
  checks: EligibilityRuleCheck[];
}

export interface ResumeSuitabilityItem {
  resume_id: string;
  slot_number: number;
  resume_title: string;
  rank: number;
  predicted_class: number;
  predicted_label: string;
  effective_label: string;
  is_overridden_by_eligibility: boolean;
  eligibility: EligibilitySummary;
  calibrated_probabilities: Record<string, number>;
  confidence_score: number;
  suitability_score_pct: number;
  features: Record<string, number>;
  matched_required_skills: string[];
  missing_required_skills: string[];
  matched_preferred_skills: string[];
  strengths: string[];
  weaknesses: string[];
  model_version: string;
}

export interface JobRecommendationResponse {
  recommendation_id: string;
  discovered_job_id: string;
  job_title: string;
  company_name: string;
  recommended_resume_id: string | null;
  recommended_slot_number: number | null;
  recommended_resume_title: string | null;
  recommendation_status: "RECOMMENDED" | "ELIGIBLE_REVIEW_UNKNOWN" | "INELIGIBLE_ALL";
  eligibility_status: "ELIGIBLE" | "INELIGIBLE" | "UNKNOWN";
  suitability_label: string;
  suitability_score_pct: number;
  calibrated_probability: number;
  explanation_summary: string;
  strengths: string[];
  weaknesses: string[];
  missing_skills: string[];
  model_version_id: string;
  model_version: string;
  calibration_method: string;
  recommended_at: string;
  evaluations: ResumeSuitabilityItem[];
}

export interface RecommendationFeedbackResponse {
  id: string;
  is_useful: boolean;
  selected_resume_id: string | null;
  corrected_suitability_label: number | null;
  feedback_comment: string | null;
  is_verified: boolean;
  verification_status: string;
  created_at: string;
}

export interface KnowledgeDocumentItem {
  id: string;
  namespace: string;
  source_type: string;
  source_ref_id: string | null;
  title: string;
  r2_object_key: string | null;
  content_sha256: string;
  is_verified: boolean;
  index_version: number;
  chunk_count: number;
  created_at: string;
}

export interface KnowledgeBaseStatus {
  namespace: string;
  active_index_version: number;
  total_documents: number;
  total_chunks: number;
  faiss_artifact_uri: string | null;
  embedding_model: string | null;
  documents: KnowledgeDocumentItem[];
}

export interface AnswerSourceItem {
  id: string;
  knowledge_document_id: string | null;
  knowledge_chunk_id: string | null;
  source_type: string;
  source_title: string;
  source_snippet: string;
  similarity_score: number;
  rank_order: number;
}

export interface AnswerApprovalItem {
  id: string;
  decision: "APPROVED" | "REJECTED" | "EDITED";
  edited_text: string | null;
  reviewer_note: string | null;
  confirmed_sensitive: boolean;
  decided_at: string;
}

export interface GeneratedAnswerItem {
  id: string;
  question_id: string;
  discovered_job_id: string | null;
  question_text: string;
  question_category: string;
  namespace: string;
  answer_text: string;
  edited_answer_text: string | null;
  final_answer_text: string;
  approval_status: string;
  needs_user_input: boolean;
  missing_info_prompt: string | null;
  requires_confirmation: boolean;
  confirmation_reason: string | null;
  model_identifier: string;
  generation_timestamp: string;
  user_edited_at: string | null;
  sources: AnswerSourceItem[];
  approvals: AnswerApprovalItem[];
}

export interface ApplicationScreenshotItem {
  id: string;
  stage: string;
  file_path: string;
  page_url: string;
  captured_at: string;
}

export interface ApplicationAuditLogItem {
  id: string;
  step_name: string;
  step_status: string;
  details: Record<string, unknown>;
  logged_at: string;
}

export interface ApplicationRunItem {
  id: string;
  application_id: string | null;
  discovered_job_id: string;
  resume_id: string | null;
  mode: "assisted" | "automatic";
  platform_detected: string;
  application_url: string;
  final_url: string | null;
  status: string;
  is_authorized: boolean;
  user_approved_submission: boolean;
  approved_at: string | null;
  safety_block_type: string | null;
  safety_block_reason: string | null;
  detected_fields: Array<Record<string, unknown>>;
  field_mappings: Array<{
    field_id: string;
    label: string;
    field_type: string;
    mapped_value: string | boolean | null;
    source_kind: string;
    reason: string;
    required: boolean;
  }>;
  unresolved_questions: Array<{ field_id: string; label: string; reason: string }>;
  validation_errors: string[];
  submission_verified: boolean;
  submission_confirmation_text: string | null;
  submitted_at: string | null;
  verified_at: string | null;
  created_at: string;
  screenshots: ApplicationScreenshotItem[];
  audit_logs: ApplicationAuditLogItem[];
}

export interface TrackerScreenshotEvidence {
  id: string;
  stage: string;
  r2_object_key: string | null;
  file_path: string;
  page_url: string;
  captured_at: string;
}

export interface ApplicationTrackerItem {
  application_id: string;
  discovered_job_id: string | null;
  canonical_job_key: string | null;
  company_name: string;
  job_title: string;
  status: string;
  original_job_url: string | null;
  direct_apply_url: string | null;
  resume_id: string | null;
  resume_title: string | null;
  discovered_at: string | null;
  applied_at: string | null;
  last_completed_step: string | null;
  failure_reason: string | null;
  latest_run_id: string | null;
  platform_detected: string | null;
  unresolved_questions: Array<{ field_id: string; label: string; reason: string }>;
  safety_block_reason: string | null;
  confirmation_text: string | null;
  screenshots: TrackerScreenshotEvidence[];
}

export interface ApplicationTrackerResponse {
  items: ApplicationTrackerItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  status_counts: Record<string, number>;
}

export interface GmailStatus {
  connected: boolean;
  account_email: string | null;
  scopes: string[];
  oauth_configured: boolean;
}

export interface NotificationLogItem {
  id: string;
  application_id: string | null;
  application_run_id: string | null;
  event_type: string;
  recipient_email: string;
  subject: string;
  body_text: string;
  channel: string;
  delivery_status: string;
  gmail_message_id: string | null;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface MonitoringOverview {
  api_error_count: number;
  ml_inference_count: number;
  automation_failure_count: number;
  discovery_sources_total: number;
  discovery_sources_healthy: number;
  active_recommendation_model: string | null;
  workers: Array<{
    worker_name: string;
    task_name: string;
    status: string;
    processed_count: number;
    failure_count: number;
    last_error: string | null;
    last_heartbeat_at: string;
  }>;
  recent_events: Array<{
    id: string;
    category: string;
    severity: string;
    component: string;
    message: string;
    latency_ms: number | null;
    occurred_at: string;
  }>;
}
