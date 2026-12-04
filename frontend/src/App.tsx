import { useState } from "react";
import { downloadReportPdf, submitReview } from "./api";
import { BoardView } from "./components/BoardView";
import { ChatPanel } from "./components/ChatPanel";
import { IssueBrowser } from "./components/IssueBrowser";
import { IssueCategoryChart } from "./components/IssueCategoryChart";
import { NetLengthHistogram } from "./components/NetLengthHistogram";
import { ScoreCards } from "./components/ScoreCards";
import { Markdown } from "./components/Markdown";
import { UploadZone } from "./components/UploadZone";
import type { ReviewResponse } from "./types";

type Status = "idle" | "loading" | "error";

export default function App() {
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReviewResponse | null>(null);
  const [includeAiReview, setIncludeAiReview] = useState(false);
  const [selectedIssueId, setSelectedIssueId] = useState<string | null>(null);
  const [pdfStatus, setPdfStatus] = useState<"idle" | "loading" | "error">("idle");
  const [pdfError, setPdfError] = useState<string | null>(null);

  async function handleDownloadPdf(review: ReviewResponse) {
    setPdfStatus("loading");
    setPdfError(null);
    try {
      await downloadReportPdf(review);
      setPdfStatus("idle");
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : "Could not generate the PDF.");
      setPdfStatus("error");
    }
  }

  async function handleFiles(files: File[]) {
    setStatus("loading");
    setError(null);
    setSelectedIssueId(null);
    try {
      const response = await submitReview(files, includeAiReview);
      setResult(response);
      setStatus("idle");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setStatus("error");
    }
  }

  function reset() {
    setResult(null);
    setError(null);
    setStatus("idle");
    setSelectedIssueId(null);
  }

  return (
    <div className="min-h-screen bg-neutral-950 text-neutral-100">
      <header className="border-b border-neutral-800 px-6 py-4">
        <h1 className="text-base font-semibold">
          PCBInsight AI <span className="font-normal text-neutral-500">· KiCad design review</span>
        </h1>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        {!result && (
          <>
            <UploadZone onFilesSelected={handleFiles} disabled={status === "loading"} />
            <label className="flex items-center gap-2 text-sm text-neutral-400">
              <input
                type="checkbox"
                checked={includeAiReview}
                onChange={(event) => setIncludeAiReview(event.target.checked)}
                className="rounded border-neutral-600 bg-neutral-900"
              />
              Also generate an LLM narrative review (requires ANTHROPIC_API_KEY, costs an API call)
            </label>
            {status === "loading" && (
              <div className="flex items-center justify-center gap-3 py-8 text-neutral-400">
                <span className="h-5 w-5 animate-spin rounded-full border-2 border-neutral-700 border-t-neutral-200" />
                Analyzing board...
              </div>
            )}
            {status === "error" && error && (
              <p className="rounded-md border border-red-900 bg-red-950/50 p-3 text-sm text-red-300">{error}</p>
            )}
          </>
        )}

        {result && (
          <>
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold">{result.board.name}</h2>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleDownloadPdf(result)}
                  disabled={pdfStatus === "loading"}
                  className="rounded-md bg-neutral-100 px-3 py-1.5 text-sm font-medium text-neutral-950 hover:bg-white disabled:opacity-50"
                >
                  {pdfStatus === "loading" ? "Generating PDF..." : "Download PDF"}
                </button>
                <button
                  type="button"
                  onClick={reset}
                  className="rounded-md border border-neutral-700 bg-neutral-900 px-3 py-1.5 text-sm text-neutral-100 hover:bg-neutral-800"
                >
                  Analyze another board
                </button>
              </div>
            </div>
            {pdfStatus === "error" && pdfError && (
              <p className="rounded-md border border-red-900 bg-red-950/50 p-3 text-sm text-red-300">{pdfError}</p>
            )}
            {(result.board.limitations?.length ?? 0) > 0 && (
              <div className="rounded-md border-l-4 border-yellow-500 bg-neutral-900 p-3 text-sm text-neutral-300" role="note">
                <p className="mb-1 font-semibold text-yellow-400">Input limitations for this board</p>
                <ul className="list-disc space-y-0.5 pl-5">
                  {result.board.limitations!.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </div>
            )}
            <ScoreCards score={result.score} issues={result.issues} />
            {result.ai_review && (
              <div className="rounded-lg border border-neutral-800 bg-neutral-900 p-6">
                <h3 className="mb-1 text-sm font-semibold uppercase tracking-wide text-neutral-400">AI review</h3>
                <p className="mb-4 text-xs text-neutral-500">
                  Written from the findings below only. Cited finding IDs are checked against the real list.
                </p>
                <Markdown source={result.ai_review} />
              </div>
            )}
            {result.ai_error && (
              <p className="rounded-md border border-neutral-800 bg-neutral-900 p-3 text-sm text-neutral-400">
                {result.ai_error.category === "withheld"
                  ? result.ai_error.message
                  : `The optional LLM explanation is unavailable (${result.ai_error.category}).`}{" "}
                Deterministic findings below are complete.
              </p>
            )}
            <BoardView
              board={result.board}
              issues={result.issues}
              selectedIssueId={selectedIssueId}
              onSelectIssue={setSelectedIssueId}
            />
            <div className="grid gap-6 md:grid-cols-2">
              <NetLengthHistogram board={result.board} />
              <IssueCategoryChart issues={result.issues} />
            </div>
            <IssueBrowser
              issues={result.issues}
              selectedIssueId={selectedIssueId}
              onSelectIssue={setSelectedIssueId}
            />
            <ChatPanel result={result} />
            {(result.known_limits?.length ?? 0) > 0 && (
              <details className="rounded-lg border border-neutral-800 bg-neutral-900 p-4 text-sm text-neutral-400">
                <summary className="cursor-pointer font-semibold text-neutral-300">Known limits</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {result.known_limits!.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </main>
    </div>
  );
}
