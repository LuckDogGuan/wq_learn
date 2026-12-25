# GLOSSARY

Domain terms for this WorldQuant BRAIN D1 research repo (`AGENTS.md` is authoritative for rules).

- **Seven layers**: `Dataset` -> `Data Field` -> `Operator` (never blacklisted globally) -> `Template` -> `Expression` -> `Simulation Settings` -> `Alpha`.
- **RA / PPA**: Regular Alpha vs Power Pool Alpha tracks (kept separate).
- **Stage 1–4**: Wide screen -> light tuning -> single-axis refinement -> correlation & delivery.
- **Dual-branch**: `min(rank(A), rank(B))` / `reverse(min(...))`.
- **SC / PC**: Self-correlation (`< 0.65`) and production correlation (`< 0.70`).
- **Unlit / Lit Pyramid Tower（未点亮塔口径铁律）**: A pyramid cell `(region, delay, category)` is **lit ONLY when `alphaCount >= 3`**. Counts `0`, `1`, and `2` (`count < 3`) are ALL **unlit** (`未点亮塔`) and eligible for tower-lighting priority (`2/3` = 1 away, `1/3` = 2 away, `0/3` = 3 away). Never treat `1/3` or `2/3` as lit!
- **Margin (bp)**: Delivery tie-breaker when all gates pass.
- **`Useful` / `SC_PASS` / `PPA_Useful`**: Delivery tags (`Useful` = all pass + highest Margin; `SC_PASS` = RA 0-FAIL + SC pass, PC >= 0.70 or cluster runner-up).
- **`PENDING_RECONCILE` / `RESULTS_UNOBSERVED`**: Unconfirmed platform answer after transient error / 1 read-only check.
- **`PC_STUCK_DORMANT` / `STALLED_DORMANT_AFTER_3_ROUNDS`**: Shelved after 3 rounds without progress.
- **Evidence tags**: `[V]` verified, `[R]` reported, `[C]` coordinate-bound, `[U]` unverified.
- **两层并发统一口径（永久铁律：`总在途 = 外层并发槽 × 内层每批条数`）**:
  - **外层 = 并发槽 (`max_slots` + `region_caps`)**：**严格锁定 `3~4` 槽（硬上限 `<= 4` 槽，绝不允许超 4 槽）**；单区硬上限 `GLB <= 3` 槽、其余地区各 `<= 4` 槽。开启多地区混跑 (`multi_region_mix=on`) 后，在 `max_slots=4` 内自动按 `GLB (1 槽, weight=2) + 快区 EUR/USA/GBR/IND/ASI (2 槽, weight=1×2)` 或 `2 槽 EUR + 2 槽 GBR` 满载运转。
  - **内层 = 每批条数 (`batch_size` / `region_batch_sizes`)**：单路 Multi-Sim 内打包的 Alpha 数量，支持 **`4 / 6 / 8`** 档位免重启热调（`wq_os_ctl.py set-batch --size 8 --region GLB:4`）；默认 **`GLB = 4` 条/批**（防 `too much resource`）、非 GLB 快区 **`= 8` 条/批**。
- **ARC / RAA 父本与子本（路线⑧，设计中未启用）**: `REGION_AGNOSTIC / ALL` 模拟返回 `RA_PARENT` 父本与按地区展开的 `RA_CHILD` 子本。路线⑧的外槽固定 1（在途父本批次数），内批只取 `8 → 7 → 6` 个父表达式。每个父本最多展开 4 个子本，平台并发按子本配额之和核算。`7` 只适用于⑧，不进入普通 `4 / 6 / 8`。⑧使用本地状态 `ARC_*`，两区基础达标但 SC 待算记 `ARC_SC_PENDING`，不使用 `Useful` / `SC_PASS` 等 RA 标签。见 [ADR-0004](docs/adr/0004-arc-route8-isolation.md)。
