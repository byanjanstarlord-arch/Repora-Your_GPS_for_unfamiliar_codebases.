# Risk scoring

Repora uses deterministic change signals. The result includes a level, confidence, reasons, evidence limits, and the disclaimer “Risk is an evidence-based heuristic, not a guarantee of failure.”

The engine considers paths associated with authentication, payments, and data changes, diff size, downstream file count, deployment paths, and accompanying test changes. These are review prompts. Path-based signals identify a possible change area, while indexed import evidence identifies possible downstream reach.

Levels range from low to critical. A PR without collected file data has unknown risk. Partial evidence lowers the confidence of the PR assessment, even when known signals suggest a high-risk change. Suggested tests describe relevance and are never treated as execution results.
