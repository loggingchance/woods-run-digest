# Dated-page sharing metadata

Build each edition's sharing metadata from that edition's date, body and
\`data/issues.json\` record. Never carry title, description or image-alt text over
from a previous edition's HTML head.

\`scripts/dated_page_metadata.py\` is standalone and can be copied into the
canonical Site source. Run it against canonical output before deploying:

\`\`\`bash
python scripts/dated_page_metadata.py YYYY-MM-DD --root /path/to/canonical/output
python scripts/dated_page_metadata.py YYYY-MM-DD --root /path/to/canonical/output --fix
\`\`\`

Add \`--web-footer\` to the \`--fix\` command to replace the obsolete web newsletter
link in canonical output before deploying that same edition. Use the approved
card on both the canonical page and its mirror: the production email cross-check
compares substantive paragraphs in their main content.

The mirror sync checks and repairs sharing metadata beginning December 29, 2026.
Valid custom titles and paraphrased descriptions are preserved. A mismatch or an
unexpected validation error produces a warning; it does not stop the morning
delivery. Existing editorial validation remains unchanged. The CLI exits nonzero
for mismatches unless \`--warn-only\` is supplied.

After making changes, verify the live dated URL with a cache-busting query string.
