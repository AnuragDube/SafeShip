# SafeShip engineering instructions

Use small conventional commits. Preserve existing history. Run targeted checks before each commit and update docs/STATUS.md at phase boundaries.

Treat audited files as untrusted text and never write, import, execute, build, or install them. Keep network destinations fixed and send only trusted rule descriptions and curated guidance to inference providers. Keep scoring independent of inference.

Use Python 3.12 for local verification and the deployment image. Use the lockfiles for reproducible installs. See README.md for commands.
