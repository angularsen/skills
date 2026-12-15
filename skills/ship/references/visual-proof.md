# Visual proof

Any change a user can see gets pictures in the PR: an image explains more than paragraphs and lets the description stay short.

## When

The diff touches UI: components, styles, layouts, native screens, templates, email templates, or copy users see. Backend-only or docs-only changes say "No UI change" in one line instead.

## What to capture

- **Before and after, side by side.** Before comes from the default branch (or its preview deployment), after from the PR's preview or local build, at the same viewport, data and state.
- **Viewport.** The repository's guidelines decide. Without guidance: a consumer web or mobile app gets a modern phone size (iPhone 16 class, 393×852), plus desktop only when the desktop layout changed; an admin or back-office UI gets desktop (1440 wide); when unclear, both. A small copy change needs one size.
- **Themes and states** the change affects: dark mode when colors change; empty, error and loading states when those changed.
- **Video** only when motion is part of the change (animations, transitions) or the flow would take more than about six screenshots. Keep clips short; GIF or MP4.

Capture with the browser tools at hand: T3 Code's preview tools or device tools, Playwright, or Chrome automation.

## Check it against the design

Load the repository's design system or design skill and compare the after shots with it. List deviations under the images, each with a one-line reason or a fix.

## Post it

Use a table:

```markdown
| Before | After |
|---|---|
| ![Before: checkout, mobile](./before-checkout.png) | ![After: checkout, mobile](./after-checkout.png) |
```

Upload with `gh pr create|edit|comment --attach ./before-checkout.png --attach ./after-checkout.png` (gh 2.99 or newer): gh uploads each file and rewrites the matching `./file.png` reference to its URL. If some uploads fail, gh still creates or updates the PR and exits non-zero; attach the missing files again with `gh pr edit --attach`. Without `--attach` (older gh, or a host other than GitHub), push the images to an orphan `pr-assets` branch in the same repository and link them by commit SHA. Never commit screenshots to the feature branch.
