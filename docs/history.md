# History and credits

dbsamizdapper is a fork of [DBSamizdat](https://git.sr.ht/~nullenenenen/DBSamizdat/), written by
nullenenenen (nullenenenen@gavagai.eu) and published in 2021. The ideas (classes as database
objects, signatures in comments, the dependency graph and the Django integration) are theirs.
The original README is kept, with only its links updated, as [The original DBSamizdat README](original-readme.md);
parts of it describe that project's options, versions and mailing list rather than this one.

Catalpa International forked it in 2023 for use in its Django projects, and has since:

- moved it to typed, modern Python and split the runner into modules;
- added tables (`SamizdatTable`, including unlogged ones), Django queryset and model views,
  and clearer function signature handling;
- added detailed error messages for template mistakes;
- grown the test suite, and in 2026 added mutation testing, which found several old regressions.

Release notes are in the [changelog](https://github.com/catalpainternational/dbsamizdapper/blob/main/CHANGELOG.md).

## Licence

GPL-3.0, as the original. See `LICENSE.txt`.
