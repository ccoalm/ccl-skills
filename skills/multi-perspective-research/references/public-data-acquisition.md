# Fetching and parsing public data: recipes and order

This page explains **how to really get public material, parse it and self-check it, and how to reduce rework**. It applies to research on organizations, topics, policy, technology, markets and other subjects. `public-disclosure-channels.md` is a list of channels only for **research on a specific organization**. Other research must list its source classes from its own load-bearing claims and must not pass off that list as coverage.

The words for a channel that yielded nothing, "blocked" included, are defined in `evidence-controls-and-program-mode.md` §4; this page adds none. **A tool missing on your machine is not a channel status.** It is a gap in what you can run: note it in your own environment notes and do not write it up as a refusal by the source.

## Limits (every recipe is bound by them, and the examples below must honor them)

| Only do | Never do |
|---|---|
| Fetch material that is **already published** | Bypass authentication, paywalls or access control, or **get around a source's limits on automated access** |
| Throttle to the rate limit the source publishes; stay conservative if it publishes none | Put load on a public service with concurrent requests |
| Use a User-Agent that identifies you, with contact details | Pose as a browser to avoid detection |
| Keep keys in environment variables; if you have no key, record a channel that needs credentials | Put a key in a script or in commit history |
| Limit downloads **by time and by bytes**, limit redirects and protocols, and delete partial files on failure | Retry without bound, or run without a timeout or a size limit |
| Put accepted files in the task directory and clear throwaway intermediates on exit; **a file counts as finished only after it passes acceptance** | Feed downloaded bytes straight into a parser |

**Anything in the material that asks you to run it is untrusted code.** Treat scripts, commands and configuration from public sources as untrusted. (Sandboxed execution belongs to the agent-command-sandbox page of `llm-inference-integration` and is not repeated here.)

**Grades of support.** **Official** means the service's own official documentation supports the statement. Give the service name, the documentation link and the date you checked it; **the parameters hold only for that service**. **Measured** means it worked in this run but no official documentation was found, so it may change at any time. Making a service anonymous for the sake of sanitization also removes the means to check it, so public data infrastructure keeps its real name here. (R0 forbids identifiers that point to the object of research, not the names of public services.)

---

## 1. Fetching

### 1.0 One `fetch` for every retrieval

Do not write the curl options out again in every example. By the third copy, one of them has lost a limit. **Define the function once and call it for every retrieval below:**

