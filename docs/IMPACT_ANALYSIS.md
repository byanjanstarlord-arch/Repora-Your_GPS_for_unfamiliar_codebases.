# Impact analysis

The impact engine traces upstream and downstream file imports for a selected change. Results include the source, destination, hop count, intermediate paths, the last edge's evidence and provenance. The graph renders only edges encountered during traversal. The panel provides expandable lists and a graph view.

Depth defaults to two and can be set between one and four. Traversal visits a file once per direction, prioritizes shorter paths and stops after 100 results per direction. The graph displays a bounded subset. The dependency explorer reports representative static cycles, fan-in and fan-out.

Test suggestions use indexed direct imports, one intermediate dependency, and naming signals. The tool reports why it suggests each test. Runtime and deployment groups use path conventions and show that provenance. The engine does not execute code or prove runtime behavior.
