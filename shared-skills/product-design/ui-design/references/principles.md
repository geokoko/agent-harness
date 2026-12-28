# UI principles

Generic principles under whichever design path the user chose. They carry no
taste of their own: the user's description and an outside design skill win
over them, except that a real usability failure is reported.

## Usability

- Every input has a label, every icon-only control an accessible name, and an
  error is tied to its field and shown beyond colour.
- Everything interactive works by keyboard, with visible focus and no keyboard
  trap. Buttons act; links navigate.
- Nothing overflows sideways at a narrow width: no fixed widths wider than a
  phone, and long content wraps. An intentionally scrolling table is fine.
- Cover the states the feature needs: loading, empty, error, disabled, success.
- Motion clarifies an interaction and respects reduced-motion preferences.

## Craft

- Hierarchy and content decide the layout. No filler cards, decorative blobs or
  repeated slogans; cards, gradients and rounded corners are fine when they
  serve the content.
- Type, spacing, colour roles and control states stay coherent. Keep the
  project's approved patterns, tokens and components.
- Authentic content: no invented testimonials, metrics or logos, and placeholder
  content is marked as placeholder.
- Use the existing stack and assets; explain a new font or dependency before
  adding it.

## Evidence

- Inspect the rendered page at a narrow and a wide width when a browser is
  available, and say what was not rendered. A screenshot cannot show keyboard
  behaviour or accessible names.
- Name the element a problem is in, and keep a taste remark apart from a
  reproducible usability failure.