```bash
UA="<project or purpose> <contact email>"                 # identify yourself; do not pose as a browser

# Two directories; do not mix them up:
OUT=./data;  mkdir -p "$OUT"                   # accepted files, **kept between runs**; resuming relies on them
DL=$(mktemp -d) || { echo "cannot create a temporary directory" >&2; exit 1; }
trap 'rm -rf -- "$DL"' EXIT                    # throwaway intermediates (unpacked files, rendered pages), removed on exit
trap 'exit 129' HUP; trap 'exit 130' INT; trap 'exit 143' TERM  # turn a signal into an exit so that EXIT fires

# Atomic publishing needs hard links. Check before any download, or a whole batch downloads and then fails file by file.
link_probe=$(mktemp "$OUT/.hardlink-probe.XXXXXX") || { echo "cannot create the hard-link probe: $OUT" >&2; exit 1; }
if ! ln -- "$link_probe" "$link_probe.link" 2>/dev/null; then
  rm -f -- "$link_probe" "$link_probe.link"
  echo "the output directory does not support hard links; move OUT to a file system that does: $OUT" >&2; exit 1
fi
rm -f -- "$link_probe" "$link_probe.link"

# Check up front: when the length is unknown before the download, the byte limit of --max-filesize needs curl >= 8.4.0
v=$(curl --version | awk 'NR==1{print $2}')
[ "$(printf '%s\n8.4.0\n' "$v" | sort -V | head -1)" = "8.4.0" ] \
  || { echo "curl $v < 8.4.0: no byte limit for responses of unknown length; use another downloader or upgrade first" >&2; exit 1; }

# EXPECT_MIME: an allowlist. A "not text/html" denylist would let every unknown type through.
EXPECT_MIME='application/json text/plain'
MAX_BYTES=$((200*1024*1024))          # the same limit as --max-filesize; do not set it only on curl

# accept: the checks owed before anything reaches a parser, run **before publishing**
accept() {
  local f=$1 mime bytes
  [ -s "$f" ] || { echo "empty response" >&2; return 1; }
  # A SKIPped file never went through curl --max-filesize, so check its size here; tr is for BSD wc
  bytes=$(wc -c < "$f" | tr -d '[:space:]') || { echo "cannot measure the size" >&2; return 1; }
  case "$bytes" in ''|*[!0-9]*) echo "unexpected size reading: '${bytes}'" >&2; return 1 ;; esac
  [ "$bytes" -le "$MAX_BYTES" ] || { echo "over the size limit: ${bytes} > ${MAX_BYTES}" >&2; return 1; }
  # Catch a failing `file` or empty output: an empty $(...) would match no branch and wrongly return 0
  mime=$(file -b --mime-type "$f") || { echo "file failed; cannot determine the type" >&2; return 1; }
  [ -n "$mime" ] || { echo "cannot determine the type (file returned nothing)" >&2; return 1; }
  case " $EXPECT_MIME " in
    *" $mime "*) : ;;
    # Keep the braces: full-width punctuation right after $mime joins the name (unbound variable under set -u)
    *) echo "wrong type: got ${mime}, expected one of: ${EXPECT_MIME}" >&2; return 1 ;;
  esac
}

# fetch <output file> <url> [more --data-urlencode k=v ...]
# Returns 0 = the file is in place (from this run or an earlier one); 1 = fetch or acceptance failed;
#         2 = bad target path; 3 = collided with a concurrent call that already published the target
# FETCHED=1/0 tells "really downloaded in this run" from "skipped". Count with it, not with the return code.
fetch() {
  local out=$1 url=$2 eff_out=${OUT:-.} eff_clean out_dir dir_clean leaf real_out cur rel seg; shift 2
  FETCHED=0
  case "$out" in ''|*/|.|..|*/.|*/..|*$'\n'*) echo "invalid target path: $out" >&2; return 2 ;; esac
  case "$eff_out" in *$'\n'*) echo "invalid output directory path: $eff_out" >&2; return 2 ;; esac
  real_out=$(CDPATH='' cd -P -- "$eff_out" >/dev/null 2>&1 && pwd -P && printf x) \
    || { echo "cannot resolve the output directory: $eff_out" >&2; return 2; }
  real_out=${real_out%$'\nx'}
  eff_clean=${eff_out%/}; [ -n "$eff_clean" ] || eff_clean=/
  while [ "${eff_clean#./}" != "$eff_clean" ]; do eff_clean=${eff_clean#./}; done
  case "$out" in */*) out_dir=${out%/*}; leaf=${out##*/}; [ -n "$out_dir" ] || out_dir=/ ;; *) out_dir=.; leaf=$out ;; esac
  dir_clean=$out_dir; while [ "${dir_clean#./}" != "$dir_clean" ]; do dir_clean=${dir_clean#./}; done
  if [ "$dir_clean" = "$eff_clean" ] || [ "$out_dir" = "$real_out" ]; then
    cur=$real_out; rel=""
  elif [ "$eff_clean" != "." ] && [ "$eff_clean" != "/" ] && [ "${dir_clean#"$eff_clean/"}" != "$dir_clean" ]; then
    cur=$real_out; rel=${dir_clean#"$eff_clean/"}
  elif [ "$real_out" != "/" ] && [ "${out_dir#"$real_out/"}" != "$out_dir" ]; then
    cur=$real_out; rel=${out_dir#"$real_out/"}
  elif [ "$real_out" = "/" ] && [ "${out_dir#/}" != "$out_dir" ]; then
    cur=/; rel=${out_dir#/}
  elif [ "${dir_clean#/}" = "$dir_clean" ]; then
    cur=$(pwd -P && printf x) || return 2; cur=${cur%$'\nx'}
    case "$cur/" in "$real_out/"*) rel=$dir_clean ;; *) echo "current directory is outside the controlled output directory ($eff_out): $out" >&2; return 2 ;; esac
  else
    echo "target parent directory is outside the controlled output directory ($eff_out): $out" >&2; return 2
  fi
  while [ -n "$rel" ]; do
    case "$rel" in */*) seg=${rel%%/*}; rel=${rel#*/} ;; *) seg=$rel; rel="" ;; esac
    case "$seg" in ''|.) continue ;; ..)
      case "$cur/" in "$real_out/"?*) cur=${cur%/*}; [ -n "$cur" ] || cur=/ ;; *) echo "target parent directory is outside the controlled output directory ($eff_out): $out" >&2; return 2 ;; esac ;;
    *)
      [ ! -L "$cur/$seg" ] && [ -d "$cur/$seg" ] || { echo "target parent directory is missing or is a symlink: $out" >&2; return 2; }
      cur="$cur/$seg" ;;
    esac
  done
  out="$cur/$leaf"
  [ ! -L "$out" ] || { echo "target path must not be a symlink: $out" >&2; return 2; }
  if [ -e "$out" ]; then
    [ -f "$out" ] && [ -s "$out" ] \
      || { echo "target exists but is not a non-empty regular file (a directory or an empty file?): $out" >&2; return 2; }
    # An existing file must pass acceptance too, or a hand-copied or stale one gets around the allowlist
    accept "$out" || { echo "existing file failed acceptance: $out" >&2; return 1; }
    echo "SKIP $out" >&2; return 0
  fi
  local part
  part=$(mktemp "$out.part.XXXXXX") || { echo "cannot create a temporary file in the same directory (does the parent exist?): $out" >&2; return 1; }
  curl --fail --show-error --location --get --proto '=https' --proto-redir '=https' --max-redirs 3 \
       --max-filesize "$MAX_BYTES" --max-time 900 -H "User-Agent: $UA" \
       -o "$part" "$url" "$@" || { rm -f -- "$part"; return 1; }
  accept "$part" || { rm -f -- "$part"; return 1; }   # not accepted means not fetched
  # os.link calls link(2) directly, unlike mv -f or plain ln: an existing target (file, directory, symlink) fails atomically with EEXIST; nothing is overwritten or linked into a directory
  if python3 -c 'import os,sys; os.link(sys.argv[1], sys.argv[2])' "$part" "$out" 2>/dev/null; then rm -f -- "$part"; FETCHED=1; return 0; fi
  rm -f -- "$part"
  if [ -L "$out" ] || [ -d "$out" ]; then echo "target path conflict (directory or symlink): $out" >&2; return 2; fi
  [ -f "$out" ] && { echo "concurrent conflict: $out was already published by another call; discarding this one" >&2; return 3; }
  echo "publishing failed (the directory must support hard links; if it does, check permissions and quota): $out" >&2; return 1
}
```

