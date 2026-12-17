"use client";

import { FormEvent, useState } from "react";
import { BookOpen, FileText, Hash, Search } from "lucide-react";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import { searchKnowledgeBase } from "@/lib/api";
import { KnowledgeCategory, KnowledgeSearchResponse } from "@/lib/types";

const CATEGORIES: KnowledgeCategory[] = [
  "FAQ",
  "Payments",
  "Account",
  "Technical",
  "Policy",
  "Other",
];

export function KnowledgeSearchView() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<KnowledgeCategory | "">("");
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<KnowledgeSearchResponse | null>(null);

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    const cleaned = query.trim();
    if (cleaned.length < 2) {
      setError("Enter at least 2 characters to search the Knowledge Base.");
      return;
    }
    setError(null);
    setIsSearching(true);
    try {
      const res = await searchKnowledgeBase({
        q: cleaned,
        category,
        limit: 8,
      });
      setResults(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Knowledge Base search failed."
      );
    } finally {
      setIsSearching(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-[#17212B]">
          Knowledge Base Search
        </h2>
        <p className="mt-1 text-sm text-[#475467]">
          Search published support policies, troubleshooting guides, and FAQ excerpts by meaning or keyword.
        </p>
      </div>

      <section className="rounded-lg border border-[#E4E7EC] bg-white p-5">
        <form
          onSubmit={handleSearch}
          className="grid grid-cols-1 gap-3 md:grid-cols-12"
        >
          <div className="relative md:col-span-7">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#667085]"
              aria-hidden="true"
            />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a policy question or search keywords (e.g., duplicate charge refund timeline)..."
              aria-label="Knowledge Base query"
              className="w-full rounded-md border border-[#D0D5DD] py-2 pl-9 pr-3 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div className="md:col-span-3">
            <select
              value={category}
              onChange={(e) =>
                setCategory(e.target.value as KnowledgeCategory | "")
              }
              aria-label="Category filter"
              className="w-full rounded-md border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="">All categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={isSearching}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-60"
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isSearching ? "Searching..." : "Search"}</span>
            </button>
          </div>
        </form>
      </section>

      {error && (
        <InlineAlert variant="error" title="Search error" message={error} />
      )}

      {!results ? (
        <EmptyState
          icon={BookOpen}
          title="Search verified Knowledge Base sources"
          description="Only Admin-published documents appear here. Draft, failed, and archived documents are automatically excluded."
        />
      ) : results.items.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="No matching published excerpts found"
          description="Try broader terms, clear the category filter, or check with an Admin if the relevant policy document has not been published yet."
        />
      ) : (
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#667085]">
            <span>
              Found {results.total} relevant{" "}
              {results.total === 1 ? "excerpt" : "excerpts"} for &ldquo;
              {results.query}&rdquo;
            </span>
            <span className="rounded border border-[#E4E7EC] bg-white px-2 py-0.5 text-[11px]">
              Embedding:{" "}
              {results.embedding_provider === "gemini"
                ? "Gemini Embeddings"
                : "Local Lexical Fallback"}
            </span>
          </div>

          <ul className="space-y-3">
            {results.items.map((item) => (
              <li
                key={item.chunk_id}
                className="rounded-lg border border-[#E4E7EC] bg-white p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#17212B]">
                      <FileText
                        className="h-4 w-4 text-[#285779]"
                        aria-hidden="true"
                      />
                      <span>{item.title}</span>
                    </span>
                    {item.category && (
                      <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 text-[11px] font-medium text-[#1F4661]">
                        {item.category}
                      </span>
                    )}
                    {item.page_number !== null && (
                      <span className="rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-[11px] text-[#667085] tabular-nums">
                        Page {item.page_number}
                      </span>
                    )}
                    {item.section_title && (
                      <span className="inline-flex items-center gap-0.5 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-[11px] text-[#667085]">
                        <Hash className="h-2.5 w-2.5" aria-hidden="true" />
                        <span>{item.section_title}</span>
                      </span>
                    )}
                  </div>

                  <span className="text-xs font-medium text-[#667085] tabular-nums">
                    {Math.round(item.score * 100)}% relevance
                  </span>
                </div>

                <p className="mt-2.5 whitespace-pre-wrap text-sm leading-relaxed text-[#475467]">
                  {item.excerpt}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
