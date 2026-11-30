# Source, video and submission access checklist

The agents prepared everything locally. These steps need the team (a person), because they
publish something or use the team's identity. Do them in order and tick each one.

Deadline: **Tue 1 Dec 2026, 03:30 Eastern (Toronto)**. Portal: https://www.studentchakra.com/hackathons/2

## Before publishing the source

- [ ] Confirm no secrets in git: `git log -p | Select-String -Pattern "AIza|sk-|x-goog-api-key"`
      should return only code that names the header, never a value.
- [ ] Confirm `api/tariff_trail.sqlite3`, `.venv`, `web/node_modules`, `data/raw/cross/` are not
      committed (`git ls-files` check). Raw CBP downloads stay local (they hold signed URLs).
- [ ] Create a public repository and push the `main` branch. Paste the URL into `SUBMISSION.md`.
- [ ] Open the repository URL in a private (signed-out) browser window and confirm it loads.

## Video

- [ ] Watch the recorded workflow in `evidence/submission/video/` from start to end.
- [ ] Decide on narration: the files have on-screen captions; add a voice-over only if the team
      wants one. Keep the SIMULATED EXTRACTION caption on any take that used the recorded
      response.
- [ ] Upload to a host the rules accept (for example YouTube unlisted or public). Confirm it
      plays in a signed-out window. Paste the URL into the form.

## Form fields

- [ ] Project name, summary and description from `SUBMISSION.md`.
- [ ] Decision map, accountability and test cases: paste or link `docs/submissions/*.md`.
- [ ] Team names and roles **[USER]**; eligibility and rule attestations **[USER]**.
- [ ] Development process paragraph: confirm the wording is accurate for the team.
- [ ] After submitting, open the public project page signed out and check every link.
