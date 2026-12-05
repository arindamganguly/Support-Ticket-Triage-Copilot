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
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="reply-editor-heading"
            className="text-base font-semibold text-slate-900"
          >
            Draft Reply
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Review and edit before sending. This MVP does not send replies
            automatically.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isEdited && (
            <button
              type="button"
              onClick={() => setDraft(initialDraft)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Reset draft</span>
            </button>
          )}
          <button
            type="button"
            onClick={handleCopy}
            disabled={!draft.trim()}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-1 disabled:opacity-50 ${
              copied
                ? "border border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
            }`}
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                <span>Copied</span>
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
        <label htmlFor="draft-reply-textarea" className="sr-only">
          Editable draft reply
        </label>
        <textarea
          id="draft-reply-textarea"
          rows={8}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          className="block w-full resize-y rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm leading-relaxed text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
        />
      </div>

      {copyError && (
        <p role="alert" className="mt-2 text-xs font-medium text-rose-600">
          {copyError}
        </p>
      )}
    </section>
  );
}
