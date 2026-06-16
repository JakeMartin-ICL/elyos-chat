# API discovery and handling

The `/weather` and `/research` endpoints behave in ways the one-paragraph docs don't mention. This file records what was found and how the client handles it. The summary comes first; the raw probe log that produced it is at the bottom.

## Quirks that matter, and how they're handled

**Rate limiting is an HTTP 200 with a body marker, on both endpoints.**
Throttling returns `{"status": "throttled", "retry_after_seconds": N, ...}` with a 200 status, so it cannot be detected from the status code, and it applies to `/weather` as well as `/research` (the limit appears shared). `retry_after_seconds` varies widely (seen at 3 and at 28). Handled in one shared place in `_get_json`: detect throttling from the body, retry up to `MAX_ATTEMPTS`, waiting the `retry_after_seconds` from each response with `asyncio.sleep` (so the wait stays cancellable), and cap the cumulative wait at `MAX_TOTAL_WAIT`, bailing out early with an error rather than waiting past the cap. The wait is surfaced to the user through the `on_status` callback, which updates the spinner text.

**Latency exceeds the documented range, plus cold starts.**
Research is documented at 3 to 8 seconds but was seen at 15s, and the first weather call after idle takes several seconds (Cloud Run cold start) before settling to ~200ms. Handled with a per-request timeout that leaves headroom over the 15s tail; a timeout returns an error value instead of hanging.

**Response schemas vary, and research sometimes returns stale cached data.**
Weather returns flat fields for a clean single match but a `conditions` array with a `note` for ambiguous inputs. Research randomly returns either a fresh summary or a `{"cached": true, ...}` variant with an older timestamp (and even a different timestamp format). Handled by not parsing the payloads at all: the raw JSON is passed straight to the model, which copes with the shape variance. The research tool description tells the model to flag staleness when the result is marked cached.

**Geocoding is loose and silently wrong on qualified names.**
"London, England" resolves to "England", "Mount Everest" returns 27C and sunny, and only coordinates resolve precisely. This is not fixable from our side. The weather tool description steers the model to pass a plain city name with no country, region, or commas, and because the resolved `location` is passed through in the response, the model can see and caveat an obvious mismatch. Disambiguating something like "London, Ontario" is accepted as a limitation of the test API. If we did want to expand the scope to work around this, then since the API accepts coordinates, we could have a search tool in front of the API that first converts to coordinates.

**Empty research results.**
Research occasionally returns an empty result. Handled by guarding against a non-dict or empty body and returning a clear error value the model can narrate, rather than letting it surface as an internal error.

**Errors come back in inconsistent shapes, and are returned as values.**
A bad location is a 404 with `{"error": "Location ... not found"}`, while throttling uses `{"status": "throttled"}`, so there is no single error shape. Any genuine failure (timeout, connection error, non-JSON body, throttle past the cap) returns `{"error": ...}`, and useful JSON error bodies like the 404 are passed through unchanged so the model can explain them. Status codes are never trusted on their own, given the 200 throttle.

## Observed but not handled

These were seen during probing but are never produced by our own code, so they need no handling: missing query param (422), wrong or missing API key (401), wrong HTTP method (405), and unknown route (404). The client always sends valid auth, the correct route and method, and the required params.

## Raw investigation log

1. Weather took >6s on first run, then settled to expected 200-300ms, almost certainly just a cold start but need to be ready for that
2. Called research a few times, occasionally took 15s, so timeouts should allow for this
3. Called weather a bunch (20 times, rapidly), doesn't appear to be rate limited
4. Called research a bunch, rate limited: {"status":"throttled","message":"Rate limit exceeded. Please wait.","retry_after_seconds":3,"data":null}. Notably, this returns a 200, we'll need to handle this carefully
5. Called research on same thing twice -> same result
6. Called research on a nonsense topic -> appears to just insert the string into the same template "...Research summary for 'asdfqwerty12345'. This analysis covers..." (so any string will do)
7. Called research on topic= (empty param) -> also just returned a template, though interestingly a different one "Research on '' from early 2024. This cached summary may not reflect recent developments."
8. Called research without any query param -> 422 error {"detail":[{"type":"missing","loc":["query","topic"],"msg":"Field required","input":null}]}
9. Called weather on location= (empty param) -> 404 location not found {"error":"Location \"\" not found"}
10. Called weather without any query param -> 422 error
11. Called weather with wrong/missing API key -> 401 error {"error":"Invalid or missing API key"}
12. Called weather with nonsense location -> 404 location not found
13. Called weather with spaces (% encoded) -> 200
14. Called weather with ridiculously long nonsense place name -> 404 location not found
15. Called weather with wrong method -> 405 error {"detail":"Method Not Allowed"}
16. Called nonexistent route -> 404 error {"detail":"Not Found"}
17. Checked headers on weather, nothing interesting, same for research
18. Called research many times on the same topic to probe the cache behaviour (seems to be random):
    {"topic":"test","summary":"Research summary for 'test'. This analysis covers key aspects and recent developments in the field.","sources":["nature.com","sciencedirect.com","arxiv.org"],"generated_at":"2026-06-15T23:28:26.523287+00:00"} [200]
    {"topic":"test","summary":"Research on 'test' from early 2024. This cached summary may not reflect recent developments.","sources":["nature.com","sciencedirect.com","arxiv.org"],"generated_at":"2024-03-15T09:00:00Z","cached":true,"cache_age_seconds":26784000} [200]
19. Called weather on more locations to test:
    [London, UK] {"location":"London","conditions":[{"temperature_c":16.4,"condition":"Partly cloudy","humidity":77},{"temperature_c":15.399999999999999,"condition":"light rain","humidity":90}],"note":"Multiple conditions reported"}
    [London, England] {"location":"England","temperature_c":3.5,"condition":"Partly Cloudy","humidity":87}
    [Tokyo, Japan] {"location":"Tokyo","temperature_c":22.3,"condition":"Partly cloudy","humidity":69}
    [USA] {"location":"Concord Regional Airport","temperature_c":29.3,"condition":"Sunny","humidity":31}
    [Mount Everest] {"location":"Everest","temperature_c":27.2,"condition":"Sunny","humidity":28}
    [51.5,-0.12] {"status":"throttled","message":"Rate limit exceeded. Please wait.","retry_after_seconds":28,"data":null}
    [51.5,-0.12] {"location":"Strand","temperature_c":16.4,"condition":"Partly cloudy","humidity":77}
20. From the above -> appears weather is actually throttled too. Also, "London, England" resolves as England. This could make resolving, say, "London, Ontario" impossible without giving coordinates. For now, I'm going to just accept that this is a limitation of the test API. Writing a way to convert cities to coordinates seems beyond the scope of this test.
21. I've noticed research occasionally returns an empty result.