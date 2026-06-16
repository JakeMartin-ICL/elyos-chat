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