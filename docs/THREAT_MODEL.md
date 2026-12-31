# Threat model

## Assets

Uploaded file bytes (CSV, Excel, JSON), derived metrics and previews, exported issue lists.

## Trust boundaries and controls

- There are no accounts and no approval or audit records. Hosted requests must attest that the file is non-personal, and Thai national ID or phone patterns block approval.
- Gzip uploads are inflated with a hard output cap and rejected if more remains, which limits decompression-bomb risk. `/api/redact` rewrites the uploaded file without chosen columns and returns it in the same request; nothing is stored, and it applies the same non-personal attestation on the hosted service.
- `problem_rows` in an analysis response repeats up to 500 original rows (cell text capped at 120 characters) from the file the user just uploaded; it is part of the same no-store response.
- Excel input reads cached cell values only. Formulas, macros and external links are never evaluated, and decompressed workbook size is capped at 50 MB.
- Extension, byte, row, column, parser, metadata, rule-count, and string-length limits reduce malformed-input and resource-exhaustion risk.
- No-store responses, no application persistence, and a restrictive browser security policy reduce unintended retention and content injection risk.

- A snapshot (`.datalens.json`) is created in the browser and opened in the browser; nothing is stored on the server. Its content is untrusted on opening: the shape is checked, text fields are length-limited and everything is rendered as text. A snapshot can be edited by anyone who holds it, so it is a convenience for sharing, not evidence; approval needs the original file.
- Ignored warnings are codes chosen by the user (at most 50, 120 characters each) sent with the analysis request and kept in the browser; they only hide named, column-based warnings from the verdict and never affect the located issue lists.
- Follow-up owners, dates and notes and remembered per-file settings stay in the browser (memory, snapshot files and `localStorage`); remembered settings hold choices only, never file contents.

## Residual risks

Formula-like values are shown as text in the browser and HTML report. The CSV issue and summary exports prefix such values with an apostrophe, and the Excel exports write every string as a text cell, so spreadsheet software does not run them. Uploaded facts can be false despite valid structure. The hosted API allows 30 analysis or redaction requests per client address per minute, counted in each instance's memory; serverless instances do not share that count, so a global limit needs a platform firewall rule. A compromised browser can access any file the user chooses to upload. Rule templates live in the browser local storage and contain column names and thresholds only. The current audit record is portable rather than centrally retained.

