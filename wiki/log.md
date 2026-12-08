---
title: Wiki Log
description: Append-only audit trail of wiki generation and refresh runs.
---

# Wiki Log

Append-only audit trail. Add one dated entry per generation or refresh run, recording the profile, the `source_commit` it was anchored to, and the coverage. The codebase-wiki skill describes the entry shape.

## 2026-11-22: generate (targeted)

- Profile: internal/standard
- source_commit: 037e8bb
- Coverage: VDS chatbot architecture (user flow, component diagram, AI boundary, design decisions)
- Pages: [VDS chatbot architecture](./architecture/vds-chatbot.md), [Overview](./OVERVIEW.md)

## 2026-11-22: refresh (targeted)

- Profile: internal/standard
- source_commit: 589c373 + uncommitted merge of `backend/src/vds/models.py` into `router.py` (was 037e8bb)
- Coverage: Model Management endpoints now live in the single VDS router; diagrams, component tables and failure-mode table updated
- Pages: [VDS chatbot architecture](./architecture/vds-chatbot.md), [VDS end to end](./flows/vds-end-to-end.md)