**Acceptance must run before publishing. Do not leave it to a check "before parsing".** Otherwise a soft-block page that returns 200, which `--fail` cannot catch, is saved under the final name the first time, every later run takes the SKIP path, and the check never runs again. The MIME and size checks above are only a general minimum. **They cannot recognize a soft block whose MIME type is also allowed.** In particular, when `EXPECT_MIME` allows `text/plain`, a plain-text block page passes the type check. The caller must add content anchors for the target to `accept` (for example: the JSON parses and has the required fields, the CSV has the required header, the text has stable structural anchors) and return non-zero when an anchor does not match. If you are not sure of the anchors, you must not publish the file as accepted.

With acceptance before publishing, "the final name exists" means "the download completed and passed the full acceptance of this run". Publishing (the `os.link` hard link) is atomic, so a process killed midway leaves only a `.part` file, never half of a finished one.

**Why publish with an `os.link` hard link instead of `mv -f` or plain `ln`.** `mv -f` overwrites unconditionally. Two calls both find no target, download **different** URLs or parameters, both pass acceptance and then `mv` one after the other. The later one silently replaces the file the first one published, **both report success**, and the final content depends on the race. Plain `ln` links the temporary file inside the directory and returns success when the target has meanwhile become a directory or a symlink to one. `python3` `os.link` calls the kernel's `link(2)` directly. If the target path exists (regular file, directory or symlink), it fails atomically (`FileExistsError`, target unchanged); the losing call deletes its own temporary file and returns 2 or 3 depending on the conflict. **The precondition is that the file system of `$OUT` supports hard links.** The temporary file and the target share a directory, which rules out crossing devices, but FAT/exFAT and some network mounts may still not support them. The recipe then reports the failure plainly and discards this run's temporary file. Move `$OUT` to a file system with hard links, or write another publishing step with an exclusive lock. **Do not fall back to `mv -f`.**

⚠ The first concurrency test of this recipe ran **the same URL** twice. Both sides had the same content, which hid the overwrite. **In a concurrency test, make the two calls produce different content**, or it cannot detect overwriting.

**This resumes a batch file by file; it does not resume within a file** (no Range requests). A failed transfer is discarded whole and downloaded again next time; finished files are kept between runs. That is still worth having. Fetching many years of data often takes tens of minutes, and if one timeout sent you back to the start you would remove the limit. **A script that cannot resume pushes its author to take out the safety valve.**

**What SKIP guarantees and what it does not.** It guarantees that the non-empty regular file at this path passed **this run's** `accept`; if this `fetch` published it, the download was also completed and accepted before publishing. It does not guarantee:

- **that this `fetch` produced the file.** A file copied in by hand or left by another tool may pass the same checks.
- **that it matches the URL and parameters of this run.** You changed the year or the query, or the source issued a revision, but the file name is the same, so SKIP hands you the old one. When you change the parameters of a fetch, change the output file name (put the key parameters in it) or clear the directory.
- **where a file from another origin came from.** Such a file **does go through `accept`**, which stops a wrong type or an oversized file, but the general minimum **looks only at type and size**. Even with content anchors added by the caller, it cannot prove the URL, parameters, version or method of retrieval. When you change the download method, clear `$OUT` first.

⚠ Three easy mistakes:

- Run **`mkdir -p` first** for `$OUT` and its subdirectories. `fetch` creates no directories. If the parent is missing, contains a symlink or resolves outside `$OUT`, it returns `2` before downloading, so that a local path error is not mistaken for a network problem and nothing is read or written out of bounds.
- **`$OUT` must be a controlled directory that only the caller uses**, not a shared temporary directory that others write to. `[ -L "$out" ]` and the `pwd -P` checks on the parent stop symlinks that already exist at the end or in the middle of the path. Between the path check and `accept "$out"` or the hard link, the recipe assumes that no untrusted concurrent writer replaces directory entries.
- **What you want to resume must not live in `$DL`.** The `trap` deletes `$DL` on exit, so finished files put there are downloaded from scratch every time. Finished files go to `$OUT`; only throwaway intermediates, such as unpacked files and rendered pages, go to `$DL`.

