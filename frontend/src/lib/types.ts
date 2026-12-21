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
