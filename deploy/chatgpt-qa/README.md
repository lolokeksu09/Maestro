# Restricted remote Maestro QA

Uses Maestro's original stdio MCP server and the official Python MCP SDK.
A single-owner bearer-authenticated, stateless Streamable HTTP adapter exposes
four operations: list approved flows, inspect a dedicated Android emulator,
capture its screen and execute an owner-approved flow. It does not expose
arbitrary inline YAML, environment overrides, caller-supplied paths, cloud
submissions, viewer URLs or arbitrary device serials.

## Deployment constraints

Only a disposable, isolated QA VM with Android SDK, Java 17+, Python 3,
one dedicated connected Android emulator and a built Maestro CLI is supported.
Never use a personal phone, production credentials or a shared ADB server.
The operator must own and review the **entire** read-only flow workspace,
including nested scripts, assets, and referenced flows; the adapter is not a
sandbox for untrusted YAML. Files must remain immutable to the service user.
The top-level approved flow hashes are recorded on startup; re-review changes.
The single worker serializes device actions. The original CLI runs on demand
via stdio. A timeout is not proof that an action was rolled back.

Set QA_DEVICE to the actual emulator serial, QA_FLOW_ROOT to the absolute
reviewed workspace, QA_APPROVED_FLOWS to comma-separated YAML basenames
without extension, QA_MAESTRO_BIN to the verified built CLI executable,
ANDROID_HOME to the Android SDK root, and QA_MCP_TOKEN to a random 32-byte
hexadecimal key using a protected service configuration. Never store keys
in source or chat. Run in a virtual environment with requirements.txt
installed, using python bridge.py. The listener is loopback-only port 18083.
Do not expose it until real device acceptance and HTTPS authentication are
verified. No OAuth or ChatGPT client support is assumed from source alone.

CI verifies policy denial cases and discovers the actual native tools from
a built Maestro distribution. This is not device acceptance. On the QA VM
test the exact candidate CLI and emulator with a reviewed synthetic flow;
verify before/after UI, screenshot, failure path and actual returned status.
No private app data may be present. Use the existing Android Engineering
workflow for device and APK evidence. HTTPS and client connection require
separate owner-host verification.
