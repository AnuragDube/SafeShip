# Security model

GitHub repository URLs are restricted to HTTPS root URLs on github.com. GitHub reads use fixed api.github.com endpoints and verified blob identifiers. Redirects and environment-configured proxies are disabled. The scanner holds selected files in memory and parses Python syntax without importing or executing repository code.

The tree response limit is 8 MiB. Repository-level checks use paths. Content checks inspect up to 32 regular UTF-8 Python or requirements files, at most 96 KiB each and 768 KiB total, within a 25-second GitHub deadline. Environment files can be flagged by path alone. Vendored directories, nonregular blobs, and unsafe paths are omitted. A GitHub-truncated index suppresses path absence rules. The audit can have incomplete coverage even with a complete path index.

Evidence comes from fixed rule text plus a file location. Credential-like values, source excerpts, and parser error text are omitted. Inference receives trusted catalog descriptions and curated passages. It has no tools. Stored reports contain derived findings and metadata. Keep GitHub and Groq credentials on the server.

The API limits each source IP to four submissions per minute, the instance to 15 submissions per minute, and concurrent upstream audits to four. It reads at most 2 KiB per submission. Forwarded addresses are accepted only through explicitly trusted proxy IPs. Audit reports are addressed by random IDs. Keep a report ID private if its findings should remain private. The store retains up to 1,000 reports and stops serving each report seven days after creation.
