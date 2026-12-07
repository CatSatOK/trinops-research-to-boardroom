# The sanitising scan

A check that keeps names, brands, files and metadata that must never be published out of this repository. Git runs it before every commit and every push, and CI runs its public half on every change. It never prints what it found, only where it is and which rule matched, so its output is safe to paste into a ticket or a log.

Use it wherever tools built for one client are published or reused for others: the private list holds what must not leak, and the scan checks text, file names, Office files, PDFs, pictures and the git history against it.

## What it checks

| Where | What |
|---|---|
| Text files | Every line, against the name list and the client forms. Colours from the palette, as hex (`#123ABC`, `0x123ABC`) or `rgb()`. HTML entities are read as their characters, and accents match however they are stored. |
| File and folder names | Every part of every path, in the working tree and in the history. |
| Office files (`.docx .pptx .xlsx .potx .dotx .xltx .pptm .docm .xlsm`, found by content, not by name) | Every XML part as it is, and again with each paragraph's text runs joined, so a name split across two runs is still found. Document properties (creator, last modified by, company, manager, title, subject, keywords, description). Theme, colour scheme and font scheme names. Every colour set in the XML against the palette. Headers and footers, alt text, comments and the people named in comments and tracked changes. Hyperlinks and every external relationship (an attached template on a local drive is one). Custom XML parts and custom properties. Every picture in a `media/` folder, and every file embedded in another (a chart's workbook inside a deck) in turn. |
| Pictures (`.png .jpg .jpeg .gif .bmp .tif .tiff .webp .emf .wmf .svg`, found by content) | Compared with the reference pictures: byte for byte, and with Pillow installed by how they look (a 64-bit average hash, at most 6 bits apart). Metadata: EXIF (artist, copyright, software, host computer, owner, user comment, GPS and the rest), PNG text chunks (`tEXt`, `zTXt`, `iTXt`), XMP, IPTC, JPEG and GIF comments, EMF descriptions, SVG `<metadata>`, comments, editor file names and links. |
| PDFs | Author, title, subject and keywords (in the document information and in XMP), links, and text where the PDF stores it plainly. |
| Zip files | Every member, as above. |
| Other binary files | Searched for readable text in UTF-8 and UTF-16, and listed as "not read", so nothing passes unseen. |
| Git | Every author, committer and tagger name and email, every commit and tag message, every branch and tag name, and every file ever committed, including files deleted since. |

## Two modes

**Private.** With the private configuration (below) every check runs: the name list, the client forms, the palette and the reference pictures, and the public checks too. This is how the hooks run on the machine of anyone who holds the list.

**Public.** With no private configuration, or with `--public`, only the checks that need no list run, and the first line of the output says so. These are the checks CI runs, where the private list must never be:

- every author, committer and tagger email is on `allowed-authors.txt`
- in Office files and PDFs, the fields that name a person or firm are empty or on `allowed-properties.txt`, and so are the people named in comments and tracked changes
- every link and external relationship goes to `https://` and a domain on `allowed-domains.txt` (or a subdomain of one)
- no custom XML parts or custom document properties
- no picture metadata, except a PNG `Software` chunk naming a known library (Matplotlib, Pillow, LibreOffice and the like), which is a note

