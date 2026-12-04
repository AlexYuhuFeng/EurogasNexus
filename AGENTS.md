<!-- EUROGAS_ARCH_V2_AUTONOMY_BEGIN -->
# Eurogas Nexus Architecture V2 autonomous-development rules

1. Read `docs/engineering/Architecture-V2/CODEX_ENTRYPOINT.md` first.
2. Read `docs/engineering/ARCHITECTURE_V2_EXECUTION_STATE.md` before planning work.
3. Codex retains planning, architecture and integration review. Per the owner's 2026-10-28 instruction, use the approved local DeepSeek Harness with DeepSeek V4.1 Flash1017 (`deepseek-flash`), max reasoning, for bounded implementation; parallel DeepSeek tasks are authorized. Keep credentials outside the repository and review/test changes before committing.
4. No big-bang rewrite.
5. No new microservices/Kubernetes/Kafka/service mesh/datastore without reviewed ADR and measured need.
6. Preserve FastAPI, React, Tauri, PostgreSQL/Alembic and existing security/release/DR foundations unless an approved migration says otherwise.
7. Work mode/persona never grants backend authority.
8. No trade execution, order submission, nomination or settlement. The product may pre-fill an
   order in the firm's own execution tool; a trader confirms every order there, and the product
   never sends one by itself (owner, 2026-11-27). The ETRM is the sole authoritative record of
   trades. The product may keep a provisional copy of the desk's trades, from the venues' trade
   feeds and from a phone trade recorded once, and may pre-fill an ETRM ticket for it; the ETRM's
   booking replaces the copy and wins on any difference, and the product never edits or deletes a
   booking in the ETRM (owner, 2026-12-04; ADR Decision 44).
9. A new page needs a job and workflow that no existing page serves, written down in the design
   system's Pages guide; otherwise the capability joins the page whose job it serves. A technical
   module earns no page because it exists, and each piece of information has one home: link to the
   page that owns it instead of repeating it (owner, 2026-12-04).
10. Use bounded tasks, focused tests, explicit checkpoint updates and deterministic gates.
11. Stop for Architecture V2 hard STOP conditions.
12. Never commit secrets. `DEEPSEEK_API_KEY` stays outside the repository.
13. Never run two active autonomous supervisors against the same working tree.
14. No automatic push/merge unless separately authorised by a human.
<!-- EUROGAS_ARCH_V2_AUTONOMY_END -->
15. Before every push run `scripts/ci/pre_push_check.sh` (install it as `.git/hooks/pre-push`).
    It refuses untracked source files and runs the fast gates a clean checkout runs; `main`
    broke on 2026-10-30 because a pushed commit imported a module that existed only in the
    worker's tree.
16. A push to `main` is not done until the hosted CI run for that commit is green. If it is
    red, fixing it comes before any new feature work. Prefer a pull request with required
    checks (see `docs/engineering/CI_AND_BRANCH_PROTECTION.md`).
17. Users are commercial gas traders, analysts and risk staff who trade on Trayport or
    exchange screens. Follow `docs/product/UX_REFERENCE.md` "Trader-first presentation
    rules": desk names and native units, prices first, provenance on demand, and no
    simulated price that can be read as a market price.
18. The product is sold commercially: no dependency, dataset, tile service or API whose
    terms exclude commercial use (see `docs/legal/`). Licensed market data comes only
    through the customer's own entitlement.
19. Live by default (owner, 2026-11-19). A calculation takes its inputs from connected live or
    public sources and from the firm's own records; the user chooses from what exists (a picker
    of valid contracts in execution, not a typed contract id). Manual entry stays possible where
    it is needed, and the result then states which inputs were entered by hand. Changing a data
    source (a licensed vessel feed instead of public AIS) changes accuracy, never the
    calculation. See `docs/product/UX_REFERENCE.md`. What the desk needs and is publicly
    published, the product fetches from where it is published, when it is published, only where
    the publisher's terms allow storing it (recorded in `docs/legal/DATA_SOURCE_TERMS.md`), and
    tells the desk; what may not be fetched is kept by hand, marked so, with a dated reminder to
    check it against the publisher's page (owner, 2026-11-28).
20. Keep the firm's private names out of the repository: never name the firm's own ETRM product
    or its counterparties in code, tests, docs or samples; samples use invented names and say so
    (desk review, 2026-12-03).
