"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, KeyRound, Save } from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
import { api, ApiError } from "@/lib/api";
import type { RemotePreference } from "@/lib/types";

function parseCsvList(raw: string): string[] {
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const [loading, setLoading] = useState(true);

  // Preferences state
  const [targetRoles, setTargetRoles] = useState("");
  const [preferredLocations, setPreferredLocations] = useState("");
  const [remotePreference, setRemotePreference] =
    useState<RemotePreference>("hybrid");
  const [employmentTypes, setEmploymentTypes] = useState("full_time");
  const [minSalary, setMinSalary] = useState("");
  const [expectedStipend, setExpectedStipend] = useState("");
  const [salaryCurrency, setSalaryCurrency] = useState("USD");
  const [internshipAvailability, setInternshipAvailability] = useState("");
  const [internshipDuration, setInternshipDuration] = useState("");
  const [experienceLevels, setExperienceLevels] = useState("");
  const [excludedCompanies, setExcludedCompanies] = useState("");
  const [autoApplyEnabled, setAutoApplyEnabled] = useState(false);
  const [dailyLimit, setDailyLimit] = useState("10");
  const [matchThreshold, setMatchThreshold] = useState("75");

  const [prefsSaving, setPrefsSaving] = useState(false);
  const [prefsError, setPrefsError] = useState<string | null>(null);
  const [prefsSuccess, setPrefsSuccess] = useState<string | null>(null);

  // Account & Security state
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [accountSaving, setAccountSaving] = useState(false);
  const [accountMsg, setAccountMsg] = useState<string | null>(null);
  const [accountErr, setAccountErr] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwSaving, setPwSaving] = useState(false);
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  useEffect(() => {
    if (user?.full_name) {
      setFullName(user.full_name);
    }
  }, [user?.full_name]);

  useEffect(() => {
    let active = true;
    async function fetchPrefs() {
      try {
        const prefs = await api.getPreferences();
        if (!active) return;
        setTargetRoles(prefs.target_roles.join(", "));
        setPreferredLocations(prefs.preferred_locations.join(", "));
        setRemotePreference(prefs.remote_preference);
        setEmploymentTypes(prefs.employment_types.join(", "));
        setMinSalary(prefs.min_salary != null ? String(prefs.min_salary) : "");
        setExpectedStipend(
          prefs.expected_stipend != null ? String(prefs.expected_stipend) : ""
        );
        setSalaryCurrency(prefs.salary_currency || "USD");
        setInternshipAvailability(prefs.internship_availability || "");
        setInternshipDuration(
          prefs.internship_duration_months != null
            ? String(prefs.internship_duration_months)
            : ""
        );
        setExperienceLevels(prefs.experience_levels.join(", "));
        setExcludedCompanies(prefs.excluded_companies.join(", "));
        setAutoApplyEnabled(prefs.auto_apply_enabled);
        setDailyLimit(String(prefs.daily_application_limit));
        setMatchThreshold(String(prefs.match_threshold));
      } catch (err) {
        if (!active) return;
        setPrefsError(
          err instanceof ApiError
            ? err.detail
            : "Failed to load application preferences."
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void fetchPrefs();
    return () => {
      active = false;
    };
  }, []);

  async function handleSavePreferences(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setPrefsError(null);
    setPrefsSuccess(null);
    setPrefsSaving(true);

    const parsedSalary =
      minSalary.trim() === "" ? null : Number.parseInt(minSalary, 10);
    const parsedStipend =
      expectedStipend.trim() === ""
        ? null
        : Number.parseInt(expectedStipend, 10);
    const parsedDuration =
      internshipDuration.trim() === ""
        ? null
        : Number.parseInt(internshipDuration, 10);

    try {
      await api.updatePreferences({
        target_roles: parseCsvList(targetRoles),
        preferred_locations: parseCsvList(preferredLocations),
        remote_preference: remotePreference,
        employment_types: parseCsvList(employmentTypes),
        min_salary: Number.isNaN(parsedSalary as number) ? null : parsedSalary,
        expected_stipend: Number.isNaN(parsedStipend as number)
          ? null
          : parsedStipend,
        salary_currency: salaryCurrency.trim().toUpperCase() || "USD",
        internship_availability: internshipAvailability.trim() || null,
        internship_duration_months: Number.isNaN(parsedDuration as number)
          ? null
          : parsedDuration,
        experience_levels: parseCsvList(experienceLevels),
        excluded_companies: parseCsvList(excludedCompanies),
        auto_apply_enabled: autoApplyEnabled,
        daily_application_limit: Math.max(
          1,
          Math.min(200, Number.parseInt(dailyLimit, 10) || 10)
        ),
        match_threshold: Math.max(
          0,
          Math.min(100, Number.parseInt(matchThreshold, 10) || 75)
        ),
      });
      setPrefsSuccess("Application preferences saved to Neon PostgreSQL.");
    } catch (err) {
      setPrefsError(
        err instanceof ApiError
          ? err.detail
          : "Failed to save application preferences."
      );
    } finally {
      setPrefsSaving(false);
    }
  }

  async function handleSaveAccount(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setAccountMsg(null);
    setAccountErr(null);
    setAccountSaving(true);
    try {
      await api.updateMe({ full_name: fullName.trim() });
      await refreshUser();
      setAccountMsg("Account details updated.");
    } catch (err) {
      setAccountErr(
        err instanceof ApiError ? err.detail : "Failed to update account."
      );
    } finally {
      setAccountSaving(false);
    }
  }

  async function handleChangePassword(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setPwMsg(null);
    setPwErr(null);
    setPwSaving(true);
    try {
      const res = await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setPwMsg(res.message);
    } catch (err) {
      setPwErr(
        err instanceof ApiError ? err.detail : "Failed to update password."
      );
    } finally {
      setPwSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="py-12 text-center text-sm text-muted-foreground">
        Loading settings...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Settings
        </h1>
        <p className="text-sm text-muted-foreground">
          Configure job targeting, automation safety guardrails, and account
          security.
        </p>
      </div>

      <Tabs defaultValue="preferences" className="space-y-6">
        <TabsList>
          <TabsTrigger value="preferences">Application Preferences</TabsTrigger>
          <TabsTrigger value="account">Account & Security</TabsTrigger>
        </TabsList>

        <TabsContent value="preferences">
          <form onSubmit={handleSavePreferences} className="space-y-6">
            {prefsError && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" />
                <AlertDescription>{prefsError}</AlertDescription>
              </Alert>
            )}
            {prefsSuccess && (
              <Alert variant="success">
                <CheckCircle2 className="h-4 w-4" />
                <AlertDescription>{prefsSuccess}</AlertDescription>
              </Alert>
            )}

            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Job Targeting</CardTitle>
                <CardDescription>
                  Comma-separated values used to filter discovered roles.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="target_roles">Target roles</Label>
                  <Input
                    id="target_roles"
                    placeholder="Senior Backend Engineer, Staff Software Engineer, Platform Engineer"
                    value={targetRoles}
                    onChange={(e) => setTargetRoles(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="preferred_locations">
                    Preferred locations
                  </Label>
                  <Input
                    id="preferred_locations"
                    placeholder="Remote, New York, San Francisco"
                    value={preferredLocations}
                    onChange={(e) => setPreferredLocations(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="remote_pref">Work mode preference</Label>
                  <select
                    id="remote_pref"
                    value={remotePreference}
                    onChange={(e) =>
                      setRemotePreference(e.target.value as RemotePreference)
                    }
                    className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <option value="remote">Remote only</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="onsite">On-site</option>
                    <option value="any">Any</option>
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="employment_types">Employment types</Label>
                  <Input
                    id="employment_types"
                    placeholder="full_time, contract"
                    value={employmentTypes}
                    onChange={(e) => setEmploymentTypes(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="experience_levels">Experience levels</Label>
                  <Input
                    id="experience_levels"
                    placeholder="mid, senior, staff"
                    value={experienceLevels}
                    onChange={(e) => setExperienceLevels(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="min_salary">Minimum base salary</Label>
                  <Input
                    id="min_salary"
                    type="number"
                    min={0}
                    placeholder="150000"
                    value={minSalary}
                    onChange={(e) => setMinSalary(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="expected_stipend">Expected monthly stipend</Label>
                  <Input
                    id="expected_stipend"
                    type="number"
                    min={0}
                    placeholder="3000"
                    value={expectedStipend}
                    onChange={(e) => setExpectedStipend(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="salary_currency">Salary currency</Label>
                  <Input
                    id="salary_currency"
                    maxLength={10}
                    placeholder="USD"
                    value={salaryCurrency}
                    onChange={(e) => setSalaryCurrency(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="internship_avail">Internship availability</Label>
                  <Input
                    id="internship_avail"
                    placeholder="e.g., Immediate, Summer 2027"
                    value={internshipAvailability}
                    onChange={(e) => setInternshipAvailability(e.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="internship_dur">Internship duration (months)</Label>
                  <Input
                    id="internship_dur"
                    type="number"
                    min={1}
                    max={36}
                    placeholder="6"
                    value={internshipDuration}
                    onChange={(e) => setInternshipDuration(e.target.value)}
                  />
                </div>

                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="excluded_companies">Excluded companies</Label>
                  <Input
                    id="excluded_companies"
                    placeholder="Companies to skip during automated discovery"
                    value={excludedCompanies}
                    onChange={(e) => setExcludedCompanies(e.target.value)}
                  />
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Automation Guardrails</CardTitle>
                <CardDescription>
                  Safety boundaries enforced before autonomous applications are
                  submitted in later phases.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between rounded-lg border p-3.5">
                  <div>
                    <p className="text-sm font-medium">
                      Enable autonomous apply (Phase 4)
                    </p>
                    <p className="text-xs text-muted-foreground">
                      When enabled, future workers may auto-submit jobs above
                      your match threshold.
                    </p>
                  </div>
                  <Switch
                    checked={autoApplyEnabled}
                    onCheckedChange={setAutoApplyEnabled}
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="daily_limit">
                      Daily application limit (1–200)
                    </Label>
                    <Input
                      id="daily_limit"
                      type="number"
                      min={1}
                      max={200}
                      value={dailyLimit}
                      onChange={(e) => setDailyLimit(e.target.value)}
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="match_threshold">
                      Minimum match threshold (0–100%)
                    </Label>
                    <Input
                      id="match_threshold"
                      type="number"
                      min={0}
                      max={100}
                      value={matchThreshold}
                      onChange={(e) => setMatchThreshold(e.target.value)}
                    />
                  </div>
                </div>
              </CardContent>
            </Card>

            <div className="flex justify-end">
              <Button type="submit" disabled={prefsSaving}>
                <Save className="h-4 w-4" />
                {prefsSaving ? "Saving preferences..." : "Save preferences"}
              </Button>
            </div>
          </form>
        </TabsContent>

        <TabsContent value="account" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Account Details</CardTitle>
              <CardDescription>
                Update your display name associated with {user?.email}.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSaveAccount} className="space-y-4">
                {accountErr && (
                  <Alert variant="destructive">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>{accountErr}</AlertDescription>
                  </Alert>
                )}
                {accountMsg && (
                  <Alert variant="success">
                    <CheckCircle2 className="h-4 w-4" />
                    <AlertDescription>{accountMsg}</AlertDescription>
                  </Alert>
                )}
                <div className="max-w-md space-y-2">
                  <Label htmlFor="account_full_name">Full name</Label>
                  <Input
                    id="account_full_name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <Button type="submit" disabled={accountSaving}>
                  <Save className="h-4 w-4" />
                  {accountSaving ? "Updating..." : "Update name"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Change Password</CardTitle>
              <CardDescription>
                Rotate your password using bcrypt verification.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleChangePassword} className="space-y-4">
                {pwErr && (
                  <Alert variant="destructive">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>{pwErr}</AlertDescription>
                  </Alert>
                )}
                {pwMsg && (
                  <Alert variant="success">
                    <CheckCircle2 className="h-4 w-4" />
                    <AlertDescription>{pwMsg}</AlertDescription>
                  </Alert>
                )}
                <div className="grid max-w-md gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="current_pw">Current password</Label>
                    <Input
                      id="current_pw"
                      type="password"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="new_pw">New password</Label>
                    <Input
                      id="new_pw"
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      required
                    />
                  </div>
                </div>
                <Button type="submit" variant="outline" disabled={pwSaving}>
                  <KeyRound className="h-4 w-4" />
                  {pwSaving ? "Updating password..." : "Change password"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
