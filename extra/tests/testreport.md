# Jervis Test Report

**Total: 924 | Passed: 924 | Failed: 0 | Skipped: 0**
**Pass Rate:** 100%

## Summary by Test Suite
| Suite | Tests | Pass | Fail | Skip |
|-------|-------|------|------|------|
| test_01_config_structured_utils | 53 | 53 | 0 | 0 |
| test_02_memory | 112 | 112 | 0 | 0 |
| test_03_brain | 133 | 133 | 0 | 0 |
| test_04_llm_backends | 123 | 123 | 0 | 0 |
| test_05_tools | 108 | 108 | 0 | 0 |
| test_06_bus_engine_actors | 56 | 56 | 0 | 0 |
| test_07_autonomy_swarm_dag | 78 | 78 | 0 | 0 |
| test_08_life_wellness_relationship_guardian | 107 | 107 | 0 | 0 |
| test_09_self_learning_research_code_docs | 92 | 92 | 0 | 0 |
| test_10_io_plugins_assistant_integration | 62 | 62 | 0 | 0 |

## Source Files Fixed (8 source + 3 test adjustments)
- `jarvis_ai/db_client.py` — SQLite connection leak in error paths
- `jarvis_ai/llm.py` — missing `_looks_like_shell_command` function
- `jarvis_ai/orchestrator/action.py` — `requires_approval()` checks priority >= 8
- `jarvis_ai/orchestrator/defense_actions.py` — set priority on all defense actions
- `jarvis_ai/code_interpreter.py` — empty code validation, forbidden functions expanded
- `jarvis_ai/life_context.py` — "Command Prompt" recognised as terminal
- `jarvis_ai/workspace_rag.py` — missing `import asyncio` in `stop()`
- `jarvis_ai/tools.py` — register `generate_text` tool

## Fixes in This Session
- `test_01_config_structured_utils.py` — **8 env-override tests unskipped**: replaced `@pytest.mark.skip` with `_override_and_reload` helper that temporarily moves `.env` aside, sets env vars, reloads config module, and restores everything in `finally`. All 8 tests now pass.
- `.gitignore` — added `extra/tests/test_storage/` to ignore test-generated storage artifacts.

## Notes
- **924/924 tests pass (0 failed, 0 skipped)**
- **100% pass rate** across all 10 test suites
- Python 3.14.4 / pytest 9.0.3 / Windows