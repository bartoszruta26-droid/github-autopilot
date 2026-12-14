# Qwen Android release checklist

This checklist tracks separate evidence, not a readiness claim.

| Gate | Required evidence |
| --- | --- |
| Catalog trust | Authorized root public key, signed key bundle, authenticated current checkpoint and signed manifest |
| Model artifact | Exact immutable source revision, declared size, license, matching SHA-256 |
| Installation | Verified installed version and compatible local device |
| Native backend | Android ABI and successful JNI session diagnostic |
| Generation | Physical Android device, selected model version, correlated bounded synthetic generation |
| Conversation | Local text generation, cancellation, completion reason, encrypted history and valid Unicode preview |
| Performance | Device-specific observations of elapsed time and heap samples; distinguish them from peak RAM and decoding throughput |
| AutoPilot | Exact commit, full successful CI, release compatibility and private package evidence |

## Record for a physical device test

Record date, application commit, model ID and version, device ABI, selected context and output budgets, observed result, elapsed time and whether optional heap measurements were available. Use a synthetic prompt and do not include personal conversation content.

A discovery listing is not a trusted installation catalog. A successful build, static metadata test, JNI session or desktop BWE inference is not proof of Qwen inference on Android. Do not mark a gate complete without the matching evidence. Missing authorization material is a deployment blocker, not a reason to use test keys in production.

## Packaging

Check the private package receipt against the validated source commit. Preserve existing release checks and publish only the reviewed package. A release uploaded to the plugin service must be distinguished from an installed version and from Android APK deployment.
