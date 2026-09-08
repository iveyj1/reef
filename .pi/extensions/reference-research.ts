import { createHash } from "node:crypto";
import { lookup } from "node:dns/promises";
import { isIP } from "node:net";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import {
  DEFAULT_MAX_BYTES,
  DEFAULT_MAX_LINES,
  formatSize,
  truncateHead,
} from "@earendil-works/pi-coding-agent";
import { StringEnum } from "@earendil-works/pi-ai";
import { Type } from "typebox";

const MAX_RESPONSE_BYTES = 2 * 1024 * 1024;
const REQUEST_TIMEOUT_MS = 20_000;
const MAX_REDIRECTS = 4;
const USER_AGENT = "reef-reference-research/0.1 (engineering source discovery)";

function isBlockedAddress(address: string): boolean {
  const normalized = address.toLowerCase().split("%")[0];
  if (normalized === "::" || normalized === "::1") return true;
  if (normalized.startsWith("fc") || normalized.startsWith("fd") || normalized.startsWith("fe8") || normalized.startsWith("fe9") || normalized.startsWith("fea") || normalized.startsWith("feb")) return true;
  if (normalized.startsWith("::ffff:")) return isBlockedAddress(normalized.slice(7));
  if (isIP(normalized) === 4) {
    const [a, b] = normalized.split(".").map(Number);
    return a === 0 || a === 10 || a === 127 || a >= 224 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127);
  }
  return false;
}

async function validateUrl(rawUrl: string): Promise<URL> {
  const url = new URL(rawUrl);
  if (url.protocol !== "https:") throw new Error("only HTTPS URLs are allowed");
  if (url.username || url.password) throw new Error("URLs containing credentials are not allowed");
  if (url.hostname === "localhost" || url.hostname.endsWith(".localhost")) throw new Error("localhost is not allowed");
  const addresses = await lookup(url.hostname, { all: true, verbatim: true });
  if (addresses.length === 0 || addresses.some(({ address }) => isBlockedAddress(address))) {
    throw new Error("URL resolves to a blocked or unavailable network address");
  }
  return url;
}

function combinedSignal(signal?: AbortSignal): { signal: AbortSignal; cleanup: () => void } {
  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  return {
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    cleanup: () => undefined,
  };
}

async function safeFetch(rawUrl: string, signal?: AbortSignal): Promise<{ response: Response; body: Uint8Array; finalUrl: string }> {
  let url = await validateUrl(rawUrl);
  const requestSignal = combinedSignal(signal);
  try {
    for (let redirects = 0; redirects <= MAX_REDIRECTS; redirects += 1) {
      const response = await fetch(url, {
        redirect: "manual",
        signal: requestSignal.signal,
        headers: { "user-agent": USER_AGENT, accept: "text/html,text/plain,application/json,application/xml,text/xml;q=0.9,*/*;q=0.1" },
      });
      if ([301, 302, 303, 307, 308].includes(response.status)) {
        if (redirects === MAX_REDIRECTS) throw new Error("too many redirects");
        const location = response.headers.get("location");
        if (!location) throw new Error("redirect response has no Location header");
        url = await validateUrl(new URL(location, url).toString());
        continue;
      }
      const declaredLength = Number(response.headers.get("content-length") ?? 0);
      if (declaredLength > MAX_RESPONSE_BYTES) throw new Error(`response exceeds ${formatSize(MAX_RESPONSE_BYTES)}`);
      if (!response.body) return { response, body: new Uint8Array(), finalUrl: url.toString() };
      const reader = response.body.getReader();
      const chunks: Uint8Array[] = [];
      let total = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        total += value.byteLength;
        if (total > MAX_RESPONSE_BYTES) {
          await reader.cancel();
          throw new Error(`response exceeds ${formatSize(MAX_RESPONSE_BYTES)}`);
        }
        chunks.push(value);
      }
      const body = new Uint8Array(total);
      let offset = 0;
      for (const chunk of chunks) {
        body.set(chunk, offset);
        offset += chunk.byteLength;
      }
      return { response, body, finalUrl: url.toString() };
    }
  } finally {
    requestSignal.cleanup();
  }
  throw new Error("request failed before receiving a response");
}

function boundedText(text: string): string {
  const result = truncateHead(text, { maxLines: DEFAULT_MAX_LINES, maxBytes: DEFAULT_MAX_BYTES });
  return result.truncated
    ? `${result.content}\n\n[Output truncated: ${result.outputLines}/${result.totalLines} lines, ${formatSize(result.outputBytes)}/${formatSize(result.totalBytes)}]`
    : result.content;
}

