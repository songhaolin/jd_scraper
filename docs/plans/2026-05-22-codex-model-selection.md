# Codex Model Selection Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Restore Codex desktop model switching by reactivating the full provider configuration and forcing a fresh model-list discovery.

**Architecture:** The active Codex configuration file is currently too minimal and hard-pins the UI to one model. The fix is to promote the known-good provider configuration into the active config, keep a stable default model, and rotate the cached model list so the next app launch refreshes the picker state.

**Tech Stack:** Codex desktop config (`.toml`), PowerShell file operations, Codex cache files

---

### Task 1: Record the configuration repair design

**Files:**
- Create: `docs/plans/2026-05-22-codex-model-selection-design.md`
- Create: `docs/plans/2026-05-22-codex-model-selection.md`

**Step 1: Write the design summary**

Document the root cause, recommended repair, and expected outcome for the Codex model picker.

**Step 2: Verify the planning files exist**

Run: `Get-ChildItem C:\Users\song\Desktop\jd_scraper\docs\plans`
Expected: both `2026-05-22-codex-model-selection-*.md` files are present.

### Task 2: Restore the full active Codex configuration

**Files:**
- Modify: `C:\Users\song\.codex\config.toml`
- Reference: `C:\Users\song\.codex\config-new.toml`

**Step 1: Replace the minimal config with the provider-aware config**

Set:
- `model_provider = "codex"`
- `model = "gpt-5.4"`
- `model_reasoning_effort = "medium"`
- `disable_response_storage = true`
- `approvals_reviewer = "user"`

Copy forward:
- `[model_providers.codex]`
- trusted `[projects.*]`
- `[windows]`
- `[notice.model_migrations]`
- `[tui.model_availability_nux]`

**Step 2: Verify the file contents**

Run: `Get-Content C:\Users\song\.codex\config.toml`
Expected: the full provider config is present and the default model is `gpt-5.4`.

### Task 3: Refresh model discovery state

**Files:**
- Rotate: `C:\Users\song\.codex\models_cache.json`

**Step 1: Move the stale cache aside**

Run: `Move-Item C:\Users\song\.codex\models_cache.json C:\Users\song\.codex\models_cache.json.bak`
Expected: `models_cache.json` is removed from its original location and a backup exists.

**Step 2: Verify the cache backup exists**

Run: `Get-Item C:\Users\song\.codex\models_cache.json.bak`
Expected: the backup file is listed.

**Step 3: Restart Codex desktop**

Manual action: fully quit and reopen Codex desktop.
Expected: Codex recreates `models_cache.json` and the model picker refreshes from the provider.

### Task 4: Validate the repaired state

**Files:**
- Verify: `C:\Users\song\.codex\config.toml`
- Verify: `C:\Users\song\.codex\models_cache.json`

**Step 1: Confirm the active config is still the full version**

Run: `Get-Content C:\Users\song\.codex\config.toml`
Expected: the provider config remains intact after restart.

**Step 2: Confirm the model cache is regenerated**

Run: `Get-Item C:\Users\song\.codex\models_cache.json`
Expected: a fresh file exists with a new timestamp.

**Step 3: Check the UI**

Manual action: open the model selector in Codex.
Expected: multiple model choices are available if the provider currently exposes them.
