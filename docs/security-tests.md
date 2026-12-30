# Security test report

Tested on 30 December 2026, on copies of the store on our own test computer, with made-up customers and stand-ins for Razorpay and Shiprocket. No other system was touched. This is a test by the builder with automatic tools and written attacks. It does not replace an independent test.

## Result

No open critical or high problem in the store's own code. Two were found, and both are fixed and have a test now.

| Found | How bad | By | Fixed |
| --- | --- | --- | --- |
| About 40 requests at the same moment used up all threads, and the store stood still until a restart | High | ZAP on the store pages | A waiting line in front of the API (`app/security/gate.py`). 300 requests at once now all get an answer |
| A sign-in form sent before the page was ready put the password in the address bar, and so in the browser history | Medium | ZAP | All forms send their content in the body |
| Letters outside English in a code or signature gave a crash (newsletter links, webhooks) | Low | Schemathesis | Compared as bytes |
| Changes that point at a missing product or place gave a crash | Low | Schemathesis, ZAP | A clear refusal |
| A control character in one customer's name stopped the owner's Excel report | Low | Schemathesis | Removed while writing |
| Four small files had no `nosniff` header | Low | ZAP | Added |
| pip, npm and gosu in the containers had known problems. The store never used them | Low | Trivy | Removed |

## What was run

| Test | Size | Result |
| --- | --- | --- |
| Written attacks, `tests/test_security.py` and `tests/test_load.py` | 78 tests: every role at every admin address, other people's data, injection, files, limits, sessions, two-step, keys, logs, privacy | All pass |
| Whole API suite | 205 tests | All pass |
| Browser, `e2e/security.spec.ts` and `e2e/purchase.spec.ts` | 17 runs on desktop and phone | All pass |
| [Schemathesis](https://schemathesis.readthedocs.io), signed in as owner | 20,810 generated requests to every address | 4 crashes, fixed |
| [OWASP ZAP](https://www.zaproxy.org) active scan of the API, signed in as owner | 12 minutes | See below |
| OWASP ZAP active scan of the store pages | 5,979 addresses found, 6 minutes of attacks | See below |
| bandit and ruff security rules | All Python code | Nothing open |
| gitleaks | Every version of every file since the first | No secret |
| pip-audit, npm audit, Trivy on packages, containers and Docker files | All packages | One known problem without a fix, see below |

## Reports that are not problems

| Report | Why it stays |
| --- | --- |
| ZAP, "Path Traversal", high, low confidence: `order_number` in a support request | False alarm. The field is stored as text and never used as a file name. ZAP saw its own word come back |
| ZAP, script text in JSON answers | The answer is data, not a page, and the admin shows it as text. A test checks this |
| ZAP, "style-src unsafe-inline", medium | Needed by the animation library. Scripts do not have this exception |
| ZAP, email address or token in an address | Unsubscribe and quotation links from emails. They carry a signature, open one thing only, and are not logged |
| Pillow, CVE-2026-137940 | In a function that the store never calls. No fix existed on this day. The check ignores this one number. Remove the exception in `.github/workflows/ci.yml` when a fix is out |

## Not tested

- The live address under attack, Cloudflare, and Railway itself
- Real accounts of Razorpay, Shiprocket, Resend, WhatsApp, Google, Gemini, Groq and Turnstile
- Semgrep, because its rules could not be downloaded on the test computer
- People: false calls or emails to your staff

## Run it again

`scripts/attack-test.sh` repeats the ZAP and Schemathesis runs in about 20 minutes. Do it after bigger changes, and before each season of heavy sales. The other checks run on GitHub with every push.
