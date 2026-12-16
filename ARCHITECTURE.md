# Architecture

EtymoloTree has two parts and no build step or third-party dependencies:

| File | Role |
| ---- | ---- |
| [index.html](index.html) | The whole web app: markup, CSS and JavaScript in one file. |
| [lexvo_local.py](lexvo_local.py) | Optional local helper (Python 3 standard library only). It serves the app and forwards result-page requests to lexvo.com. |
| [assets/](assets/) | Favicon and README screenshots. |

```text
Browser (index.html)
 ├─ language list ──fetch (https)──▶ raw.githubusercontent.com  (Lexvo RDF dump, once, then cached)
 └─ word lookup ────fetch /info/…──▶ lexvo_local.py ──http──▶ www.lexvo.com/info/<lang>/<word>
                    (or, without the helper: <iframe> / new tab to lexvo.com)
```

## Running modes

The app works out how it is being served from `location.protocol` and a response header, and changes behaviour to match:

| How the page is opened | Word lookup behaviour |
| ---------------------- | --------------------- |
| `http://localhost:<port>/` through `lexvo_local.py` (recommended) | Result pages are fetched through the helper, parsed, and shown as a native table. |
| `http://` from some other server | `fetch` is tried. The response has no `X-Lexvo-Local` header, so the app falls back to showing lexvo.com in an `<iframe>`. |
| `file://` (index.html opened directly) | The fetch is skipped and the iframe fallback is used. |
| `https://` (e.g. static hosting) | lexvo.com is http only, so browsers block both fetching and embedding it (mixed content). The result opens in a new tab instead. |

Browsers' same-origin policy is the reason the helper exists: a page cannot read another site's HTML unless that site allows it, and lexvo.com does not. The helper makes the request server-side and returns the page from the app's own origin.

## Local helper (`lexvo_local.py`)

- `ThreadingHTTPServer` bound to `127.0.0.1` only (not reachable from the network). The port defaults to `8000`, or is taken from the first argument. If the port is busy, it exits with a hint to try the next port.
- After starting, it opens the app in the default browser via `webbrowser.open`.
- Routes (`Handler.do_GET`):
  - `/` and `/index.html` serve `index.html`, re-read from disk on each request, so edits show on reload.
  - `/assets/favicon.svg` (query string ignored, which allows cache-busting such as `?v=2`) serves the favicon as `image/svg+xml`.
  - `/info/<lang>/<word>` is forwarded to `http://www.lexvo.com/info/<lang>/<word>`. The path must match `^/info/[A-Za-z0-9_-]+/[^/?#\s]+$`, and the target host is fixed, so the helper cannot be used as a general-purpose proxy. Requests have a 30 s timeout and a custom `User-Agent`.
  - Everything else returns `404 Not found`. Other files under `assets/` (the README screenshots) are not served.
- Errors: an HTTP error from lexvo.com is passed through with its status code (for example 404 for an unknown word). A network failure or timeout returns `502` with the error text.
- Every response carries the header `X-Lexvo-Local: 1`. The page uses it to tell that the helper (and not some other server) answered.

## Language list

The *Language* dropdown lists all ISO 639-3 languages known to Lexvo (about 8,000). The list is built in the browser and saved for later visits.

### Source

Lexvo's RDF/XML data dump (`lexvo_2013-02-09.rdf`, about 6.5 MB compressed), loaded from the National Library of Finland's mirror on GitHub (`DUMP` constant). Lexvo's own server is http only, so it could not be read from an https page; the mirror is served over https with CORS enabled.

### Streaming parse (`readLabels`)

- The response body is read chunk by chunk with `ReadableStream.getReader()` and decoded with a streaming `TextDecoder`.
- The text is split on `</rdf:Description>`. Each complete block is parsed with regular expressions; anything after the last closing tag is kept for the next chunk. This keeps memory flat and lets the UI show a live count ("N found so far…").
- Only blocks whose `rdf:about` is `http://lexvo.org/id/iso639-3/<code>` are used. Their English labels (`<rdfs:label xml:lang="en">`) are collected, with XML entities decoded by `unescapeXml`.
- The download is treated as failed if no languages were found or the closing `</rdf:RDF>` never arrived (a truncated download).

### Naming (`mainName`, `compile`)

Lexvo gives several English labels per code. `mainName` picks the everyday one:

1. An inverted name whose natural-order form also exists: "Greek, Modern" becomes "Modern Greek".
2. "X language" when plain "X" also exists: "Spanish language" becomes "Spanish".
3. Otherwise, the first label without a comma or parenthesis, with a trailing " language" removed.

`compile` turns the map into rows of `[code, name, otherNames]` (other names joined with semicolons), sorted by a punctuation- and accent-insensitive key, then by code. Codes without any label use the code as their name.

