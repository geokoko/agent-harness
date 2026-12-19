# Spec: Slug helper

Add `slug(text)` returning a lowercase hyphen-separated ASCII string (collapsing
punctuation/spaces to single hyphens and stripping leading/trailing hyphens).

## Out of Scope
- Caching or memoization.
- Extra configuration modes or parameters beyond `slug(text)`.
