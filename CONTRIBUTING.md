# Contributing to Forgentric

Thanks for helping make game development more organised.

1. Open an issue describing the problem, expected result, current behaviour and relevant screenshots (remove personal information).
2. Fork the repository and create a focused branch.
3. Set up a virtual environment using the README. Run the test suite before and after changes.
4. Keep the Flask, SQLite and template architecture coherent. Avoid adding paid cloud dependencies without discussion.
5. Preserve private data boundaries. Every new route that reads or writes projects, tasks or design plans must verify project access and the appropriate role. Protect mutations with CSRF.
6. Add regression tests, including denied access when applicable. Keep migrations additive and document them.
7. Open a pull request explaining the change, test results and screenshots for UI changes.

Do not commit real user databases, tokens, .env, private keys, or generated executable files. CI builds the executable.