### Caching and fallback

- Compiled rows are stored as JSON in `localStorage` under `lexvo-languages-v1`. Bump the version suffix if the row format changes.
- On first visit (or if storage is unavailable), the dropdown starts with English only, the filter is disabled, and the list is built in the background.
- The footer's *Rebuild language list* button runs the build again (useful after a failed download). All storage access is wrapped in `try/catch`, so private browsing still works without caching.

## Search form

### Language filter (`fillLanguages`)

- Input is "folded" (Unicode NFD, combining marks removed, lower-cased), so "Francais" finds "Français". Each language's names are pre-folded in `useRows`.
- A language matches if the query equals its code or is a substring of any of its names. Matches are ranked: exact code, exact main name, exact other name, main name starts with the query, then everything else.
- With a query, the best match is selected automatically. Without one, the previously chosen language is restored.
- The status line shows the match count, and *Search* is disabled when nothing matches.
- Enter in the filter moves focus to the dropdown instead of submitting.
- The language used for the last search is saved in `localStorage` (`lexvo-lang`). The default is `eng`.

### Submitting

Enter in the word field or the *Search* button submits the form. The word is trimmed and NFC-normalised, but its case is kept: Lexvo entries are case-sensitive ("polish" and "Polish" are different words).

## Lookup and results

### `lookup(code, word)`

1. Builds `/info/<code>/<word>` (URI-encoded) and the matching lexvo.com URL, which is always offered as an "Open on lexvo.com" link.
2. Each call takes an increasing id. When the response arrives, it is dropped if a newer search has started since, so a slow request cannot overwrite a newer result.
3. Clears the previous table and iframe, then picks a running mode (see above).

### `fetchPage(path)`

Returns `null` when the helper is not available: the page is not served over `http:`, the request failed, or the `X-Lexvo-Local` header is missing. The client timeout is 40 s, longer than the helper's 30 s, so the helper's own error message arrives first. Otherwise it returns one of:

- `{ missing: true }` on 404: "No entry for … Check the spelling, capitals and language."
- `{ error }` on other failures. A 502 means lexvo.com could not be reached.
- `{ rows }` on success. The body is decoded using the charset from `Content-Type` (default UTF-8) and passed to `parseResults`.

### Parsing (`parseResults`)

lexvo.com returns a full HTML page. The parser does not depend on specific ids or classes:

- The HTML is parsed with `DOMParser` (inert: no scripts run, no resources load).
- Tables that contain another table or an `<input>` (page layout, search form) are skipped.
- In each remaining table, every row with at least two cells gives one entry: the first cell is the relation (trailing colon removed). An empty first cell continues the previous relation, which matches Lexvo's layout of one heading over several rows.
- The value cells are flattened into `{ text, href }` items. A cell is split into its individual links only if the link texts account for all of the cell's word characters; otherwise the whole cell text is kept as one item, so no text is lost.
- The table that yields the most rows is taken to be the results table.

If no rows are found (unexpected page layout) or the helper is not running, the original lexvo.com page is shown in a sandboxed `<iframe>` instead, with an explanation.

### Rendering (`showTable`)

- Builds a two-column table: the relation in a `<th scope="row">`, shown only on its first row, and the values comma-separated.
- All text is inserted with `textContent` and `append` (never `innerHTML`), so content from lexvo.com cannot inject markup.
- Links are resolved against the lexvo.com page URL, with `;jsessionid=…` removed. Plain-text cells that are bare URLs also become links. Only `http:` and `https:` links are made clickable; anything else is shown as text.
- Links to other Lexvo entries (`lexvo.com/info/<lang>/<word>`) are opened in the app: `openWord` puts the word in the form, selects its language (clearing the filter), and runs a new lookup. Ctrl, Cmd or Shift-click keeps normal browser behaviour (new tab or window). Other links open in a new tab with `rel="noopener"`.

## Styling and theming

- Colours are CSS custom properties on `:root` defined with `light-dark()`, with `color-scheme: light dark`, so the app follows the system theme with no JavaScript.
- Layout is a single centred column (`max-width: 46rem`) with full-width, 48 px tall controls, suitable for phones.
- The fallback iframe is forced to `color-scheme: light` with a white background, because lexvo.com pages are not themed for dark mode.
- The favicon is an SVG exported from draw.io.

## Known limitations

- Depends on lexvo.com's HTML structure and availability; the parser is heuristic.
- The language list comes from the 2013 Lexvo dump and a third-party mirror.
- No etymology tree view yet: results are shown as a flat relation table. The tree representation described in the README is future work.
- Full functionality (native table, in-app navigation) requires `lexvo_local.py`. Static https hosting can only open results in new tabs.
