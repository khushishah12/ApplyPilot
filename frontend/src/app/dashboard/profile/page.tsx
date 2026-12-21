"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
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
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api, ApiError } from "@/lib/api";
import type { ComprehensiveProfile } from "@/lib/types";

export default function ProfilePage() {
  const [data, setData] = useState<ComprehensiveProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Core profile form state
  const [headline, setHeadline] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [summary, setSummary] = useState("");
  const [yearsOfExperience, setYearsOfExperience] = useState("");
  const [workAuthorization, setWorkAuthorization] = useState("");
  const [requiresSponsorship, setRequiresSponsorship] = useState(false);
  const [university, setUniversity] = useState("");
  const [degree, setDegree] = useState("");
  const [branch, setBranch] = useState("");
  const [graduationYear, setGraduationYear] = useState("");
  const [cgpa, setCgpa] = useState("");
  const [achievements, setAchievements] = useState<string[]>([]);
  const [achievementInput, setAchievementInput] = useState("");

  // Structured Entity creation drafts
  const [skillName, setSkillName] = useState("");
  const [skillProficiency, setSkillProficiency] = useState("advanced");

  const [eduInstitution, setEduInstitution] = useState("");
  const [eduDegree, setEduDegree] = useState("");
  const [eduBranch, setEduBranch] = useState("");
  const [eduGradYear, setEduGradYear] = useState("");
  const [eduCgpa, setEduCgpa] = useState("");

  const [expCompany, setExpCompany] = useState("");
  const [expTitle, setExpTitle] = useState("");
  const [expType, setExpType] = useState<"full_time" | "internship">("full_time");
  const [expStart, setExpStart] = useState("");
  const [expEnd, setExpEnd] = useState("");
  const [expDesc, setExpDesc] = useState("");

  const [projTitle, setProjTitle] = useState("");
  const [projStack, setProjStack] = useState("");
  const [projDesc, setProjDesc] = useState("");
  const [projUrl, setProjUrl] = useState("");

  const [certName, setCertName] = useState("");
  const [certIssuer, setCertIssuer] = useState("");
  const [certDate, setCertDate] = useState("");

  const hydrate = useCallback((res: ComprehensiveProfile) => {
    setData(res);
    const p = res.profile;
    setHeadline(p.headline || "");
    setPhone(p.phone || "");
    setLocation(p.location || "");
    setLinkedinUrl(p.linkedin_url || "");
    setGithubUrl(p.github_url || "");
    setPortfolioUrl(p.portfolio_url || "");
    setSummary(p.summary || "");
    setYearsOfExperience(
      p.years_of_experience != null ? String(p.years_of_experience) : ""
    );
    setWorkAuthorization(p.work_authorization || "");
    setRequiresSponsorship(Boolean(p.requires_sponsorship));
    setUniversity(p.university || "");
    setDegree(p.degree || "");
    setBranch(p.branch || "");
    setGraduationYear(
      p.graduation_year != null ? String(p.graduation_year) : ""
    );
    setCgpa(p.cgpa != null ? String(p.cgpa) : "");
    setAchievements(p.achievements || []);
  }, []);

  const refreshProfile = useCallback(async () => {
    const res = await api.getCompleteProfile();
    hydrate(res);
  }, [hydrate]);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await api.getCompleteProfile();
        if (active) hydrate(res);
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError ? err.detail : "Failed to load profile."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [hydrate]);

  async function handleSaveCoreProfile(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);

    const parsedYoe =
      yearsOfExperience.trim() === ""
        ? null
        : Number.parseInt(yearsOfExperience, 10);
    const parsedGrad =
      graduationYear.trim() === ""
        ? null
        : Number.parseInt(graduationYear, 10);
    const parsedCgpa =
      cgpa.trim() === "" ? null : Number.parseFloat(cgpa);

    try {
      await api.updateProfile({
        headline: headline.trim() || null,
        phone: phone.trim() || null,
        location: location.trim() || null,
        linkedin_url: linkedinUrl.trim() || null,
        github_url: githubUrl.trim() || null,
        portfolio_url: portfolioUrl.trim() || null,
        summary: summary.trim() || null,
        years_of_experience: Number.isNaN(parsedYoe as number) ? null : parsedYoe,
        skills: (data?.skills || []).map((s) => s.normalized_name),
        work_authorization: workAuthorization.trim() || null,
        requires_sponsorship: requiresSponsorship,
        university: university.trim() || null,
        degree: degree.trim() || null,
        branch: branch.trim() || null,
        graduation_year: Number.isNaN(parsedGrad as number) ? null : parsedGrad,
        cgpa: Number.isNaN(parsedCgpa as number) ? null : parsedCgpa,
        achievements,
        is_verified: data?.profile.is_verified ?? false,
      });
      await refreshProfile();
      setSuccess("Profile and academic details saved to Neon PostgreSQL.");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to save profile."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleProfileVerified() {
    if (!data) return;
    setError(null);
    try {
      await api.verifyProfile(!data.profile.is_verified);
      await refreshProfile();
      setSuccess(
        !data.profile.is_verified
          ? "Candidate profile marked as verified."
          : "Profile verification badge removed."
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to update verification.");
    }
  }

  async function handleAddSkill(e: React.FormEvent) {
    e.preventDefault();
    if (!skillName.trim()) return;
    setError(null);
    try {
      await api.createSkill({
        name: skillName.trim(),
        proficiency: skillProficiency,
        is_verified: true,
      });
      setSkillName("");
      await refreshProfile();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add skill.");
    }
  }

  async function handleAddEducation(e: React.FormEvent) {
    e.preventDefault();
    if (!eduInstitution.trim()) return;
    setError(null);
    try {
      await api.createEducation({
        institution: eduInstitution.trim(),
        degree: eduDegree.trim() || null,
        branch: eduBranch.trim() || null,
        graduation_year: eduGradYear ? Number.parseInt(eduGradYear, 10) : null,
        cgpa: eduCgpa ? Number.parseFloat(eduCgpa) : null,
        is_verified: true,
      });
      setEduInstitution("");
      setEduDegree("");
      setEduBranch("");
      setEduGradYear("");
      setEduCgpa("");
      await refreshProfile();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add education.");
    }
  }

  async function handleAddExperience(e: React.FormEvent) {
    e.preventDefault();
    if (!expCompany.trim() || !expTitle.trim()) return;
    setError(null);
    try {
      await api.createExperience({
        company: expCompany.trim(),
        title: expTitle.trim(),
        experience_type: expType,
        is_internship: expType === "internship",
        start_date: expStart.trim() || null,
        end_date: expEnd.trim() || null,
        description: expDesc.trim() || null,
        is_verified: true,
      });
      setExpCompany("");
      setExpTitle("");
      setExpStart("");
      setExpEnd("");
      setExpDesc("");
      await refreshProfile();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add experience.");
    }
  }

  async function handleAddProject(e: React.FormEvent) {
    e.preventDefault();
    if (!projTitle.trim()) return;
    setError(null);
    try {
      await api.createProject({
        title: projTitle.trim(),
        description: projDesc.trim() || null,
        tech_stack: projStack
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        project_url: projUrl.trim() || null,
        is_verified: true,
      });
      setProjTitle("");
      setProjStack("");
      setProjDesc("");
      setProjUrl("");
      await refreshProfile();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add project.");
    }
  }

  async function handleAddCertification(e: React.FormEvent) {
    e.preventDefault();
    if (!certName.trim()) return;
    setError(null);
    try {
      await api.createCertification({
        name: certName.trim(),
        issuer: certIssuer.trim() || null,
        issue_date: certDate.trim() || null,
        is_verified: true,
      });
      setCertName("");
      setCertIssuer("");
      setCertDate("");
      await refreshProfile();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add certification.");
    }
  }

  if (loading || !data) {
    return (
      <div className="py-12 text-center text-sm text-muted-foreground">
        Loading comprehensive candidate profile...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Candidate Profile & Verification
          </h1>
          <p className="text-sm text-muted-foreground">
            Edit extracted or manual details and verify accuracy across skills,
            education, projects, experience, and certifications.
          </p>
        </div>
        <Button
          variant={data.profile.is_verified ? "secondary" : "default"}
          onClick={() => void handleToggleProfileVerified()}
        >
          <ShieldCheck className="h-4 w-4" />
          {data.profile.is_verified ? "Profile Verified" : "Mark Profile Verified"}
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

      <Tabs defaultValue="core" className="space-y-6">
        <TabsList className="flex flex-wrap h-auto gap-1">
          <TabsTrigger value="core">Core & Academics</TabsTrigger>
          <TabsTrigger value="skills">
            Skills ({data.skills.length})
          </TabsTrigger>
          <TabsTrigger value="education">
            Education ({data.education.length})
          </TabsTrigger>
          <TabsTrigger value="experience">
            Experience & Internships ({data.experience.length})
          </TabsTrigger>
          <TabsTrigger value="projects">
            Projects ({data.projects.length})
          </TabsTrigger>
          <TabsTrigger value="certifications">
            Certifications ({data.certifications.length})
          </TabsTrigger>
        </TabsList>

        {/* Core & Academic Overview */}
        <TabsContent value="core">
          <form onSubmit={handleSaveCoreProfile} className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Identity, Academics & Links</CardTitle>
                <CardDescription>
                  Primary academic credentials, contact info, achievements, and
                  authorization.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="headline">Professional headline</Label>
                  <Input
                    id="headline"
                    placeholder="e.g., Final-Year CS Student • Backend & AI Systems"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="phone">Phone</Label>
                  <Input
                    id="phone"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="location">Location</Label>
                  <Input
                    id="location"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="university">Primary University</Label>
                  <Input
                    id="university"
                    value={university}
                    onChange={(e) => setUniversity(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="degree">Degree</Label>
                  <Input
                    id="degree"
                    placeholder="B.Tech / M.S."
                    value={degree}
                    onChange={(e) => setDegree(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="branch">Branch / Major</Label>
                  <Input
                    id="branch"
                    placeholder="Computer Science"
                    value={branch}
                    onChange={(e) => setBranch(e.target.value)}
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-2">
                    <Label htmlFor="grad_year">Graduation Year</Label>
                    <Input
                      id="grad_year"
                      type="number"
                      value={graduationYear}
                      onChange={(e) => setGraduationYear(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="cgpa">CGPA / GPA</Label>
                    <Input
                      id="cgpa"
                      type="number"
                      step="0.01"
                      value={cgpa}
                      onChange={(e) => setCgpa(e.target.value)}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="yoe">Years of experience</Label>
                  <Input
                    id="yoe"
                    type="number"
                    min={0}
                    max={70}
                    value={yearsOfExperience}
                    onChange={(e) => setYearsOfExperience(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="work_auth">Work authorization</Label>
                  <Input
                    id="work_auth"
                    value={workAuthorization}
                    onChange={(e) => setWorkAuthorization(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="linkedin">LinkedIn URL</Label>
                  <Input
                    id="linkedin"
                    type="url"
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="github">GitHub URL</Label>
                  <Input
                    id="github"
                    type="url"
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                  />
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="portfolio">Portfolio URL</Label>
                  <Input
                    id="portfolio"
                    type="url"
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                  />
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="summary">Summary</Label>
                  <Textarea
                    id="summary"
                    rows={3}
                    value={summary}
                    onChange={(e) => setSummary(e.target.value)}
                  />
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="ach_input">Achievements & Awards</Label>
                  <div className="flex gap-2">
                    <Input
                      id="ach_input"
                      placeholder="Add achievement or award..."
                      value={achievementInput}
                      onChange={(e) => setAchievementInput(e.target.value)}
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => {
                        const c = achievementInput.trim();
                        if (!c) return;
                        setAchievements((prev) => [...prev, c]);
                        setAchievementInput("");
                      }}
                    >
                      Add
                    </Button>
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {achievements.map((item) => (
                      <Badge key={item} variant="secondary" className="gap-1.5">
                        {item}
                        <button
                          type="button"
                          onClick={() =>
                            setAchievements((prev) =>
                              prev.filter((a) => a !== item)
                            )
                          }
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </Badge>
                    ))}
                  </div>
                </div>
                <div className="flex items-center justify-between rounded-lg border p-3.5 sm:col-span-2">
                  <div>
                    <p className="text-sm font-medium">Requires visa sponsorship</p>
                  </div>
                  <Switch
                    checked={requiresSponsorship}
                    onCheckedChange={setRequiresSponsorship}
                  />
                </div>
              </CardContent>
            </Card>
            <div className="flex justify-end">
              <Button type="submit" disabled={saving}>
                <Save className="h-4 w-4" />
                {saving ? "Saving..." : "Save core profile"}
              </Button>
            </div>
          </form>
        </TabsContent>

        {/* Normalized Skills */}
        <TabsContent value="skills" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Skills & Technical Tools</CardTitle>
              <CardDescription>
                Normalized via ApplyPilot taxonomy. Review resume-parsed skills
                and confirm accuracy.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={handleAddSkill} className="flex flex-wrap gap-2">
                <Input
                  className="flex-1 min-w-[200px]"
                  placeholder="Add skill or tool (e.g., postgres, react, docker)..."
                  value={skillName}
                  onChange={(e) => setSkillName(e.target.value)}
                />
                <select
                  value={skillProficiency}
                  onChange={(e) => setSkillProficiency(e.target.value)}
                  className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                  <option value="expert">Expert</option>
                </select>
                <Button type="submit">
                  <Plus className="h-4 w-4" />
                  Add Skill
                </Button>
              </form>

              <div className="grid gap-2 sm:grid-cols-2">
                {data.skills.map((skill) => (
                  <div
                    key={skill.id}
                    className="flex items-center justify-between rounded-lg border p-3 text-sm"
                  >
                    <div>
                      <p className="font-medium">{skill.normalized_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {skill.category} • {skill.source}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant={skill.is_verified ? "secondary" : "outline"}
                        onClick={() =>
                          void api
                            .updateSkill(skill.id, {
                              is_verified: !skill.is_verified,
                            })
                            .then(refreshProfile)
                        }
                      >
                        {skill.is_verified ? "Verified" : "Verify"}
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() =>
                          void api.deleteSkill(skill.id).then(refreshProfile)
                        }
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Education */}
        <TabsContent value="education" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Education History</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form
                onSubmit={handleAddEducation}
                className="grid gap-3 rounded-lg border bg-slate-50 p-4 sm:grid-cols-5"
              >
                <Input
                  className="sm:col-span-2"
                  placeholder="University / Institution"
                  value={eduInstitution}
                  onChange={(e) => setEduInstitution(e.target.value)}
                  required
                />
                <Input
                  placeholder="Degree (B.Tech)"
                  value={eduDegree}
                  onChange={(e) => setEduDegree(e.target.value)}
                />
                <Input
                  placeholder="Branch"
                  value={eduBranch}
                  onChange={(e) => setEduBranch(e.target.value)}
                />
                <div className="flex gap-2">
                  <Input
                    type="number"
                    placeholder="Year"
                    value={eduGradYear}
                    onChange={(e) => setEduGradYear(e.target.value)}
                  />
                  <Input
                    type="number"
                    step="0.01"
                    placeholder="CGPA"
                    value={eduCgpa}
                    onChange={(e) => setEduCgpa(e.target.value)}
                  />
                </div>
                <Button type="submit" className="sm:col-span-5 sm:justify-self-end">
                  <Plus className="h-4 w-4" />
                  Add Education
                </Button>
              </form>

              {data.education.map((edu) => (
                <div
                  key={edu.id}
                  className="flex items-center justify-between rounded-lg border p-3.5"
                >
                  <div>
                    <p className="font-medium">{edu.institution}</p>
                    <p className="text-xs text-muted-foreground">
                      {[edu.degree, edu.branch, edu.graduation_year]
                        .filter(Boolean)
                        .join(" • ")}
                      {edu.cgpa != null ? ` • CGPA ${edu.cgpa}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={edu.is_verified ? "secondary" : "outline"}
                      onClick={() =>
                        void api
                          .updateEducation(edu.id, {
                            is_verified: !edu.is_verified,
                          })
                          .then(refreshProfile)
                      }
                    >
                      {edu.is_verified ? "Verified" : "Verify"}
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        void api.deleteEducation(edu.id).then(refreshProfile)
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Experience & Internships */}
        <TabsContent value="experience" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Work Experience & Internships</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form
                onSubmit={handleAddExperience}
                className="grid gap-3 rounded-lg border bg-slate-50 p-4 sm:grid-cols-2"
              >
                <Input
                  placeholder="Role Title"
                  value={expTitle}
                  onChange={(e) => setExpTitle(e.target.value)}
                  required
                />
                <Input
                  placeholder="Company / Organization"
                  value={expCompany}
                  onChange={(e) => setExpCompany(e.target.value)}
                  required
                />
                <select
                  value={expType}
                  onChange={(e) =>
                    setExpType(e.target.value as "full_time" | "internship")
                  }
                  className="h-9 rounded-md border border-input bg-white px-3 text-sm"
                >
                  <option value="full_time">Full-Time</option>
                  <option value="internship">Internship</option>
                </select>
                <div className="flex gap-2">
                  <Input
                    placeholder="Start (e.g., May 2025)"
                    value={expStart}
                    onChange={(e) => setExpStart(e.target.value)}
                  />
                  <Input
                    placeholder="End (e.g., Present)"
                    value={expEnd}
                    onChange={(e) => setExpEnd(e.target.value)}
                  />
                </div>
                <Textarea
                  className="sm:col-span-2 bg-white"
                  rows={2}
                  placeholder="Key responsibilities and impact..."
                  value={expDesc}
                  onChange={(e) => setExpDesc(e.target.value)}
                />
                <Button type="submit" className="sm:col-span-2 sm:justify-self-end">
                  <Plus className="h-4 w-4" />
                  Add Experience
                </Button>
              </form>

              {data.experience.map((exp) => (
                <div
                  key={exp.id}
                  className="flex items-start justify-between gap-3 rounded-lg border p-3.5"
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
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={exp.is_verified ? "secondary" : "outline"}
                      onClick={() =>
                        void api
                          .updateExperience(exp.id, {
                            is_verified: !exp.is_verified,
                          })
                          .then(refreshProfile)
                      }
                    >
                      {exp.is_verified ? "Verified" : "Verify"}
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        void api.deleteExperience(exp.id).then(refreshProfile)
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Projects */}
        <TabsContent value="projects" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Projects</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form
                onSubmit={handleAddProject}
                className="grid gap-3 rounded-lg border bg-slate-50 p-4 sm:grid-cols-2"
              >
                <Input
                  placeholder="Project Title"
                  value={projTitle}
                  onChange={(e) => setProjTitle(e.target.value)}
                  required
                />
                <Input
                  placeholder="Tech Stack (comma-separated)"
                  value={projStack}
                  onChange={(e) => setProjStack(e.target.value)}
                />
                <Input
                  className="sm:col-span-2 bg-white"
                  type="url"
                  placeholder="Project / Demo URL (optional)"
                  value={projUrl}
                  onChange={(e) => setProjUrl(e.target.value)}
                />
                <Textarea
                  className="sm:col-span-2 bg-white"
                  rows={2}
                  placeholder="Project summary..."
                  value={projDesc}
                  onChange={(e) => setProjDesc(e.target.value)}
                />
                <Button type="submit" className="sm:col-span-2 sm:justify-self-end">
                  <Plus className="h-4 w-4" />
                  Add Project
                </Button>
              </form>

              {data.projects.map((proj) => (
                <div
                  key={proj.id}
                  className="flex items-start justify-between gap-3 rounded-lg border p-3.5"
                >
                  <div>
                    <p className="font-medium">{proj.title}</p>
                    {proj.description && (
                      <p className="text-xs text-slate-600">{proj.description}</p>
                    )}
                    {proj.tech_stack.length > 0 && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        {proj.tech_stack.join(", ")}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={proj.is_verified ? "secondary" : "outline"}
                      onClick={() =>
                        void api
                          .updateProject(proj.id, {
                            is_verified: !proj.is_verified,
                          })
                          .then(refreshProfile)
                      }
                    >
                      {proj.is_verified ? "Verified" : "Verify"}
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        void api.deleteProject(proj.id).then(refreshProfile)
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Certifications */}
        <TabsContent value="certifications" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Certifications</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form
                onSubmit={handleAddCertification}
                className="grid gap-3 rounded-lg border bg-slate-50 p-4 sm:grid-cols-3"
              >
                <Input
                  placeholder="Certification Name"
                  value={certName}
                  onChange={(e) => setCertName(e.target.value)}
                  required
                />
                <Input
                  placeholder="Issuer (e.g., AWS, Coursera)"
                  value={certIssuer}
                  onChange={(e) => setCertIssuer(e.target.value)}
                />
                <Input
                  placeholder="Issue Date (e.g., 2026)"
                  value={certDate}
                  onChange={(e) => setCertDate(e.target.value)}
                />
                <Button type="submit" className="sm:col-span-3 sm:justify-self-end">
                  <Plus className="h-4 w-4" />
                  Add Certification
                </Button>
              </form>

              {data.certifications.map((cert) => (
                <div
                  key={cert.id}
                  className="flex items-center justify-between rounded-lg border p-3.5"
                >
                  <div>
                    <p className="font-medium">{cert.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {[cert.issuer, cert.issue_date].filter(Boolean).join(" • ")}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant={cert.is_verified ? "secondary" : "outline"}
                      onClick={() =>
                        void api
                          .updateCertification(cert.id, {
                            is_verified: !cert.is_verified,
                          })
                          .then(refreshProfile)
                      }
                    >
                      {cert.is_verified ? "Verified" : "Verify"}
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() =>
                        void api.deleteCertification(cert.id).then(refreshProfile)
                      }
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
