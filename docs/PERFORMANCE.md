# Performance

Repository indexing checks the commit before fetching a tree. A valid snapshot can be reused immediately. Blob SHA, repository, path, and parser version key a one-hour in-process cache. A new commit can reuse parsed unchanged blobs while resolving relationships against its own file tree. Refresh bypasses this parser cache. Older snapshots remain addressable.

The source index samples 40 files, skips generated artifacts during parsing, bounds file reads and text index size, and reports interrupted source collection. PR collection paginates with GitHub endpoint limits, and Python symbol comparisons have a separate budget. Tree symbol counts use an aggregate query. The panel defers expanding file directories, pages PR file rendering, debounces search, and caps graph rendering.

The pipeline uses synchronous requests with bounded work. There is no durable queue or multi-worker deduplication. Shared caching, index retention, and a job queue with progress and cancellation are the next deployment priorities for large repositories and concurrent users.
