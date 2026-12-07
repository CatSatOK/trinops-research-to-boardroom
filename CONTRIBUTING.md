# Contributing

No support is offered, and issues and pull requests are switched off. For a set-up, or a version built around your own method, files and look: [trinops.io](https://trinops.io), hello@trinops.io.

For anything security related, see [SECURITY.md](SECURITY.md).

**If you fork it,** turn on [the sanitising scan](tools/sanitise/) in your clone, so it runs before every commit and push:

```
git config core.hooksPath .githooks
```

Without a private list it runs the same public checks as CI: who made each commit, the properties and links inside Office files and PDFs, and picture metadata.
