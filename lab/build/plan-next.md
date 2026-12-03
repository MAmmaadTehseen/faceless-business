# Owner decisions 2026-12-03
- Budget: owner raised the lab API cap from $15 to $25 on 2026-12-03. Owner: no word list, let AI pick.
- Planet Short: Pro builds (lab/run_pro_planet.sh <round>), the main session judges into lab/judge/planet-r<N>.md, owner makes the final pick.
- Then Short 6: Ten Tongues chant. One word in five languages, Kokoro/Piper words on the beat over a code-made beat, two flat characters, big word cards. No singing yet.
- Then the other four Shorts, copying the planet craft.
- Real singing only if the owner likes the chant: ACE-Step (Apache 2.0) on AWS, GPU quota requested, plan upgrade needs the owner's yes. No Kaggle (non-commercial terms).

## Owner rule 2026-12-03: test the way it will run in production
- Production path: GitHub Actions runner, unattended, LunaRoute / Claude API only (no Pro login, no laptop, no main-session judge), automated gates and a model judge, fixed budget per Short, retries and failures logged.
- Anything that only worked because of Pro, the laptop or a human judge must be listed as NOT production-proven.
- Every run records cost, model, tokens, minutes and rounds. Two-tier design to test: (A) one-off scene kit built once by a strong model, (B) daily Short = topic + facts + script + scene parameters filling a tested kit scene, no new animation code.
- Cost analysis: one-off build cost vs per-Short cost, GitHub minutes, storage, monthly total at 1 and 2 Shorts a day, against the $100 budget.
- Owner OK 2026-12-03: push lab code to a separate branch of the public repo for a GitHub test (no refs, no secrets, no private notes).
- LunaRoute and Claude API must be switchable per step in the daily path; test both on the same Short and record cost and judge score.
