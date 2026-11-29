# Card sonnet-08: independent security, test and contract review (read-only)

Lane L6. You did not write this code. Review the wave-08 diff against `briefs/ingestion-08-plan.md` (locked contracts and limits) and the two worker cards.

Focus, in order:
1. SSRF: every way to reach a non-public address (literal forms, IPv6 and mapped forms, DNS returning mixed answers, redirects, DNS rebinding between check and connect, ports, userinfo, scheme tricks), byte and time limits actually enforced while streaming.
2. Provenance and honesty: no fact can come from a photo observation unless allowed; no inference from silence; limitation text is never evidence; OCR/photo confidence cap reaches the gate so broker review is required; page numbers and offsets are correct; derived text stays untrusted and passes the instruction detector.
3. Failure safety: no case is written on any ingestion failure; errors leak no provider bodies, keys, internal IPs or stack traces; audit events exist; the original-download endpoint cannot serve active content.
4. Backward compatibility: `POST /cases` unchanged; older stored cases load; existing tests unchanged in meaning (look for weakened or deleted assertions).
5. Tests: do the new tests prove the behaviour, or only mock it away? Name concrete missing cases.
6. UI truthfulness: copy and demo mode never claim reading that did not happen.

Do not edit files. Run the Python suite and the web build if useful (pytest needs `-p no:cacheprovider --basetemp <scratch>`; avoid ports 8000, 5173, 5174). Reply with findings ranked by severity, each with file:line, a concrete failure scenario, and a suggested fix; then a one-line verdict: accept or block.
