import Link from "next/link";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Database,
  Layers,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";

import { BrandLogo } from "@/components/brand-logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const CAPABILITIES = [
  {
    icon: Target,
    title: "Structured Candidate Graph",
    description:
      "Persist your skills, work authorization, compensation floor, and excluded companies inside a unified Neon PostgreSQL profile.",
    status: "Live in Phase 1",
  },
  {
    icon: Sparkles,
    title: "AI Resume & Match Scoring",
    description:
      "Semantic matching between tailored resumes and job descriptions with transparent fit scores before applying.",
    status: "Coming Phase 2–3",
  },
  {
    icon: Bot,
    title: "Controlled Browser Execution",
    description:
      "Autonomous ATS form-filling agents with strict daily limits, human-in-the-loop thresholds, and audit trails.",
    status: "Coming Phase 4",
  },
  {
    icon: ShieldCheck,
    title: "Security-First Architecture",
    description:
      "Bcrypt password hashing, signed JWT sessions, strict Pydantic validation, and SSL-enforced serverless persistence.",
    status: "Live in Phase 1",
  },
];

const ARCHITECTURE_PILLARS = [
  { label: "Frontend", value: "Next.js App Router + TypeScript + shadcn/ui" },
  { label: "API Layer", value: "FastAPI + Pydantic v2 + JWT Auth" },
  { label: "Database", value: "Neon Serverless PostgreSQL + SQLAlchemy 2.x" },
  { label: "Async Roadmap", value: "Redis + Celery + Playwright Automation" },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 via-white to-slate-50">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b bg-white/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
          <div className="flex items-center gap-3">
            <Button variant="ghost" asChild>
              <Link href="/login">Sign in</Link>
            </Button>
            <Button asChild>
              <Link href="/register">
                Get started
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-6xl px-4 pb-16 pt-20 sm:px-6 lg:pt-24">
        <div className="mx-auto max-w-3xl text-center">
          <Badge variant="secondary" className="mb-4 px-3 py-1">
            Phase 1 Foundation • Neon PostgreSQL + FastAPI
          </Badge>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
            Autonomous job discovery,{" "}
            <span className="text-primary">engineered for precision.</span>
          </h1>
          <p className="mt-6 text-lg leading-relaxed text-slate-600">
            ApplyPilot unifies candidate profiling, targeting guardrails, AI
            match scoring, and automated application tracking into one modular
            command center.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Button size="lg" asChild>
              <Link href="/register">
                Create candidate account
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="/login">Sign in to dashboard</Link>
            </Button>
          </div>
        </div>

        {/* Architecture Strip */}
        <div className="mt-16 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {ARCHITECTURE_PILLARS.map((item) => (
            <div
              key={item.label}
              className="rounded-xl border bg-white p-4 shadow-sm"
            >
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                {item.label}
              </p>
              <p className="mt-1 text-sm font-medium text-slate-800">
                {item.value}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="mb-10 flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Modular platform architecture
            </h2>
            <p className="mt-2 text-slate-600">
              Clean separation across frontend, API, ML matching, and browser
              automation.
            </p>
          </div>
          <div className="flex items-center gap-2 text-sm text-slate-600">
            <Database className="h-4 w-4 text-emerald-600" />
            <span>Neon Serverless PostgreSQL primary store</span>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            const live = cap.status.startsWith("Live");
            return (
              <Card key={cap.title} className="border-slate-200/80">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                      <Icon className="h-5 w-5" />
                    </div>
                    <Badge variant={live ? "success" : "secondary"}>
                      {cap.status}
                    </Badge>
                  </div>
                  <CardTitle className="pt-3 text-lg">{cap.title}</CardTitle>
                  <CardDescription className="text-sm leading-relaxed">
                    {cap.description}
                  </CardDescription>
                </CardHeader>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Phase 1 Checklist */}
      <section className="mx-auto max-w-6xl px-4 pb-24 pt-6 sm:px-6">
        <Card className="border-slate-200 bg-slate-900 text-slate-50">
          <CardContent className="flex flex-col justify-between gap-8 p-8 md:flex-row md:items-center">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-300">
                <Layers className="h-4 w-4" />
                Ready in Phase 1
              </div>
              <h3 className="text-2xl font-bold">
                Start configuring your candidate profile today
              </h3>
              <ul className="grid gap-2 text-sm text-slate-300 sm:grid-cols-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  JWT authentication & account security
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Full candidate profile persistence
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Targeting & auto-apply guardrails
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  Neon pooled + direct Alembic schema
                </li>
              </ul>
            </div>
            <div className="shrink-0">
              <Button size="lg" variant="secondary" asChild>
                <Link href="/register">
                  Launch ApplyPilot
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
