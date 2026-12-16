# Architecture

EtymoloTree has two parts and no build step or third-party dependencies:

| File | Role |
| ---- | ---- |
| [index.html](index.html) | The whole web app: markup, CSS and JavaScript in one file. |
| [lexvo_local.py](lexvo_local.py) | Optional local helper (Python 3 standard library only). It serves the app and forwards result-page requests to lexvo.com. |
| [worker/](worker/) | Cloudflare Worker doing the same forwarding for the GitHub Pages copy of the app. |
| [assets/](assets/) | Favicon and README screenshots. |

```text
Browser (index.html)
 ├─ language list ──fetch (https)──▶ raw.githubusercontent.com  (Lexvo RDF dump, once, then cached)
 └─ word lookup ────fetch /info/…──▶ lexvo_local.py (local) ──http──▶ www.lexvo.com/info/<lang>/<word>
                                 or Cloudflare Worker (GitHub Pages)
                    (or, without either: <iframe> / new tab to lexvo.com)
```

## Setup

There is nothing to build or install for the app itself. Pick one of the two setups below.

### Local setup (Python server)

Requirements: Python 3.7 or newer, a current browser (Chrome/Edge 123+, Firefox 120+, Safari 17.5+, for CSS `light-dark()`), and an internet connection.

1. Get the code:

   ```sh
   git clone https://github.com/CCernusca/etymolotree.git
   cd etymolotree
   ```

2. Start the helper:

   ```sh
   python lexvo_local.py          # Windows: py lexvo_local.py; macOS/Linux: python3 lexvo_local.py
   python lexvo_local.py 8080     # optional: another port (default 8000)
   ```

   It prints `EtymoloTree is running at http://localhost:8000/` and opens that address in the default browser. If the port is taken, it exits with a suggestion to try the next one.

3. On the first visit, the browser downloads the Lexvo dump (about 6.5 MB) and builds the language list; the count under *Language* shows progress. The list is then cached in the browser, so later visits start immediately. English is usable during the build.

4. Stop the server with Ctrl+C.

Always use the `http://localhost:<port>/` address. Opening `index.html` directly (`file://`) works, but results are only shown as the embedded lexvo.com page, not as a table.

### Cloud setup (GitHub Pages + Cloudflare Worker)

GitHub Pages hosts `index.html` and `assets/`. The Cloudflare Worker replaces the Python helper for word lookups.

