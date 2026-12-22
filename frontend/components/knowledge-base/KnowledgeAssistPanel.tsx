import { AlertCircle, BookCheck, CheckCircle2, Info, Sparkles } from "lucide-react";
import { KnowledgeAssistResponse } from "@/lib/types";
import { SourceReferences } from "./SourceReferences";

interface KnowledgeAssistPanelProps {
  assist: KnowledgeAssistResponse;
  onApplyDraft?: (draft: string) => void;
}

export function KnowledgeAssistPanel({
  assist,
  onApplyDraft,
}: KnowledgeAssistPanelProps) {
  const isInsufficient = assist.insufficient_information || !assist.grounded;

  return (
    <section
      aria-labelledby="knowledge-assist-heading"
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BookCheck className="h-4 w-4 text-[#285779]" aria-hidden="true" />
          <h3
            id="knowledge-assist-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Knowledge Base Grounding
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isInsufficient ? (
            <span className="inline-flex items-center gap-1 rounded border border-[#F5D0A9] bg-[#FEF6EE] px-2 py-0.5 text-xs font-medium text-[#B54708]">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Insufficient KB match</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#067647]">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Source-grounded</span>
            </span>
          )}

          <span className="rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-[11px] text-[#667085]">
            Search: {assist.embedding_provider === "gemini" ? "Gemini Embeddings" : "Local Lexical Fallback"}
          </span>
          {assist.reply_language_name && (
            <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 text-[11px] font-medium text-[#1F4661]">
              Reply: {assist.reply_language_name}
            </span>
          )}
        </div>
      </div>

      {assist.cross_language_note && (
        <div className="mt-3 flex items-start gap-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2 text-xs text-[#475467]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#285779]" aria-hidden="true" />
          <span>{assist.cross_language_note}</span>
        </div>
      )}

      {isInsufficient ? (
        <div className="mt-3 rounded-md border border-[#F5D0A9] bg-[#FEF6EE] px-3.5 py-2.5 text-xs text-[#B54708]">
          <p className="font-semibold">
            Insufficient information in the published Knowledge Base
          </p>
          <p className="mt-1 leading-relaxed text-[#7A2E0E]">
            {assist.agent_note ||
              "No published knowledge base excerpt met the relevance threshold for this ticket. Review manually before replying to the customer."}
          </p>
        </div>
      ) : (
        <div className="mt-3 space-y-4">
          {assist.agent_note && (
            <div className="flex items-start gap-2 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] px-3 py-2 text-xs text-[#1F4661]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{assist.agent_note}</span>
            </div>
          )}

          {onApplyDraft && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3.5 py-2.5">
              <p className="text-xs text-[#475467]">
                Review the grounded reply draft below and apply it to the Reply Editor if appropriate.
              </p>
              <button
                type="button"
                onClick={() => onApplyDraft(assist.answer)}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Load Grounded Draft</span>
              </button>
            </div>
          )}

          <SourceReferences sources={assist.sources} />
        </div>
      )}
    </section>
  );
}