export default function referenceResearch(pi: ExtensionAPI) {
  pi.registerTool({
    name: "web_search_references",
    label: "Search references",
    description: "Search Crossref or Brave for engineering reference sources. Search snippets are discovery aids, not evidence. Returns at most 20 results.",
    promptSnippet: "Search primary engineering references and public test datasets",
    promptGuidelines: ["Use web_search_references to discover primary validation sources; fetch and review the source before citing numeric data."],
    parameters: Type.Object({
      query: Type.String({ minLength: 3, description: "Specific reference or dataset query" }),
      provider: Type.Optional(StringEnum(["crossref", "brave"] as const, { description: "Crossref needs no key; Brave requires BRAVE_SEARCH_API_KEY" })),
      limit: Type.Optional(Type.Integer({ minimum: 1, maximum: 20 })),
    }),
    async execute(_id, params, signal) {
      const provider = params.provider ?? "crossref";
      const limit = params.limit ?? 10;
      let results: Array<Record<string, unknown>>;
      if (provider === "brave") {
        const key = process.env.BRAVE_SEARCH_API_KEY;
        if (!key) throw new Error("BRAVE_SEARCH_API_KEY is required for Brave search");
        const url = `https://api.search.brave.com/res/v1/web/search?q=${encodeURIComponent(params.query)}&count=${limit}`;
        const checked = await validateUrl(url);
        const requestSignal = combinedSignal(signal);
        const response = await fetch(checked, { signal: requestSignal.signal, headers: { accept: "application/json", "x-subscription-token": key, "user-agent": USER_AGENT } });
        if (!response.ok) throw new Error(`Brave search failed: HTTP ${response.status}`);
        const payload = await response.json() as any;
        results = (payload.web?.results ?? []).slice(0, limit).map((item: any) => ({ title: item.title, url: item.url, description: item.description, published: item.age }));
      } else {
        const url = `https://api.crossref.org/works?query=${encodeURIComponent(params.query)}&rows=${limit}&select=DOI,title,publisher,issued,URL,author,type`;
        const { response, body } = await safeFetch(url, signal);
        if (!response.ok) throw new Error(`Crossref search failed: HTTP ${response.status}`);
        const payload = JSON.parse(new TextDecoder().decode(body));
        results = (payload.message?.items ?? []).slice(0, limit).map((item: any) => ({
          title: Array.isArray(item.title) ? item.title[0] : item.title,
          url: item.URL,
          doi: item.DOI,
          publisher: item.publisher,
          type: item.type,
          published: item.issued?.["date-parts"]?.[0]?.join("-"),
          authors: (item.author ?? []).slice(0, 5).map((author: any) => [author.given, author.family].filter(Boolean).join(" ")),
        }));
      }
      const text = boundedText(JSON.stringify({ provider, query: params.query, notice: "Discovery results only; fetch and verify primary sources.", results }, null, 2));
      return { content: [{ type: "text", text }], details: { provider, resultCount: results.length, results } };
    },
  });

  pi.registerTool({
    name: "fetch_reference",
    label: "Fetch reference",
    description: `Fetch one public HTTPS text resource with SSRF checks, ${REQUEST_TIMEOUT_MS / 1000}s timeout, ${MAX_REDIRECTS} redirects, and a ${formatSize(MAX_RESPONSE_BYTES)} download limit. Tool output is truncated to ${DEFAULT_MAX_LINES} lines or ${formatSize(DEFAULT_MAX_BYTES)}.`,
    promptSnippet: "Fetch and inspect a candidate primary reference with provenance metadata",
    promptGuidelines: ["Use fetch_reference only for public HTTPS sources and preserve its URL, timestamp, and hash when extracting validation data."],
    parameters: Type.Object({ url: Type.String({ description: "Public HTTPS URL" }) }),
    async execute(_id, params, signal) {
      const retrievedAt = new Date().toISOString();
      const { response, body, finalUrl } = await safeFetch(params.url, signal);
      const mediaType = (response.headers.get("content-type") ?? "application/octet-stream").split(";")[0].trim().toLowerCase();
      const hash = createHash("sha256").update(body).digest("hex");
      const textual = mediaType.startsWith("text/") || ["application/json", "application/xml", "application/xhtml+xml"].includes(mediaType);
      const metadata = { requestedUrl: params.url, finalUrl, retrievedAt, status: response.status, mediaType, bytes: body.byteLength, sha256: hash };
      if (!response.ok) throw new Error(`reference fetch failed: HTTP ${response.status} (${finalUrl})`);
      const text = textual ? boundedText(new TextDecoder().decode(body)) : `[Binary content omitted: ${mediaType}, ${formatSize(body.byteLength)}]`;
      return { content: [{ type: "text", text: `${JSON.stringify(metadata, null, 2)}\n\n${text}` }], details: metadata };
    },
  });
}
