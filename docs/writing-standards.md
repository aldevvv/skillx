# Writing standards

Write natural, direct, professional English for an international open-source
audience. Use a consistent name for each concept. Explain project-specific
terms at first use and define abbreviations that readers may not know. Use
precise technical terms when they help readers install, verify, or operate
Skillx. Give the context a reader needs to understand what happened, what to do,
and why a step matters.

## Tone and structure

Lead with the result or action. Give related ideas one coherent paragraph and
use headings when they help people navigate. Prefer specific claims that can be
checked against the implementation, published sources, or test results. State
which environment was verified and where uncertainty remains.

Remove generic marketing claims, unsubstantiated superlatives, decorative
formatting, and repeated summaries. Vary sentence structure where it aids
readability. Prefer simple punctuation, and use em dashes or semicolons sparingly
in ordinary prose. In English, place a colon directly after the preceding word
and put a space after it when introducing text. Follow the language's own
conventions when quoting or writing in another language.

## Technical material and enforcement

Preserve the punctuation required by source code, commands, regular expressions,
Markdown, configuration, JSON and YAML, URLs, API documentation, identifiers,
and quoted material. Make examples copyable and use placeholders for values the
reader must supply. Apply prose edits only where they improve the text.

Repository validation parses Markdown for document structure and checks local
links and literal control characters. It accepts technical punctuation and does
not grade tone, clarity, naturalness, or use of individual punctuation marks.
Review those qualities in the pull request. The
[engineering standards](engineering-standards.md) describe how to record
verification and limitations.