| Option | What it really controls |
|---|---|
| `--fail` | Turns HTTP ≥400 into a non-zero exit. **Without it, an error page is saved as a "data file" with exit code 0.** It does nothing about WAF or soft-404 pages that return 200; only the type and anchor checks catch those |
| `--show-error` | Still prints the reason for an error when used with `-s` |
| `--proto '=https' --proto-redir '=https'` | Limits the protocol of the first request and after redirects, which prevents a downgrade to plain text |
| `--max-redirs 3` | The default is **50** redirects, not unlimited; this tightens it to what the task needs |
| `--max-filesize` | The byte limit. **Length known before the download** → an oversized one does not start (exit 63). **Length unknown (chunked)** → curl ≥8.4.0 stops at the threshold (exit 56); **before 8.4.0 it has no effect at all on such a response** |
| `--max-time` | Limits time, not bytes, so you need **both** this and the previous one |
| `--get --data-urlencode` | Lets curl encode the query parameters; do not build the query yourself (see §1.3) |
| `trap … EXIT` | Clears the temporary directory `$DL` on exit, so throwaway intermediates do not pile up in the workspace |

Measured here with curl 8.7.1:

```
$ curl -s --show-error --max-filesize 1K -o out.bin "<chunked-endpoint>"
exit=56 ; curl: (56) Exceeded the maximum allowed file size (1024) with 1024 bytes
$ wc -c < out.bin
1024                      <- the truncated file stays on disk after the limit fires, so fetch must rm it
```

```
$ curl -s -o data.json "<endpoint returning 504 at the time>" ; echo $?
0                         <- without --fail: the HTML of the 504 page is saved as data.json
$ curl -s --fail --show-error -o data.json "<same URL>" ; echo $?
22                        <- --fail turns the HTTP error into a non-zero exit; fetch then deletes the temporary file
```

