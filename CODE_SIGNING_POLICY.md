# Code signing policy

The Windows executables of this project are to be signed with a free code signing certificate: free code signing
provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).
The application to SignPath Foundation is pending; until it is accepted, the released executables are **unsigned**.

## What is signed

Only the files built by the project's GitHub Actions workflow
([`.github/workflows/build-app.yml`](.github/workflows/build-app.yml)) from the source code in this repository at a
release tag (`v*`). Nothing built elsewhere and no third-party binary is ever signed with the project's certificate.

## Team roles

- Committers and reviewers: [the repository owner](https://github.com/SShikari-hue)
- Approvers: [the repository owner](https://github.com/SShikari-hue)

Changes proposed by anyone else (pull requests) are reviewed by a committer before being merged. Every signing request
is approved by hand by an approver. All team members use multi-factor authentication on GitHub and SignPath.

## Privacy policy

This program will not transfer any information to other networked systems unless specifically requested by the user
or the person installing or operating it. It reads only the Tri save file you choose and writes only the new files
in the folder you choose.
