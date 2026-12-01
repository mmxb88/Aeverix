# Binding fixture correction

The positive nested JSON fixture in 6b81c9b8186eb0d169ef3ae529379fc918455025 had one extra closing brace after the root value. A direct JSON.parse check on the exact raw literal rejected it at character position 135 (zero based); removing the trailing brace allows parsing and preserves amount "42" and ok true. The corrected Go test also asserts json.Valid before exercising either engine. The strict decoder is unchanged; no relaxed acceptance of trailing input.

This is a test-only fix, not a runtime validation or performance result. The original binding candidate and its descendant query candidate must not be approved as passing based on this review. The VM, export and import predecessors retain their original exact validation protocols. Approve the corrected binding commit separately, run the existing binding tests and full original validator. No benchmarks, hosted runners, costs, fusion, public or commercial changes.