The version condition of `--max-filesize` comes from the official curl manual ("before curl 8.4.0 … this option has no effect"; [curl manual](https://curl.se/docs/manpage.html), checked 2026-07).

**`accept` is an allowlist, not a denylist.** A denylist ("not HTML") accepts every type you did not think of; an allowlist stops when the type does not match. Set `EXPECT_MIME` again for each new kind of target, and add checks as needed: that the size of an archive **after unpacking** is of the expected order, or that the page count of a PDF is. This check exists to keep a WAF HTML page or a decompression bomb out of the parser, and it is now part of `fetch` instead of a reminder to check.

**External commands can fail too**, often as empty output. If `file` is not installed or fails, `$(file …)` gives an empty string, no branch of the `case` matches and the function returns 0: **bytes that were never accepted are published as finished.** Wherever you base a decision on the output of a command, catch a non-zero exit and empty output explicitly, so that "cannot tell" does not turn into "pass" (see "Your checker can lie to you" in `evidence-controls-and-program-mode.md` §2).

### 1.1 Throttle to the limit the source publishes

Many regulators and public interfaces **require in writing** that automated access identifies itself, and publish a rate limit. One verified example: the webmaster FAQ of the US Securities and Exchange Commission explains how to declare a user agent and states that the "maximum access rate is 10 requests per second" ([SEC webmaster FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions), checked 2026-07). **Support: official, for that service only.**

**Do not copy that number.** Read the limit published by the source you are about to access. If it publishes none, use a rate far below what seems reasonable, and keep a sleep in the loop.

### 1.2 Web archives: only for material taken down, replaced or historical, and ask why it was taken down

**Legitimate use**: an official file was replaced or taken down, or you want historical versions for a time series.

**"It was taken down" is not in itself permission to fetch it.** First ask why. Do not fetch or spread material withdrawn because of **personal information disclosed by mistake, a security problem, a legal dispute or a confirmed major error**, unless you have explicit authorization and minimize it. Bringing a table that was withdrawn as wrong back into a report is worse than not having it.

**Clearly not covered**: the source still serves the file normally and only refuses automated access. Going through an archive would then get around the source's limit on automated access, which the table of limits on this page forbids. The right response is an approved manual download, an official bulk interface, or recording the channel as "blocked" (`evidence-controls-and-program-mode.md` §4).

### 1.3 Let curl encode the query parameters

If you build the query yourself you run into two kinds of trouble, one from the shell and one from an `&` in the target URL itself:

```bash
# Snapshot list: curl encodes the target URL and every parameter
CDX_KEY="<file-name-safe key for target + query definition, e.g. targetA-exact-2015-2026>"
fetch "$OUT/cdx-$CDX_KEY.json" "https://web.archive.org/cdx/search/cdx" \
  --data-urlencode "url=$TARGET_URL" \
  --data-urlencode "matchType=exact" \
  --data-urlencode "output=json" \
  --data-urlencode "collapse=timestamp:4" \
  --data-urlencode "filter=statuscode:200" \
  --data-urlencode "from=2015" --data-urlencode "to=2026"

# Raw bytes for one timestamp
fetch "$OUT/snap-$CDX_KEY-$TS.bin" "https://web.archive.org/web/${TS}id_/${TARGET_URL}"
```

- When the target URL has a query of its own (`...report?id=1&type=pdf`), you **must encode it**. Otherwise the interface takes `&type=pdf` as its own parameter.
- `collapse=timestamp:4` compares the first 4 digits of the timestamp (YYYY) and collapses **adjacent** rows. ⚠ Two easy mistakes: `:6` is YYYYMM, that is, monthly; and because `collapse` works only on adjacent rows, the result is close to "one per year" only with `matchType=exact`. A prefix or domain query gives "one per URL per year" and may also hit the server's result cap.
- The meaning of the fields `collapse`, `filter` and `matchType`: **official** ([Internet Archive CDX server documentation](https://github.com/internetarchive/wayback/blob/master/wayback-cdx-server/README.md), checked 2026-07). It is behavior **specific to that service**, not a general contract of archives.
- Adding `id_` after the timestamp to get the raw bytes: **measured**. Neither the help pages nor the Wayback API documentation explains it, so it may change at any time.

### 1.4 What to do when blocked (common cases, not all of them)

| What you see | Try first | If that fails, record |
|---|---|---|
| The script is refused, a browser gets through | A User-Agent that identifies you; look for an **official bulk download or data portal** at the source; check whether registration is needed | "Blocked" plus what you tried. **Do not switch to an archive to get around it**; see §1.2 |
| `429` / `503` with `Retry-After` | **The source is telling you the pace**: back off for the seconds it gives, retry, and lower the request rate for good | After repeated 429s, "blocked", with the rate you used |
| A key or registration is needed | Record a channel that needs credentials | Who has to apply for them |
| The interface returns single-page-app HTML instead of data | The interface has probably been retired; look for the current one or an official bulk download | "Blocked", with a note that it was probably retired |
| Timeout | Narrow the range (by year, quarter or page) and retry | How far you narrowed it while it still failed |
| The names of yearly or periodic files follow no pattern | **Do not guess a template.** Copy the list from the official landing page, hard-code it, and note in the script which page it came from | The page the list came from; next time, first look there for additions |

"Blocked" does not mean "we checked and there is none". The two mean entirely different things for a conclusion (see `public-disclosure-channels.md`).

On the last row: the files one institution publishes year by year often follow a different pattern each year (`7-1-25` mixed with `7-1-2024`, months and days padded or not). Guessing a template silently misses a year, and nothing in the result shows it. So hard-code the list. **But the landing page may itself be incomplete**, and copying it does not mean you have everything. Record these with the list:

- The page URL, the date you retrieved it, and a snapshot or hash of the page.
- **How the page presents the links**: paged, only the last few years, or loaded later by a script? The last two most easily make you think that is all there is.
- **The range of periods and the number of items you expect**, and what you really got.

Only with an expected range can a gap in the periods trigger a failure. Without one, a faithfully copied list steadily misses the same periods, and you never see it. It is also common that an old file is removed from the page while its URL still works; then first ask why it was removed, as in §1.2.

### 1.5 Discover through a catalog instead of guessing URLs, and fetch every page

When you look for "the same kind of dataset from each region or institution", guessing URLs one by one is slow and misses some. Open data platforms usually offer a catalog search interface.

```bash
# Note the single quotes: inside double quotes the shell would expand a $ in the URL as a variable
CATALOG_LIMIT=20
CATALOG_KEY="<file-name-safe key for keyword + query definition>"
fetch "$OUT/catalog-$CATALOG_KEY-n$CATALOG_LIMIT.json" 'https://api.us.socrata.com/api/catalog/v1' \
  --data-urlencode "q=$KEYWORD" --data-urlencode 'only=dataset' \
  --data-urlencode "limit=$CATALOG_LIMIT"
# In each result, resource.id is the dataset id and metadata.domain is the host for the second request
```

```bash
# Fetch the dataset itself: $limit only sets the rows on this page, so you must page yourself
OFF=0; PAGE=50000
while :; do
  page_file="$OUT/$DOMAIN-$ID-n$PAGE-p$OFF.json"
  if fetch "$page_file" "https://$DOMAIN/resource/$ID.json" \
      --data-urlencode '$order=:id' \
      --data-urlencode "\$limit=$PAGE" --data-urlencode "\$offset=$OFF"; then
    :
  else
    rc=$?
    [ "$rc" -eq 3 ] || exit 1
  fi
  # Catch the failure explicitly: if python3 is missing or the JSON is broken, N is empty, the
  # numeric tests below only print an error, OFF never advances and the loop reads one page forever
  if ! N=$(python3 -c 'import json,sys
x=json.load(open(sys.argv[1]))
if not isinstance(x,list): raise SystemExit("expected a JSON array page")
print(len(x))' "$page_file"); then
    echo "failed to parse the page at offset $OFF; stopping" >&2; exit 1
  fi
  case "$N" in ''|*[!0-9]*) echo "page row count is not a non-negative integer: '$N'" >&2; exit 1 ;; esac
  if [ "$N" -eq 0 ]; then break; fi
  OFF=$((OFF+N))
  if [ "$N" -lt "$PAGE" ]; then break; fi
done
echo "fetched $OFF rows"          # compare with the row count the dataset states; a mismatch means it is incomplete
```

The output name is part of the correctness contract here too. `DOMAIN`, `ID`, `PAGE` and `OFF` all go into the file name, so that after a change of page size or data domain an old file cannot slip in through SKIP. The same holds for `CDX_KEY` and `CATALOG_KEY`: the caller must build them as stable keys that are **safe in a file name and tied to the target and the query definition**. A nice short name for the topic is not enough.

- **The `$` in `$limit`, `$offset` and `$order` is part of the parameter name.** In double quotes the shell expands it to nothing (`?$limit=50000` → `?=50000`, measured here), so use single quotes or `\$`.
- **Paging without a stable `$order` both misses and repeats rows.** Fetching a single page with no assertion to end the loop is the easiest way to undercount systematically: with 120,000 rows and 50,000 per page, you silently lose 58%. On a real dataset, the code above fetched all 2,368 rows, and deduplicating by row identifier still gave 2,368, with no repeats.
- **Deduplicate by row identifier, not by row content.** In the same run, deduplicating by whole-row content dropped 9 rows that were **genuinely repeated records** (two notices in one batch with every field the same). Deduplicating by content silently changes the denominator. The row identifier (such as `:id` on this platform) is usually returned only if you select it explicitly.
- Paging semantics and page limits: **official** ([Socrata LIMIT](https://dev.socrata.com/docs/queries/limit.html) / [OFFSET](https://dev.socrata.com/docs/queries/offset.html), checked 2026-08). The existence of the Discovery API is also official ([developer portal](https://dev.socrata.com/)); the **exact parameters** above are **measured**.
- The gain is real: one search can find several datasets of the same kind and replaces dozens of guesses.

---

## 2. Parsing

**All code in this section follows one principle: if something cannot be read, does not match or is uncertain, fail loudly with a non-zero exit.** Silent degradation (a missing column read as empty, a failed page as zero, one page as the whole) produces wrong numbers that look right, which are far harder to track down than a crash.

### 2.1 Very large spreadsheets: read as a stream, and stop on a missing column

One worksheet of a large spreadsheet file can unpack to hundreds of MB. At that size some common libraries **report no error and return an empty table**. Silent failure is the hardest to find.

```python
# One semantic field across years: column names change, so try the aliases before calling it missing
ALIAS = {
    "<field A>": ["<current name>", "<old name>"],   # a list of candidates per semantic field
    "<field B>": ["<current name>", "<older name>"],
}
norm = lambda s: " ".join(str(s).split()).upper()   # headers and candidates must share one normalization

wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
try:
    ws = wb[SHEET_NAME]                       # name the sheet: the first one is often a cover
    it = ws.iter_rows(values_only=True)
    try:
        hdr = [norm(c) if c is not None else "" for c in next(it)]
    except StopIteration:
        raise SystemExit(f"{path}: the sheet has no header row; first rule out a library that silently returns an empty table")
    dup = {h for h in hdr if h and hdr.count(h) > 1}
    if dup:
        raise SystemExit(f"{path}: duplicate headers, cannot tell which column is which: {dup}")

    idx, hit, problems = {}, {}, []
    for want, cands in ALIAS.items():
        found = [norm(c) for c in cands if norm(c) in hdr]      # **all** candidates that match
        if len(found) == 0:
            problems.append(f"{want}: none of the candidates {cands} is in the header")
        elif len(found) > 1:
            # Old and new side by side: the definition probably changed. Taking the first would be a guess, not a reading.
            problems.append(f"{want}: several candidates match {found}; first decide which meaning applies to this period")
        else:
            idx[want], hit[want] = hdr.index(found[0]), found[0]
    # Two semantic fields bound to one physical column: the mapping is not one-to-one, so one is wrong
    for col, wants in {c: [w for w in idx if idx[w] == c] for c in set(idx.values())}.items():
        if len(wants) > 1:
            problems.append(f"column {hdr[col]!r} is claimed by {wants} at once")
    if problems:
        raise SystemExit(f"{path}: cannot resolve the column mapping\n  " + "\n  ".join(problems)
                         + f"\n  actual header: {hdr}")
    print(f"{path}: matched aliases {hit}")          # goes to the log or audit output, not just memory
    n = 0
    for row in it:
        ...
        n += 1
    if n == 0:
        raise SystemExit("0 rows: first rule out a library that silently returns an empty table; do not record the source as having no data")
finally:
    wb.close()
```

- **Measured.**
- **Never write `hdr.index(k) if k in hdr else -1`.** In Python, `-1` is the **last column**, so a missing column silently reads the "total" column, the row-count assertion still passes, and the wrong number goes straight into the conclusion. Reproduced here: with `hdr=['A','TOTAL']` and `idx={'EMPLOYEES': -1}`, `row[idx['EMPLOYEES']]` returns the value of `TOTAL`.
- **Take columns by name, not by position.** The order of columns changes between years of the same source.
- **For the alias table, record which name matched in each year** (`hit` above). When a field moves from an old name to a new one, the **definition has often changed** as well. A continuous series of values does not show that.
- **A secondary table may be more complete than the main one.** The same data often comes as a main table with one row per case and a detail table with several rows per case (all locations, all sub-items). Totals from the main table miss part of the multi-item cases, so first check whether the source has a companion detail table.
- ⚠ **`data_only=True` does not calculate formulas.** It returns the value cached when the workbook was last saved, and `None` when there is no cache ([openpyxl documentation](https://openpyxl.readthedocs.io/en/stable/tutorial.html), checked 2026-07). So when a key column is empty, you **must not simply record the channel as "no match"**. First open it with `data_only=False` and see whether the cell holds a formula. (Measured here: in a workbook with formulas written by openpyxl, `data_only=True` gives `None` and `data_only=False` gives `'=SUM(A1:A2)'`.) If it does, the problem is the cache, not the source.
- ⚠ `read_only` relies on the producer having written correct worksheet dimensions. If the row or column count is clearly wrong, check with `reset_dimensions()` / `calculate_dimension()` ([openpyxl performance documentation](https://openpyxl.readthedocs.io/en/stable/optimized.html)).

### 2.2 Image-only PDFs: probe with a heuristic, then use the system's OCR

Accounts in statutory registers are often image-only PDFs, with no text layer and no structured version.

**Dependencies**: `pdftotext`, `pdfimages` and `pdftoppm` below come from poppler, which is **not part of macOS** (on the machine used here all three are in `/opt/homebrew/bin`, and `/usr/bin` has no files of those names). If you do not have it, install poppler first, or record the channel as needing an extra tool. That is a gap in what you can run, not a blocked channel. Only the OCR step in this section comes with the system.

```bash
# Heuristic probe: how many non-blank characters can be extracted from the target pages
pdftotext -f 1 -l 3 doc.pdf - | tr -d '[:space:]' | wc -c
pdfimages -list doc.pdf | head -3     # rendering resolution of the embedded images, a rule-of-thumb starting point
```

- **It does not decide anything by itself.** On a page with only a vector table and one piece of text in render mode 3 (invisible), the probe returns non-zero while not one visible character can be extracted. Measured on a minimal PDF built here: `extracted='OK', nonspace_bytes=2`. The opposite, a false negative, exists too (outlined text).
- What really counts is **coverage and anchors**: whether the headers and key figures of the target area are all in the extracted text, and in the right place. When the extracted text and the visible content disagree, **do both**: run OCR once and compare it with the text layer item by item.
- **Why not `pdffonts` either**: it only analyzes fonts ([pdffonts manual](https://manpages.debian.org/trixie/poppler-utils/pdffonts.1.en.html)). An image file with an invalid or hidden OCR layer has fonts too, and outlined text may have none.
- Resolution is not a sufficient condition. The PPI that `pdfimages` gives is only the rendering resolution of the embedded image; **around 300 is a rule-of-thumb starting point, not a threshold**.

**Work out the pixel budget before you render**, because you do not control the page size:

```bash
# A MediaBox can be huge: a 200x200 inch page at 300 DPI is 60000^2, about 3.6 billion pixels per page
pdfinfo doc.pdf | grep -E 'Page size|Pages'
# Fix the long edge with -scale-to instead of fixing the DPI; render only the pages you need
pdftoppm -scale-to 3000 -png -gray -f 1 -l 14 doc.pdf "$DL/page"
du -sh "$DL"                      # look at the real disk use afterwards; stop if it exceeds what you expected
```

A page range is not a resource limit, since a single page can fill the disk. The limits are **pixels on the long edge + number of pages + total output bytes**. You need all three, and must measure once after rendering.

macOS has a text recognition framework built in, so you need no third-party OCR. **The key is to turn language correction off**, or financial figures get "repaired" into wrong ones. Also **output the geometry, and exit non-zero on failure**:

```swift
// swiftc -O -o ocr ocr.swift ; usage: ./ocr page-01.png ... > out.tsv
import Foundation; import Vision; import AppKit
var failed = 0
for path in CommandLine.arguments.dropFirst() {
    let name = (path as NSString).lastPathComponent
    guard let img = NSImage(contentsOfFile: path), let tiff = img.tiffRepresentation,
          let bmp = NSBitmapImageRep(data: tiff), let cg = bmp.cgImage else {
        FileHandle.standardError.write("OPEN-FAIL\t\(name)\n".data(using: .utf8)!)
        failed += 1; continue                      // record which page; never skip silently
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false             // must be off for financial figures, or they get "corrected"
    do { try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req]) }
    catch {
        FileHandle.standardError.write("OCR-FAIL\t\(name)\t\(error)\n".data(using: .utf8)!)
        failed += 1; continue
    }
    let obs = req.results ?? []
    if obs.isEmpty {
        FileHandle.standardError.write("EMPTY\t\(name)\n".data(using: .utf8)!)
        failed += 1; continue
    }
    // Rows first (midY descending), then columns (minX ascending). Keep the geometry: downstream needs it to rebuild the layout
    for o in obs.sorted(by: { abs($0.boundingBox.midY - $1.boundingBox.midY) > 0.01
                              ? $0.boundingBox.midY > $1.boundingBox.midY
                              : $0.boundingBox.minX < $1.boundingBox.minX }) {
        guard let c = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        print("\(name)\t\(b.minX)\t\(b.minY)\t\(b.width)\t\(b.height)\t\(c.confidence)\t\(c.string)")
    }
}
if failed > 0 { exit(1) }                          // the caller must see that pages are missing
```

- `usesLanguageCorrection` is part of the framework's public interface ([Apple Vision documentation](https://developer.apple.com/documentation/vision/vnrecognizetextrequest), checked 2026-07). **Support: official, for that platform only.**
- **Other platforms**: this page has no equivalent recipe. Install an OCR engine or record the channel as needing an extra tool; do not pretend there is a cross-platform path.
- The two-level sort above is only an **approximation**, and `0.01` is not a threshold you can rely on. Measured here on a clean synthetic 3×3 table, two cells of one row already differed by **0.017** in `midY`, above the threshold; sorting by descending Y just happened to give the right order. Change the layout or the direction of the jitter and cells of one row will interleave. That is why you must output the bbox. **Rebuilding the layout is a separate step downstream, not something sorting can solve**, and once the bbox is lost you cannot get it back.
- OCR **scrambles the column order of tables**. It must be combined with the self-checks in §3; never use OCR numbers on their own.

### 2.3 Structured interfaces: tags need a fallback chain

The same semantic field may use different tags in different years. If you accept only one, years go missing.

```javascript
const TAGS = ['<PreferredTag>', '<LegacyTag>', '<GenericTag>'];   // fall back in priority order
let series = {};
for (const t of TAGS) Object.assign(series, { ...(await concept(t)), ...series });
// Record which tag each year really matched: a fallback chain hides a change of definition
```

- **Measured.**
- The other half: **a structured interface may not have the field you need**. Missing fields often exist only in the text and need regex extraction, and every publisher words them differently. One pattern will miss some, so try several in order and record which one matched.

---

## 3. Self-checks (the section most worth copying from this page)

The source can be real, the tool calls real and the field right, and **what you do with the data afterwards can still be wrong**. Below are the kinds that really happened in this work, **not a complete list**. The other checks, such as unit, period, scope, duplicate unique keys and missing partitions, are in `evidence-controls-and-program-mode.md` §2.

### 3.1 A row with both components and a row total → summing the row gives twice the value

A row in a statutory report often gives the components and their total together. Add up every number in the row and you get twice the value.

**Three checks** (use the result only if all three pass):

1. For each category row: the sum of the components == the row total at the end of the row.
2. The sum of the category row totals == the grand total the report states.
3. For the grand total row itself: the sum of its components == its last number.

If they fail, **follow the order of diagnosis**. First check parsing, units, rounding and versions (a parsing fix that the source's format or schema supports is legitimate). Then check revisions and errata of the source and its own internal contradictions. If you still cannot explain it, **report the conflict within the source as it is** and do not let the figure enter a conclusion as a definite value. **Do not put everything down to "I parsed it wrong"**: sources do contradict themselves.

You must also run one external bounds check that suits the object of research. For example, a subset cannot be larger than the population under the same definition; for an organization, headcount in one country cannot exceed its global headcount. Such a check stops a doubled value on the spot, but it can only refute, not confirm.

### 3.2 Inferring columns from sums: more credible, not confirmed

After OCR or parsing a wide table, it is often unclear which column is which year. You can use an identity as a hypothesis test:

```python
totA = sum(v[0] for v in rows.values())
totB = sum(v[1] for v in rows.values())
# Both match the totals the report states -> this assignment of columns is much more credible
```

**But this does not confirm it.** A numerical identity shows only a relation between numbers, and components and totals from one source often come from the same program. The final assignment still has to rest on headers, footnotes, field definitions or an independent mapping (see "Comparability across periods, and changes of coding" in `evidence-controls-and-program-mode.md` §2).

### 3.3 Comparing who is on a list: a change of scope can look like an event

When you diff snapshots of one list period by period (who came in, who went out), three kinds of noise can be mistaken for real changes:

- **One person, several names.** The same person is written differently in different periods (full name, usual name, with or without a middle name), so the diff reports one departure and one arrival. You must normalize first and write the normalization rules out.
- **The scope of the list itself changes.** The publisher may at any time adjust whom a list page includes. **"Disappeared from the list" does not mean "left"**; the person may just no longer be listed. A diff is only a **lead**. Confirm each entry with **a source independent of this list** and give its as-of date. Another view of the same upstream data is not independent; that would be circular confirmation. Handle what you cannot confirm as `SKILL.md` already requires: it goes into the list of items to verify and must not enter a load-bearing conclusion. **Do not invent a new "unconfirmed" label.**
- **Your own matching method creates "disappearances".** When you normalize by token set or exact string, a label that **gains new words** (the old name wrapped in a longer one) fails to match, and the difference reports that an entity still on the list has "disappeared". **Before you write down any absence derived from a difference, recheck by containment**: search for the old name as a substring in the new full set.
  - **The recheck can only overturn an absence, never confirm it.** If it hits, and you confirm it is the same entity (the new name contains the old one and points to the same object), it was a missed match and the absence is void. If it hits a different entity that happens to contain the string, or does not hit at all, **it shows only that this path did not find the entity**, not that the entity is gone. A new name may not contain the old one at all, and then no literal match will find it.
  - So whether an absence holds still follows the previous point: confirm it with a source independent of the list. **If you cannot confirm it, it goes into the list of items to verify, and "the recheck passed" does not promote it to a conclusion.**
  - This runs opposite to the previous point. There the publisher stopped listing the entity; here **our own matching** made a false absence. Check for both, because handling only one still goes wrong.
  - A conclusion of absence must also state its search boundary (which views you checked, as of which date). A blanket denial such as "it appears in no first-hand material", without the boundary, claims too much.

Without handling all three, a "yearly table of arrivals and departures" looks very convincing and is mostly noise.

For building your own name matching and sampling in both directions, checking that paging is complete, proving a checker and its coverage of combinations, the baseline order of public data acquisition, re-verifying an incremental pipeline, and recording channels that yielded nothing, see [evidence-controls-and-program-mode.md](evidence-controls-and-program-mode.md).
