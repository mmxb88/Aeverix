# Commercial 0.0.39 — activation and license regression subset

Source commit: fc3f91463b52346b92f272eea8da84cd7a705586. All 22 local Python/data files matched Git blob hashes for that commit.

Environment: Linux, Python 3.13.5, SQLite 3.46.1, cryptography 46.0.4.

Final command: python -m unittest discover -v (in the retrieved subset, NOT the complete repository checkout).
Result: Ran 65 tests in 10.288s — OK, no skips or failures.

- Audit / gateway / local TLS: 31
- Historical recovery: 7
- Historical activation client: 11
- Historical license guard including Advisor CLI: 16

27 additional historical tests executed relative to the preceding 38-test run. 93 of the expected 158 total remain unexecuted. The original archive and other legacy tests were not available in the subset. No new code changes, network Stripe calls, hosted validation, workflow, deployment or costs. This is not full release acceptance.

Verified Git blob hashes:
```
e7586b3749392bc8360bb090be1a4fa295de721a activate.py
d85123cc6251708f1d2fe6a075af6809ebf6ff4d advisor.py
0f272544e3ce389063a9a70fee72a53713c63641 example.synthetic.json
00a6f1cb6647412e42cb6ed48d4591d2a9f0549d license_guard.py
b9ea58586331e90b0609c142be15f22be0d716c7 remote_client.py
7c7ea61e1b8b211cf340732a4ff6c3c0159ff46c server/audit.py
81a6a541494b815403c1d8efe0c335dba0126107 server/audit_ops.py
c372f26012f384a64222d09538b23b02081e62ad server/beta.py
5fb9a24502547f106ff5a2cc2ffafb4f8d402204 server/gateway.py
b04e7e57e7d2d7bd3ed42332c2cf9ff5da5276ac server/invitations.py
c5339aa5953a42843968679aa8e2b1f59d1785ad server/recovery.py
efc2bb774a54fdd3488ff83658d7a3d962003b86 test_activate.py
7e2e754a9fdc49558c24f669158ebb93f569c723 test_audit.py
8b3b2f76846a9fc93557467609f80c3fd7b9ebdc test_audit_capacity.py
f0b32249ebd1318b594d5e2291c9a547099f7ba0 test_audit_concurrency.py
959f851543969fd03da5f14bee56b5030b32afe1 test_audit_gateway.py
6bf59df813152c0a9a24fb5d4a74fc7696d9299b test_audit_ops.py
f05693677c2bb8dec47cae772af9b34b2cb74ef4 test_audit_recovery.py
df93d81d897d6691ebf854baf33635765139ea8e test_audit_registry.py
08f087465a86d39c4b68be335bba738b3d784963 test_audit_tls.py
d4c966dc0ff9cc2325816e4af05bab61ad512b88 test_license_guard.py
2721e5fd7f7af63a6f03d0c4580ead9b80484400 test_recovery.py
```
