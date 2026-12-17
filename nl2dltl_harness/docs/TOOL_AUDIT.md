# Tool audit before agent integration

Branch `feature/nl2dltl-harness`. At inspection the package, research documents
and test suite were untracked. No tracked changes appeared. The four baseline
modes each call generate once. No model-callable tool registry, executor or
conversation adapter existed. This is the pre-implementation inventory.

| Operation | Evidence at inspection | Integration decision |
| --- | --- | --- |
| read_manual | context.py extracts twelve numbered headings but ranks them before generation | Expose ten fixed section IDs mapped to the canonical manual and rules. Reject paths. |
| search_knowledge | retrieval.rank scores words over serialized records | Search headings and text only, cite source and content hash. Keep the theory caveat. |
| search_examples | library.json has six pending illustrations, no eligible examples | Start a separate empty approved JSONL collection. Never import pending records. |
| search_memory | cases.jsonl is empty. MemoryStore accepts formal validation alone with provenance. rules.md is an unreviewed notebook. | Enforce human review and source metadata for cases and corrections. Disable access by default. |
| lookup_duration | No duration data file or action lookup exists | Start with an empty JSON array. Return sourced observations for the exact pair, never infer a hold. |
| validate_formula | validation.validate checks full JSON, formula grammar, references and consistency | Reuse for drafts and independently for final answers. Preserve diagnostic locations and semantic_verified=false. |

All six operations can be read-only. Bound inputs and results, correlate calls
by ID, distinguish empty hits from unavailable data, and exclude credentials
and private reasoning from traces. The installed OpenAI client supports chat
requests. Provider compatibility requires a live test. Existing baseline API
settings can be reused without invoking any planning modules.
