import { BookOpen, FileText, Hash } from "lucide-react";
import { KnowledgeSourceReference } from "@/lib/types";

interface SourceReferencesProps {
  sources: KnowledgeSourceReference[];
}

export function SourceReferences({ sources }: SourceReferencesProps) {
  if (sources.length === 0) {
    return null;
  }

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#475467]">
          <BookOpen className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span>Sources used ({sources.length})</span>
        </h4>
      </div>

      <ul className="space-y-2.5">
        {sources.map((src) => {
          const matchPct =
            src.score !== null && src.score !== undefined
              ? `${Math.round(src.score * 100)}% match`
              : null;

          return (
            <li
              key={src.chunk_id}
              className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#17212B]">
                    <FileText
                      className="h-3.5 w-3.5 text-[#285779]"
                      aria-hidden="true"
                    />
                    <span>{src.title}</span>
                  </span>

                  {src.category && (
                    <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[11px] font-medium text-[#1F4661]">
                      {src.category}
                    </span>
                  )}

                  {src.page_number !== null && (
                    <span className="rounded border border-[#E4E7EC] bg-white px-1.5 py-0.5 text-[11px] text-[#667085] tabular-nums">
                      Page {src.page_number}
                    </span>
                  )}

                  {src.section_title && (
                    <span className="inline-flex items-center gap-0.5 rounded border border-[#E4E7EC] bg-white px-1.5 py-0.5 text-[11px] text-[#667085]">
                      <Hash className="h-2.5 w-2.5" aria-hidden="true" />
                      <span>{src.section_title}</span>
                    </span>
                  )}
                </div>

                {matchPct && (
                  <span className="text-[11px] font-medium text-[#667085] tabular-nums">
                    {matchPct}
                  </span>
                )}
              </div>

              <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-[#475467]">
                &ldquo;{src.excerpt}&rdquo;
              </p>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
