import { Bot, Clock, Send, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const PIPELINE_STAGES = [
  { label: "Saved", count: 0 },
  { label: "Queued", count: 0 },
  { label: "Applied", count: 0 },
  { label: "Interviewing", count: 0 },
];

export default function ApplicationsPlaceholderPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Application Tracking
          </h1>
          <p className="text-sm text-muted-foreground">
            Monitor queued, automated, and active job applications end to end.
          </p>
        </div>
        <Badge variant="secondary">Phase 4 Roadmap</Badge>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {PIPELINE_STAGES.map((stage) => (
          <Card key={stage.label}>
            <CardHeader className="pb-2">
              <CardDescription>{stage.label}</CardDescription>
              <CardTitle className="text-2xl">{stage.count}</CardTitle>
            </CardHeader>
          </Card>
        ))}
      </div>

      <Card className="border-dashed">
        <CardContent className="flex flex-col items-center justify-center py-14 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <Send className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">
            Autonomous application execution arrives in Phase 4
          </h2>
          <p className="mt-2 max-w-lg text-sm text-muted-foreground">
            The <code className="rounded bg-slate-100 px-1 py-0.5">applications</code>{" "}
            schema is ready in Neon PostgreSQL. Browser workers, Celery queues,
            and submission telemetry will populate this tracker in later phases.
          </p>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Bot className="h-4 w-4 text-primary" />
              Browser Agents
            </CardTitle>
            <CardDescription>
              Modular Playwright workers inside `automation/` execute ATS flows.
            </CardDescription>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Clock className="h-4 w-4 text-primary" />
              Celery + Redis Queue
            </CardTitle>
            <CardDescription>
              Rate-limited background dispatching respecting daily user caps.
            </CardDescription>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Full Audit Trail
            </CardTitle>
            <CardDescription>
              Every submission links to the exact `resume_id` and timestamp.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    </div>
  );
}
