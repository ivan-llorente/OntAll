"use client";
// How to begin: which model answers, how to bring the documents of a company, and what to do when nothing is loaded.
import { useState } from "react";
import { useFrame } from "@/frame/frame";
import type { Model } from "@/lib/desk";
import { Choices, Command } from "@/parts/parts";

const VENDORS: [string, string, string[], string?][] = [     // the providers of assistant/providers.py, [id, name, what to set where the server runs, what to know]
  ["anthropic", "Anthropic", ["export ANTHROPIC_API_KEY=..."]],
  ["openai", "OpenAI", ["export OPENAI_API_KEY=..."]],
  ["gemini", "Google Gemini", ["export GEMINI_API_KEY=..."]],
  ["mistral", "Mistral", ["export MISTRAL_API_KEY=..."]],
  ["bedrock", "Amazon Bedrock", ["export MODEL_PROVIDER=bedrock", "export AWS_REGION=...", "export AWS_PROFILE=..."], "It uses your AWS credentials, wherever you keep them, and any model that your account has with tools."],
  ["ollama", "Ollama, on your computer", ["export MODEL_ID=ollama/qwen3"], "No key, and nothing leaves your computer. Any model that you have pulled and that takes tools."],
  ["compatible", "Another one", ["export MODEL_PROVIDER=compatible", "export MODEL_URL=https://.../v1", "export MODEL_KEY=...", "export MODEL_ID=..."], "Any service that speaks as OpenAI's Chat Completions: OpenRouter, Groq, vLLM, LM Studio..."]];

/** Whose model answers: any of them, and how to choose it. `model` is the one that the server has now */
export function Vendors({ model }: { model: Model }) {
  const { say } = useFrame(), [now, setNow] = useState(model.provider), [, , lines, note] = VENDORS.find(v => v[0] === now) ?? VENDORS[0];
  return <section className="yours">
    <div>
      <h2>Use the vendor you prefer</h2>
      <p>Your content, your rules and your tests are the same with any of them. Compare several in the experiments and keep the one that answers your customers best.</p>
      <p>{model.ready ? `Now it answers with ${model.model}. To change, set another one and start the server again.` : "Pick one, set it in the terminal of the server and start it again: the chat begins to answer. The rest of the pages already work."}</p>
    </div>
    <div className="stack">
      <Choices label="Vendor" all={VENDORS.map(([id, name]) => [id, name])} now={now} pick={id => { setNow(id); say(`${VENDORS.find(v => v[0] === id)![1]}: how to use it`); }} />
      <div className="stack">{lines.map(x => <Command key={x}>{x}</Command>)}{note && <p className="note">{note}</p>}</div>
    </div>
  </section>;
}

export const Bring = () => <div className="stack">
  <Command>uv run python bring.py my-company ~/docs</Command>
  <p className="note">A folder, a file or a Git repository, with any structure or none. It proposes the ontology, writes the drafts and writes the tests. It calls the model of the vendor you prefer, and that vendor charges for it.</p>
</div>;

export function Begin() {     // nothing is loaded
  const { begin } = useFrame();
  return <div className="sheet">
    <h2>Nothing is loaded yet</h2><p>Run one of these in the folder of the project, in another terminal.</p>
    <h3>Look around with an invented bank</h3><Command>uv run python load.py</Command><p className="note">It has a team of Cards and another of Lending, in six countries. No key, and it takes a few seconds.</p>
    <h3>Begin with your own documents</h3><Bring />
    <p className="note">Use the vendor you prefer: {VENDORS.slice(0, -1).map(v => v[1]).join(", ")}, or any service compatible with OpenAI. The README says what to set for each one.</p>
    <div><button type="button" className="main" onClick={begin}>Look again</button></div>
  </div>;
}
