"use client";

import { useEffect, useState } from "react";
import { Check, Copy, RotateCcw } from "lucide-react";

interface ReplyEditorProps {
  initialDraft: string;
}

export function ReplyEditor({ initialDraft }: ReplyEditorProps) {
  const [draft, setDraft] = useState(initialDraft);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);

  useEffect(() => {
    setDraft(initialDraft);
    setCopied(false);
    setCopyError(null);
  }, [initialDraft]);

  async function handleCopy() {
    setCopyError(null);
    try {
      await navigator.clipboard.writeText(draft);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopyError(
        "Clipboard access was blocked by the browser. Select the text and copy manually."
      );
    }
  }

  const isEdited = draft !== initialDraft;

  return (
    <section
      aria-labelledby="reply-editor-heading"
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="reply-editor-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Suggested Reply (AI-Generated Draft)
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Human review required. Edit before copying into your support
            channel; replies are never sent automatically.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isEdited && (
            <button
              type="button"
              onClick={() => setDraft(initialDraft)}
              className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-medium text-[#667085] hover:bg-[#F2F4F7] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779]"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset draft</span>
            </button>
          )}
          <button
            type="button"
            onClick={handleCopy}
            disabled={!draft.trim()}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-1 disabled:opacity-50 ${
              copied
                ? "border border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]"
                : "border border-[#E4E7EC] bg-white text-[#17212B] hover:bg-[#F2F4F7]"
            }`}
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-[#067647]" aria-hidden="true" />
                <span>Copied to clipboard</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Copy reply</span>
              </>
            )}
          </button>
        </div>
      </div>

      <div className="mt-3">
        <label
          htmlFor="draft-reply-textarea"
          className="mb-1.5 block text-xs font-medium text-[#17212B]"
        >
          Editable reply draft
        </label>
        <textarea
          id="draft-reply-textarea"
          rows={8}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          className="block w-full resize-y rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2.5 text-sm leading-relaxed text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
        />
      </div>

      {copyError && (
        <p role="alert" className="mt-2 text-xs font-medium text-[#B42318]">
          {copyError}
        </p>
      )}
    </section>
  );
}
