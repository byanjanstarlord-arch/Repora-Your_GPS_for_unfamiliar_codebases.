# AI system

Ask Repora retrieves ranked indexed matches and bounded excerpts, relevant import edges, and applicable issue or PR context. A follow-up may reuse recent user turns for retrieval. The panel clears its conversation when the repository or change context changes. The backend validates the analysis and change identifiers.

Repository data, previous turns, and questions are sent in escaped data blocks. Sensitive files are excluded and common credential patterns are redacted. Providers receive a limited evidence set. OpenRouter and Gemini models and their order are configured on the backend. Network timeouts and selected transient server errors get one retry. Authentication failures and rate limits advance the provider chain without repeating the failed call.

A response must cite files supplied in its retrieved evidence. Line ranges must fit the indexed file and the evidence ranges supplied to the provider. Missing or invalid citations cause a fallback. When external output is unavailable, Repora returns deterministic findings from the same evidence or reports insufficient evidence. The verification flag describes citation targets and ranges. It cannot validate every interpretation of the source.
