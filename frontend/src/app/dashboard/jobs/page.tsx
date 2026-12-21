import { Briefcase, Filter, Radar, Sparkles } from "lucide-react";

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

export default function JobDiscoveryPlaceholderPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Job Discovery
          </h1>
          <p className="text-sm text-muted-foreground">
            Autonomous multi-board job discovery and semantic ML fit scoring.
          </p>
        </div>
        <Badge variant="secondary">Phase 3 Roadmap</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Discovery Feed Preview</CardTitle>
          <CardDescription>
            Role filters and match thresholds are already persisted in your
            Settings. Discovery connectors in{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5">automation/</code>{" "}
            and scoring models in{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5">ml/</code> will
            populate this feed in Phase 3.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex flex-col gap-3 sm:flex-row">
            <Input
              disabled
              placeholder="Search discovered roles, companies, or skills..."
            />
            <Button variant="outline" disabled>
              <Filter className="h-4 w-4" />
              Filters
            </Button>
          </div>

          <div className="flex flex-col items-center justify-center rounded-xl border border-dashed py-12 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Radar className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-base font-semibold text-slate-900">
              No live job connectors active in Phase 1
            </h2>
            <p className="mt-1.5 max-w-md text-sm text-muted-foreground">
              Configure your target roles, preferred locations, and match
              threshold in Settings so discovery workers can start immediately
              once enabled.
            </p>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-primary" />
              Explainable Fit Scoring
            </CardTitle>
            <CardDescription>
              Each job receives a 0–100 semantic compatibility score compared
              against your configured `match_threshold`.
            </CardDescription>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Briefcase className="h-4 w-4 text-primary" />
              Deduplicated Pipeline
            </CardTitle>
            <CardDescription>
              Partial unique constraints on `(user_id, job_url)` prevent
              duplicate applications across boards.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    </div>
  );
}
