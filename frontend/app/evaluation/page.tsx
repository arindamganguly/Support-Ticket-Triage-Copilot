"use client";

import { useEffect, useState } from "react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { EvaluationSummary } from "@/components/evaluation-summary";
import {
  ApiError,
  fetchEvaluationResults,
  runEvaluation,
} from "@/lib/api";
import { EvaluationSummaryResponse } from "@/lib/types";

export default function EvaluationPage() {
  return (
    <ProtectedRoute>
      <EvaluationPageContent />
    </ProtectedRoute>
  );
}

function EvaluationPageContent() {
  const [summary, setSummary] = useState<EvaluationSummaryResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [manualMinutes, setManualMinutes] = useState(4.0);
  const [assistedMinutes, setAssistedMinutes] = useState(1.5);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    fetchEvaluationResults({ manualMinutes: 4.0, assistedMinutes: 1.5 })
      .then((data) => {
        if (active) {
          setSummary(data);
          setManualMinutes(data.manual_minutes_per_ticket);
          setAssistedMinutes(data.assisted_minutes_per_ticket);
        }
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Failed to load evaluation results."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function handleRunEvaluation() {
    if (running) return;
    setRunning(true);
    setError(null);
    try {
      const data = await runEvaluation({
        manualMinutes,
        assistedMinutes,
      });
      setSummary(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to run evaluation against the backend."
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <EvaluationSummary
      summary={summary}
      loading={loading}
      running={running}
      error={error}
      manualMinutes={manualMinutes}
      assistedMinutes={assistedMinutes}
      onManualMinutesChange={setManualMinutes}
      onAssistedMinutesChange={setAssistedMinutes}
      onRunEvaluation={handleRunEvaluation}
    />
  );
}
