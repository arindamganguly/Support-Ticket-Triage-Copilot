"use client";

import { useState } from "react";
import {
  AlertCircle,
  Columns2,
  Eye,
  FileText,
  Languages,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { detectTicketLanguage, translateTicket } from "@/lib/api";
import {
  LanguageDetectionResponse,
  SupportedLanguageItem,
  TicketTranslationResponse,
} from "@/lib/types";

interface TicketLanguagePanelProps {
  ticketId: string;
  originalText: string;
  detectedCode?: string | null;
  detectedName?: string | null;
  languages: SupportedLanguageItem[];
  onDetected: (result: LanguageDetectionResponse) => void;
}

type ViewMode = "original" | "translation" | "side_by_side";

export function TicketLanguagePanel({
  ticketId,
  originalText,
  detectedCode,
  detectedName,
  languages,
  onDetected,
}: TicketLanguagePanelProps) {
  const [targetLanguage, setTargetLanguage] = useState("en");
  const [detectLoading, setDetectLoading] = useState(false);
  const [detectInfo, setDetectInfo] = useState<LanguageDetectionResponse | null>(
    null
  );
  const [detectError, setDetectError] = useState<string | null>(null);

  const [translateLoading, setTranslateLoading] = useState(false);
  const [translation, setTranslation] =
    useState<TicketTranslationResponse | null>(null);
  const [translateError, setTranslateError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<ViewMode>("side_by_side");

  const effectiveName = detectInfo?.language_name ?? detectedName ?? null;
  const effectiveCode = detectInfo?.language_code ?? detectedCode ?? null;
  const isUncertain =
    detectInfo?.uncertain ?? (!effectiveCode && !effectiveName);

  async function handleDetectLanguage() {
    if (detectLoading) return;
    setDetectLoading(true);
    setDetectError(null);
    try {
      const res = await detectTicketLanguage(ticketId);
      setDetectInfo(res);
      onDetected(res);
    } catch (err) {
      setDetectError(
        err instanceof Error
          ? err.message
          : "Unable to detect ticket language right now."
      );
    } finally {
      setDetectLoading(false);
    }
  }

  async function handleTranslate() {
    if (translateLoading) return;
    setTranslateLoading(true);
    setTranslateError(null);
    try {
      const res = await translateTicket(ticketId, {
        target_language: targetLanguage,
        ...(effectiveCode && !isUncertain && effectiveCode !== "und"
          ? { source_language: effectiveCode }
          : {}),
      });
      setTranslation(res);
      setViewMode("side_by_side");
    } catch (err) {
      setTranslateError(
        err instanceof Error
          ? err.message
          : "Translation failed. The original customer ticket remains available below."
      );
    } finally {
      setTranslateLoading(false);
    }
  }

  const languageBadgeText = isUncertain
    ? effectiveName
      ? `${effectiveName} (uncertain)`
      : "Language not confidently detected"
    : effectiveName
      ? `${effectiveName}${effectiveCode ? ` (${effectiveCode})` : ""}`
      : "Not yet detected";

  return (
    <section
      aria-labelledby="saved-ticket-text-heading"
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-[#285779]" aria-hidden="true" />
          <h1
            id="saved-ticket-text-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Original Customer Ticket
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${
              isUncertain
                ? "border-[#F5D0A9] bg-[#FEF6EE] text-[#B54708]"
                : "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]"
            }`}
          >
            <Languages className="h-3 w-3" aria-hidden="true" />
            <span>{languageBadgeText}</span>
          </span>

          <button
            type="button"
            disabled={detectLoading}
            onClick={() => void handleDetectLanguage()}
            title="Detect or refresh ticket language"
            className="inline-flex items-center gap-1 rounded border border-[#D0D5DD] bg-white px-2 py-0.5 text-[11px] font-medium text-[#475467] hover:bg-[#F7F8FA] disabled:opacity-60"
          >
            {detectLoading ? (
              <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
            ) : (
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
            )}
            <span>{effectiveCode ? "Re-detect" : "Detect"}</span>
          </button>
        </div>
      </div>

      <p className="mt-1 text-xs text-[#667085]">
        Stored verbatim as submitted. Translation is a reading aid only and never alters the original record.
      </p>

      {detectInfo?.note && (
        <p className="mt-2 text-xs text-[#B54708]">{detectInfo.note}</p>
      )}

      {detectError && (
        <div className="mt-3">
          <InlineAlert
            variant="error"
            title="Language detection notice"
            message={detectError}
          />
        </div>
      )}

      {/* Compact Agent Translation Controls */}
      <div className="mt-4 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <label
              htmlFor="agent-translate-target"
              className="text-xs font-medium text-[#17212B]"
            >
              Translate for me into
            </label>
            <select
              id="agent-translate-target"
              value={targetLanguage}
              onChange={(e) => setTargetLanguage(e.target.value)}
              className="rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              {languages.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name} ({lang.code})
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            disabled={translateLoading}
            onClick={() => void handleTranslate()}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#C5D7E5] bg-white px-3 py-1.5 text-xs font-semibold text-[#1F4661] hover:bg-[#EEF4F8] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-60"
          >
            {translateLoading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Languages className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>
              {translateLoading ? "Translating..." : "Translate for me"}
            </span>
          </button>
        </div>

        {translateError && (
          <div className="mt-2.5">
            <InlineAlert
              variant="warning"
              title="Translation unavailable"
              message={translateError}
            />
          </div>
        )}

        {translation && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#E4E7EC] pt-2.5">
            <span className="text-[11px] font-medium text-[#475467]">
              Aid view ({translation.target_language_name})
            </span>
            <div
              className="inline-flex rounded-md border border-[#D0D5DD] bg-white p-0.5 text-[11px]"
              role="group"
              aria-label="Original and translation display mode"
            >
              <button
                type="button"
                onClick={() => setViewMode("original")}
                className={`rounded px-2 py-0.5 font-medium ${
                  viewMode === "original"
                    ? "bg-[#285779] text-white"
                    : "text-[#475467] hover:text-[#17212B]"
                }`}
              >
                Show original
              </button>
              <button
                type="button"
                onClick={() => setViewMode("translation")}
                className={`rounded px-2 py-0.5 font-medium ${
                  viewMode === "translation"
                    ? "bg-[#285779] text-white"
                    : "text-[#475467] hover:text-[#17212B]"
                }`}
              >
                Show translation
              </button>
              <button
                type="button"
                onClick={() => setViewMode("side_by_side")}
                className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
                  viewMode === "side_by_side"
                    ? "bg-[#285779] text-white"
                    : "text-[#475467] hover:text-[#17212B]"
                }`}
              >
                <Columns2 className="h-3 w-3" aria-hidden="true" />
                <span>Compare</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Original & Translated Text Display (never merges or overwrites original) */}
      <div className="mt-4 space-y-3">
        {(!translation || viewMode === "original" || viewMode === "side_by_side") && (
          <div>
            <div className="mb-1 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-[#475467]">
              <span className="inline-flex items-center gap-1">
                <Eye className="h-3 w-3 text-[#285779]" aria-hidden="true" />
                <span>Original Customer Message (Verbatim)</span>
              </span>
              {effectiveName && <span>{effectiveName}</span>}
            </div>
            <div
              dir="auto"
              className="whitespace-pre-wrap break-words rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 text-sm leading-relaxed text-[#17212B]"
            >
              {originalText}
            </div>
          </div>
        )}

        {translation && (viewMode === "translation" || viewMode === "side_by_side") && (
          <div>
            <div className="mb-1 flex flex-wrap items-center justify-between gap-1 text-[11px] font-semibold uppercase tracking-wide text-[#1F4661]">
              <span className="inline-flex items-center gap-1">
                <Languages className="h-3 w-3" aria-hidden="true" />
                <span>
                  Translated Aid ({translation.target_language_name})
                </span>
              </span>
              <span className="text-[10px] font-normal normal-case text-[#667085]">
                {translation.provider === "identity"
                  ? "Same language as source"
                  : `Translated via ${translation.provider}`}
              </span>
            </div>

            {translation.uncertain && (
              <div className="mb-2 flex items-start gap-1.5 rounded border border-[#F5D0A9] bg-[#FEF6EE] px-2.5 py-1.5 text-xs text-[#B54708]">
                <AlertCircle
                  className="mt-0.5 h-3.5 w-3.5 shrink-0"
                  aria-hidden="true"
                />
                <span>
                  {translation.ambiguity_note ||
                    "Source text contained mixed or ambiguous wording. Verify against the original message."}
                </span>
              </div>
            )}

            <div
              dir="auto"
              className="whitespace-pre-wrap break-words rounded-md border border-[#C5D7E5] bg-[#EEF4F8]/50 p-4 text-sm leading-relaxed text-[#17212B]"
            >
              {translation.translated_text}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
