# Validation record

Checked on 5 November 2026 in the authoring environment.

## Completed

All Python source files passed compilation. Eight standard-library tests passed after fixing explicit SQLite connection cleanup on Windows.

1. Orders and memories stay scoped to the selected customer.
2. A delayed parcel cannot receive a lost-parcel refund proposal.
3. A courier status change invalidates the old plan and permits a fresh proposal.
4. A replacement is blocked when stock is zero.
5. Retrying the same pending proposal reuses the case.
6. Memory is retrieved successfully by a separate Python process.
7. Invalid action names and policy identifiers are rejected.
8. Reinitialization preserves modified order state.

## Pending runtime verification

The environment could not resolve package download hosts for Python 3.12 or PyPI. Streamlit, Chroma, Google Gen AI and MCP dependencies could not be installed here. Consequently the browser UI, real MCP interaction, model download and vector retrieval were not executed in this environment. There was no configured Gemini key, so live LLM behaviour was not tested.

The integration verification script and in-app diagnostics are included for execution after setup. Use the exact demo sequence and export actual evidence before submission. This record distinguishes tested storage logic from the integration checks still required.
