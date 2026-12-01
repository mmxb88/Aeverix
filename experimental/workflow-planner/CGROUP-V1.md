# Conservative legacy cgroup v1 fallback

Baseline: 2b8f62e8929e1360a14359636fb7987e9224f6ef. On 64-bit Linux, if the existing v2 mount discovery fails, the experimental sampler attempts to recognize conventional full-root v1 CPU and memory mounts. Both controllers must be visible, the mount table bounded, memberships canonical and unambiguous, and every visible ancestor metric readable. CPU quota and period bound the worker recommendation; memory hierarchy must be enabled, and the minimum finite visible headroom is used. Very large limit values (>= 2^60) are ignored rather than treated as available RAM. Unknown evidence returns one worker. No policy change to the v2 fast path. Hybrid, partial, alternate v1 mounts, 32-bit v1 and hidden ancestors are unsupported. Some real v1 kernels may omit root metrics, yielding conservative fallback. Memory usage is an observation, not a hard memory cap or reservation.

## Local evidence

Go 1.23.2, Linux amd64. Reconstructed 0.0.29 with exact experimental sampler/mount files, not the complete branch. Three new top-level tests, 29 synthetic subtests; 320 total passing test/subtest events in the reconstructed suite, four tested packages passed. Race detector and go vet passed. Real local v2 probe still passed; no actual v1 mount was created. Test log SHA-256 b60937b71fe08d9f0512072634f342f3342a7facd32ee1bf91a59f4a179a9d48.

Reproduce from nativecore using GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off, go test -race -count=1 -json ./... and go vet ./... . No performance benchmark, peak RSS reduction, live v1 compatibility, cloud or full experimental regression claimed. No public release or commercial changes.
