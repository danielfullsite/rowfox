# Isolated universal engine portability matrix

This is an experimental test package (not the production Rowfox package).
It copies the exact compact canonical-escaped JSON candidate previously
measured in the public lab; the plain JSON/materialization and CSV routes
remain unchanged from that candidate. The dedicated standard-hosted
Linux/macOS/Windows matrix builds all three native extensions, asserts
that they loaded from this directory, and runs differential reports
against the portable engine, including malformed/escaped JSON, duplicate
keys, dense/sparse edits, and quoted CSV controls.

This does not certify all public Rowfox capabilities, the separate Linux
Arrow-scale worker, or performance across operating systems. Existing
production files are untouched. Do not merge this experimental PR merely
because its tests pass.
