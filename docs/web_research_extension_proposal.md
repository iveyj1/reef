# Proposed Pi Web Research Extension

## Need

The project needs traceable public test data for a complete vapor-compression operating point. The current tool set has no web search or HTTP retrieval tool. Local CoolProp source provides properties but not an appliance ground-truth dataset.

## Implementation status

Implemented at `.pi/extensions/reference-research.ts` after user approval. It registers two read-only tools:

- `web_search_references`: query a configured search provider for papers, manufacturer performance tables, AHRI/NIST datasets, and compressor maps.
- `fetch_reference`: retrieve one HTTP(S) resource and return text plus provenance metadata.

The extension should use `pi.registerTool()` and built-in `fetch`, pass the execution `AbortSignal`, and truncate output with Pi's `truncateHead` limits. It needs no file-write capability.

## Required safeguards

- Allow only `https:` URLs by default.
- Reject localhost, private-network, link-local, and file URLs to limit SSRF.
- Limit redirects, response bytes, and request duration.
- Report final URL, retrieval timestamp, HTTP status, media type, and content hash.
- Keep citations and downloaded artifacts separate from interpreted fixture data.
- Do not claim that search snippets are source evidence.
- Require a user-reviewed source record before numbers enter a validation fixture.
- Prefer stable primary sources: standards bodies, government labs, peer-reviewed repositories, and manufacturer technical literature.

## Search priorities

1. Complete R290 residential AC or heat-pump laboratory dataset.
2. R290 compressor calorimeter map with mass flow, capacity, and power.
3. If R290 system data is inadequate, a complete R410A residential AC dataset or R134a refrigeration bench dataset, implemented as an explicitly labeled validation variant.
4. Public equipment rating data for coarse air-side screening only.

## Output contract

Each search result should include title, URL, publisher/domain, date when available, and snippet. Each fetched source should include provenance metadata and bounded text. Source extraction into project fixtures remains a separate reviewed step.

## Installation

Per Pi extension documentation, use project-local `.pi/extensions/` for auto-discovery after the project is trusted, then `/reload`. Test a draft with:

```bash
pi -e ./.pi/extensions/reference-research.ts
```

Crossref search works without credentials. Brave search is optional and requires `BRAVE_SEARCH_API_KEY`. The extension was load-tested with:

```bash
pi -e ./.pi/extensions/reference-research.ts --list-models
```

Reload Pi with `/reload` to activate the project-local tools in an existing trusted session.
