"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Circle,
  Database,
  FileText,
  Send,
  ShieldCheck,
  UserCheck,
} from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { api } from "@/lib/api";
import type { ComprehensiveProfile, HealthStatus } from "@/lib/types";

export default function DashboardOverviewPage() {
  const { user } = useAuth();
  const [complete, setComplete] = useState<ComprehensiveProfile | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    let active = true;
    async function loadOverview() {
      const [completeRes, healthRes] = await Promise.allSettled([
        api.getCompleteProfile(),
        api.health(),
      ]);
      if (!active) return;
      if (completeRes.status === "fulfilled") setComplete(completeRes.value);
      if (healthRes.status === "fulfilled") setHealth(healthRes.value);
    }
    void loadOverview();
    return () => {
      active = false;
    };
  }, []);

  const profile = complete?.profile;
  const prefs = complete?.preferences;
  const activeResumes = complete?.active_resume_count ?? 0;
  const resumesComplete = complete?.resumes_complete ?? false;
  const verifiedSkillsCount =
    complete?.skills.filter((s) => s.is_verified).length ?? 0;
  const totalSkillsCount = complete?.skills.length ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Welcome back, {user?.full_name || "Candidate"}
          </h1>
          <p className="text-sm text-muted-foreground">
            Manage your 3 active resumes in Cloudflare R2, review extracted
            fields, and verify your Neon PostgreSQL profile.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link href="/dashboard/resumes">Manage 3 resumes</Link>
          </Button>
          <Button asChild>
            <Link href="/dashboard/profile">
              Verify profile
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      </div>

      {/* Summary Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Database Status</span>
              <Database className="h-4 w-4 text-emerald-600" />
            </CardDescription>
            <CardTitle className="text-xl">
              {health?.database === "connected"
                ? "Neon Connected"
                : health
                ? "Disconnected"
                : "Checking..."}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {health?.database_latency_ms != null
              ? `Roundtrip latency: ${health.database_latency_ms} ms`
              : "Serverless PostgreSQL pooler"}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Active Resumes</span>
              <FileText className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-xl">{activeResumes} / 3 Slots</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {resumesComplete
              ? "All 3 resume slots active in R2"
              : `${3 - activeResumes} slot(s) remaining`}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Profile Verification</span>
              <ShieldCheck className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-xl">
              {profile?.is_verified ? "Verified" : "Pending Review"}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {verifiedSkillsCount}/{totalSkillsCount} skills verified
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Targeting Rules</span>
              <UserCheck className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-xl">
              {prefs?.target_roles.length ?? 0} Roles
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {prefs?.remote_preference ?? "hybrid"} • Limit{" "}
            {prefs?.daily_application_limit ?? 10}/day
          </CardContent>
        </Card>
      </div>

      {/* Onboarding & Roadmap */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Phase 2 Readiness Checklist</CardTitle>
            <CardDescription>
              Upload 3 tailored resumes, inspect spaCy extractions, and mark
              your profile information verified.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3.5">
            <div className="flex items-start justify-between gap-4 rounded-lg border p-3.5">
              <div className="flex items-start gap-3">
                {resumesComplete ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-600" />
                ) : (
                  <Circle className="mt-0.5 h-5 w-5 text-slate-300" />
                )}
                <div>
                  <p className="text-sm font-medium">
                    3 Active Resumes ({activeResumes}/3)
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Upload PDF/DOCX versions stored securely in Cloudflare R2.
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link href="/dashboard/resumes">
                  {resumesComplete ? "Manage" : "Upload"}
                </Link>
              </Button>
            </div>

            <div className="flex items-start justify-between gap-4 rounded-lg border p-3.5">
              <div className="flex items-start gap-3">
                {profile?.is_verified ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-600" />
                ) : (
                  <Circle className="mt-0.5 h-5 w-5 text-slate-300" />
                )}
                <div>
                  <p className="text-sm font-medium">
                    Profile, Academics & Verified Entities
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {complete?.education.length ?? 0} education •{" "}
                    {complete?.experience.length ?? 0} experience •{" "}
                    {complete?.projects.length ?? 0} projects •{" "}
                    {complete?.certifications.length ?? 0} certs
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link href="/dashboard/profile">
                  {profile?.is_verified ? "Verified" : "Review"}
                </Link>
              </Button>
            </div>

            <div className="flex items-start justify-between gap-4 rounded-lg border p-3.5">
              <div className="flex items-start gap-3">
                {(prefs?.target_roles.length ?? 0) > 0 ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-600" />
                ) : (
                  <Circle className="mt-0.5 h-5 w-5 text-slate-300" />
                )}
                <div>
                  <p className="text-sm font-medium">
                    Job, Internship & Stipend Preferences
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Configure salary, expected stipend, and internship duration.
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm" asChild>
                <Link href="/dashboard/settings">Configure</Link>
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Upcoming Platform Modules</CardTitle>
            <CardDescription>
              Verified profile & 3-resume data powers Phases 3 and 4.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link
              href="/dashboard/jobs"
              className="flex items-center justify-between rounded-lg border p-3.5 transition-colors hover:bg-slate-50"
            >
              <div className="flex items-center gap-3">
                <Briefcase className="h-5 w-5 text-primary" />
                <div>
                  <p className="text-sm font-medium">
                    Autonomous Job Discovery & ML Scoring
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Multi-source job aggregation ranked against your 3 resumes.
                  </p>
                </div>
              </div>
              <Badge variant="secondary">Phase 3</Badge>
            </Link>

            <Link
              href="/dashboard/applications"
              className="flex items-center justify-between rounded-lg border p-3.5 transition-colors hover:bg-slate-50"
            >
              <div className="flex items-center gap-3">
                <Send className="h-5 w-5 text-primary" />
                <div>
                  <p className="text-sm font-medium">
                    Application Execution & Pipeline Tracker
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Automated browser submissions with Celery worker telemetry.
                  </p>
                </div>
              </div>
              <Badge variant="secondary">Phase 4</Badge>
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
