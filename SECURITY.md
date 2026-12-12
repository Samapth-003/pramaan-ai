# Security boundaries

Run the optional service on loopback for one operator. Anyone with the shared token has the same permissions. Keep it out of repositories, terminal history and logs. Use the environment variable `PRAMAAN_API_KEY`. The example environment file is a reference and is never loaded implicitly.

The service requires a key at startup, limits request bytes and input depth, validates allowed operations, and logs request IDs and response codes at INFO level. Configure the Python audit logger `pramaan.audit` to retain those events. Request content and keys are excluded from these log messages. Host-level access controls and process limits remain the operator's responsibility.

The core does not fetch URLs. Trust only caller-configured provider code and set provider-side timeouts. Verify provenance before passing a report downstream. A content hash alone cannot establish origin. Use trusted local CSV configurations with the v1 CLI. Supplied text cannot register tools or alter a model.

Before multi-user deployment add per-user authorization, rate limiting, isolated workers, secret rotation, transport protection and independent review. Do not expose this development server publicly. Report issues privately to the maintainer and redact credentials, customer text and raw traces.
