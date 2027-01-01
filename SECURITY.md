# Security and privacy

Only explicitly supplied paths are read. Contract paths are restricted to its directory. No network use, subprocess execution of user data, formula evaluation, credential collection, or background process. Local reports may contain sensitive values unless redaction is requested; even redacted hashes/counts may be sensitive. Treat file parsers as untrusted-input surfaces and run in an appropriate sandbox. This tool does not authenticate the original data or guarantee a tamperproof result.

Please do not post secrets or exploitable details in a public issue. Coordinate disclosure privately with the maintainer once an official contact is available. No security guarantee is implied.