Requirements: the repository on GitHub, a free [Cloudflare account](https://dash.cloudflare.com/sign-up), and Node.js (current LTS) for the `npx wrangler` command.

1. **Set the allowed origin.** In [worker/worker.js](worker/worker.js), `ALLOWED_ORIGINS` must contain the address the site will be served from, as an origin only: scheme and host, no path and no trailing slash. For a Pages project site, that is `https://<github-user>.github.io` (currently `https://ccernusca.github.io`). If you add a custom domain later, add it here too.

2. **Deploy the Worker:**

   ```sh
   cd worker
   npx wrangler login     # opens the browser to authorise Wrangler with your Cloudflare account
   npx wrangler deploy
   ```

   On the first deploy, Cloudflare may ask you to choose a `workers.dev` subdomain for the account. The command prints the Worker's address, for example `https://etymolotree-proxy.<subdomain>.workers.dev`.

3. **Check the Worker** (optional):

   ```sh
   curl -i https://etymolotree-proxy.<subdomain>.workers.dev/info/eng/Spain
   ```

   Expect `HTTP 200`, an `X-Lexvo-Local: 1` header and lexvo.com's HTML. A request with `-H "Origin: https://example.com"` should get `403`.

4. **Point the page at the Worker.** In [index.html](index.html), set the `WORKER` constant (in the "Results" part of the script) to the address from step 2, with no trailing slash:

   ```js
   const WORKER = 'https://etymolotree-proxy.<subdomain>.workers.dev';
   ```

5. **Commit and push** the changes to the `main` branch.

6. **Enable GitHub Pages.** In the repository on GitHub, go to *Settings → Pages*. Under *Build and deployment*, set *Source* to *Deploy from a branch*, choose `main` and `/ (root)`, then *Save*. The first deployment takes a minute or two; its progress is shown under the *Actions* tab. The site is then live at `https://<github-user>.github.io/etymolotree/`.

7. **Test in the browser.** Open the site and search for a word (e.g. "Spain", English). The results should appear as a table. In the browser's developer tools, the *Network* tab should show a request to the `workers.dev` address with status 200.

Updating later:

- Changes to `index.html` or `assets/`: commit and push; Pages redeploys automatically.
- Changes to `worker/worker.js`: run `npx wrangler deploy` in `worker/` again. Pushing alone does not update the Worker.

Troubleshooting:

| Symptom | Cause |
| ------- | ----- |
| Each search opens lexvo.com in a new tab | `WORKER` is still empty, or the deployed `index.html` is an older version. |
| "the lookup service could not be reached" | The Worker is not deployed or its address is wrong, or the site's origin is missing from `ALLOWED_ORIGINS` (the 403 reply has no CORS header, so the browser reports a network error). |
| The language list does not load | No access to `raw.githubusercontent.com`. Retry with *Rebuild language list* in the footer. |
| The favicon is missing after an update | The browser cached the old one. Hard-reload, or change the `?` query on the icon link in `index.html`. |

The free Workers plan allows 100,000 requests per day, and the Worker's one-day cache means repeat lookups of the same word do not reach lexvo.com.

## Running modes

The app works out how it is being served from `location.protocol` and a response header, and changes behaviour to match:

| How the page is opened | Word lookup behaviour |
| ---------------------- | --------------------- |
| `http://localhost:<port>/` through `lexvo_local.py` (recommended) | Result pages are fetched through the helper, parsed, and shown as a native table. |
| `http://` from some other server | `fetch` is tried. The response has no `X-Lexvo-Local` header, so the app falls back to showing lexvo.com in an `<iframe>`. |
| `file://` (index.html opened directly) | The fetch is skipped and the iframe fallback is used. |
| `https://` (GitHub Pages) with `WORKER` set | Result pages are fetched through the Cloudflare Worker, parsed and shown as a table. If no table is found or the Worker is unreachable, only the "Open on lexvo.com" link is offered, since an http page cannot be embedded in an https one. |
| `https://` with `WORKER` empty | lexvo.com is http only, so browsers block both fetching and embedding it (mixed content). The result opens in a new tab instead. |

Browsers' same-origin policy is the reason a proxy is needed: a page cannot read another site's HTML unless that site allows it, and lexvo.com does not. The proxy makes the request server-side and returns the page either from the app's own origin (local helper) or with CORS headers (Worker).

The proxy is chosen by the `PROXY` constant in `index.html`: `''` (same origin) on `http:`, the `WORKER` URL on `https:`, and `null` (no proxy) otherwise.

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

## Cloudflare Worker (`worker/`)

[worker/worker.js](worker/worker.js) is a module Worker with the same contract as the local helper, so `index.html` treats both alike:

- Only `GET /info/<lang>/<word>` (same regex, no query string) is forwarded to `http://www.lexvo.com`. Everything else returns 404, so the Worker cannot be used as a general-purpose proxy.
- CORS: requests whose `Origin` is not in `ALLOWED_ORIGINS` (`https://ccernusca.github.io`) get 403. Allowed origins get `Access-Control-Allow-Origin` and `Access-Control-Expose-Headers: X-Lexvo-Local`, so the page can read the marker header. Requests without an `Origin` (curl) are served, but browsers on other sites cannot read the responses. `OPTIONS` preflights are answered, although the page's plain GET does not need one.
- Upstream responses are cached at Cloudflare's edge for a day (`cf.cacheTtl`), to keep load on lexvo.com low.
- Status mapping matches the helper: upstream errors pass their status code through, and network failures and timeouts (30 s) return 502. Every response carries `X-Lexvo-Local: 1`.

It is deployed with Wrangler using [worker/wrangler.toml](worker/wrangler.toml); see *Cloud setup* under [Setup](#setup).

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
- Full functionality (native table, in-app navigation) requires a proxy: `lexvo_local.py` locally, or the deployed Worker on GitHub Pages. Without one, results open in an iframe (http) or a new tab (https).
- lexvo.com answers 200 with a page that has no results table for unknown words, so "no entry" is reported as "no results table found".
