# Codex Model Selection Design

**Date:** 2026-05-22

**Goal:** Restore Codex desktop to a state where the model picker can show multiple available models instead of being pinned to a single hard-coded default.

**Current State**

- `C:\Users\song\.codex\config.toml` is reduced to only:
  - `model = "gpt-5.4"`
  - `model_reasoning_effort = "high"`
- `C:\Users\song\.codex\config-new.toml` contains the fuller custom provider configuration that previously allowed `gpt-5.5`.
- Local logs show successful sessions using `gpt-5.5`, so the client/provider path has worked before.
- `models_cache.json` currently reflects an older model list and may prevent the UI from refreshing immediately.

**Recommended Approach**

Restore the full provider-aware configuration into `config.toml`, keep a stable default model to avoid startup failures, and rotate the model cache so the next Codex launch refetches the available model list.

**Why This Approach**

- It fixes the current root cause: the active config is too minimal and effectively locks the UI onto one model.
- It preserves the custom provider setup instead of discarding it.
- It is reversible and lower risk than deleting broader Codex state.

**Design Details**

- Replace the active `config.toml` content with the provider/trust/window settings currently stored in `config-new.toml`.
- Set the default model to `gpt-5.4` for stability while keeping the provider capable of exposing other models such as `gpt-5.5`.
- Keep `model_reasoning_effort = "medium"` to match the fuller config.
- Preserve existing trusted project entries and the custom provider endpoint.
- Move the current `models_cache.json` aside so the UI is forced to repopulate the model list on next startup.

**Expected Outcome**

- Codex starts with the custom provider configuration restored.
- The model picker is able to repopulate from the provider instead of staying pinned to the one-line config default.
- `gpt-5.5` may reappear if the provider currently exposes it and the account has enough quota.

**Known Risk**

If the custom provider currently hides `gpt-5.5` because of quota or entitlement, the picker may still omit it even after this repair. In that case, the configuration is still correct; the remaining issue is provider-side availability.