The three allowed lists sit next to the scan, in the repository, one entry a line, `#` for comments. When a public check stops something that is fine to publish (a source's domain, the made-up firm in a sample document), add it to the right list in the same commit.

## Setting up the private configuration

The private configuration never goes in the repository. The scan looks for it in this order:

1. `--config DIR`
2. the folder named by the environment variable `TRINOPS_SANITISE_CONFIG`
3. `~/.config/trinops-sanitise/` (on Windows, `C:\Users\<you>\.config\trinops-sanitise\`)

A folder named by the first two must exist, or the scan stops with an error rather than quietly running the public checks only. Every file in it is optional. All examples here are made up.

**`names.txt`**: one rule a line, a flag, a tab, then a regular expression. The flag is `i` for any case or `c` for exact case. A rule's number is its line number, counting comments and blank lines.

```
# people and firms that must never appear
i	Northwind\s+Partners
c	Jane Example
i	\bNWP\b
```

**`client-forms.txt`**: the ways a client's name can be written, one regular expression a line, always any case. A hit names only "client form N", never the form.

```
# made-up forms of one firm's name
northwind[\s_-]*partners
north\s*wind
```

**`palette.txt`**: the colours of a brand that must not be reused, one six-digit hex colour a line, with or without `#`.

```
123ABC
#0A0B0C
```

**`pictures/`**: reference pictures (a logo, a letterhead), any of the formats above. Every file counts except `README.txt` and names starting with a dot. They are numbered in name order: "reference picture 1" is the first.

A pattern that is not valid, or that would match empty text, stops the scan with the file and line, never the pattern.

## Running it

From the root of the repository:

```
python3 tools/sanitise/scan.py                 # the working tree: every file git tracks or would track
python3 tools/sanitise/scan.py --all           # and the whole history, every branch and tag
python3 tools/sanitise/scan.py --staged        # what is staged, and who the next commit will be by
python3 tools/sanitise/scan.py --history A..B  # the history in a range (as the pre-push hook does)
python3 tools/sanitise/scan.py --message-file F  # a commit message (as the commit-msg hook does)
python3 tools/sanitise/scan.py docs/ memo.docx # only these files and folders
python3 tools/sanitise/scan.py --public        # the public checks only
python3 tools/sanitise/scan.py --all --public  # the public checks and the whole history, as CI runs them
```

It needs Python 3.9 or later and nothing else. With Pillow installed (it is in `requirements-dev.txt`), pictures are also compared by how they look; without it, and with reference pictures configured, the output says "pictures compared by exact hash only".

Exit codes: `0` clean, `1` hits, `2` an error (no such file, a bad rule, not a git repository). Notes never change the exit code.

## The hooks

Three hooks in `.githooks/` run the scan. Each is a POSIX `sh` script that uses `python3`, or `python` where `python3` won't run (as on some Windows machines), and blocks with one line saying why.

- **pre-commit**: `--staged`, so the staged files and the author and committer of the commit being made
- **commit-msg**: the commit message, so a name never reaches the history
- **pre-push**: the working tree, every branch and tag name, and the history each pushed branch adds (all of it for a new branch)

Git does not turn on hooks from a clone by itself. After cloning, run once:

```
git config core.hooksPath .githooks
```

## Reading a hit

Each hit is one line: `<place>: <check>, <rule>`.

```
notes/call.md:12: text, names.txt line 3
deck.pptx > ppt/slides/slide4.xml: text split across runs, client form 2
memo.docx > docProps/core.xml: document property dc:creator, not on the allowed list
memo.docx > word/_rels/document.xml.rels: link, external target not on the allowed list (rId7)
logo.png: picture, looks like reference picture 1
chart.png: picture metadata PNG tEXt Author, present (not allowed in public files)
work/***: folder name, names.txt line 2
history/1a2b3c4/old/brief.md:3: text, names.txt line 2
commit 9f8e7d6: commit message, client form 1
the commit being made: author email, not on the allowed authors list
```

- **The place** is a path and line, a part inside an Office file or zip (after `>`), a commit, a ref or tag, or "the commit being made". Any part of a place that matches a rule is shown as `***`.
- **`history/<blob>/<path>`** is a file in a past commit that is no longer in the working tree. `git log --all --find-object=<blob>` lists the commits that hold it.
- **The rule** is the line of `names.txt` or `palette.txt`, the number of a client form or reference picture, or the public rule that failed.

What to do: take the text out (or strip the metadata, or replace the picture) and run the scan again. A hit in the history needs the history rewritten before anything is pushed. A public hit on something that is fine to publish needs an entry in the right allowed list.

Lines marked `note` are not hits: a binary file it could not read, a PNG made by a known library.

## What it does not do

- It finds only what the lists describe. A name nobody put on the list passes.
- It does not read text inside pictures, or PDF text stored in a font's own encoding.
- The look comparison catches the same picture resized, re-saved or recompressed, not one cropped hard or redrawn.

## Tests

```
python3 -m pytest -q -p no:cacheprovider tools/sanitise
```

Every check has a test with a made-up fixture built in the test: Office files made in memory, PNGs built byte by byte, temporary git repositories for the history and the hooks. No test reads a real private configuration.
