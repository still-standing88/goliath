# aria2 Feature Matrix

Full inventory of aria2 1.37.0 features exposed by `src/core/aria2/option_catalog.py`. Generated from `aria2-manual.txt` / `aria2-manual2.txt` at the repo root. Every item below is a checklist entry for whether the Goliath GUI surfaces that feature -- check items off as the UI grows to cover them.

**Totals:** 197 command-line/input-file options, 36 RPC methods, 6 WebSocket notifications, 33 exit status codes, 37 `tellStatus` response keys.

## Table of contents

- [Basic Options](#basic-options) (7)
- [HTTP/FTP/SFTP Options](#httpftpsftp-options) (26)
- [HTTP Specific Options](#http-specific-options) (22)
- [Cookie Options](#cookie-options) (2)
- [FTP Specific Options](#ftp-specific-options) (8)
- [SFTP Specific Options](#sftp-specific-options) (1)
- [BitTorrent Options](#bittorrent-options) (46)
- [Metalink Options](#metalink-options) (9)
- [RPC Options](#rpc-options) (14)
- [Logging Options](#logging-options) (2)
- [Advanced Options](#advanced-options) (60)
- [RPC Methods](#rpc-methods) (36)
- [WebSocket Notifications](#websocket-notifications) (6)
- [Exit Status Codes](#exit-status-codes) (33)
- [`aria2.tellStatus` Response Keys](#aria2tellstatus-response-keys) (37)

---

## Command-line / Input-file Options

Scope legend: **global + per-download** = usable in aria2.conf, per-download via `addUri`/`addTorrent`/`addMetalink`, and live via `changeOption`/`changeGlobalOption`. **global only** = aria2.conf / `changeGlobalOption` only. **per-download only** = only attachable to one specific download. **cmdline/aria2.conf only** = startup-time setting, not reachable via RPC.

### Basic Options

7 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--check-integrity` | `-V` | bool | false | global + per-download | Validate piece or whole-file hashes after download (BitTorrent, Metalink checksums, or --checksum) and re-download damaged parts. |
| [ ] | `--continue` | `-c` | bool | *(none)* | global + per-download | Continue downloading a partially downloaded file, as if resuming a browser or sequential-download-tool transfer. HTTP(S)/FTP only. |
| [ ] | `--dir` | `-d` | path | *(none)* | global + per-download | Directory where downloaded files are saved. |
| [ ] | `--help` | `-h` | str | #basic | cmdline/aria2.conf only | Show usage help, optionally scoped to a #tag (e.g. #http) or filtered by a keyword. |
| [ ] | `--input-file` | `-i` | path | *(none)* | cmdline/aria2.conf only | Path to a file listing URIs (and optional per-URI options) to download; supports gzip compression, and "-" reads from stdin. |
| [ ] | `--log` | `-l` | path | *(none)* | global only | Path to the log file. Use "-" to log to stdout, or an empty string (or omit the option) to disable logging. |
| [ ] | `--max-concurrent-downloads` | `-j` | int | 5 | global only | Maximum number of downloads to run in parallel from the queue. |

### HTTP/FTP/SFTP Options

26 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--all-proxy` | `` | str | *(none)* | global + per-download | Proxy server used for all protocols, format [http://][USER:PASSWORD@]HOST[:PORT]; overridden by protocol-specific proxy options. |
| [ ] | `--all-proxy-passwd` | `` | str | *(none)* | global + per-download | Password for the --all-proxy server. |
| [ ] | `--all-proxy-user` | `` | str | *(none)* | global + per-download | Username for the --all-proxy server. |
| [ ] | `--checksum` | `` | str | *(none)* | per-download only | Expected checksum as TYPE=DIGEST (e.g. sha-1=...) used to verify HTTP(S)/FTP downloads. |
| [ ] | `--connect-timeout` | `` | int | 60 | global + per-download | Seconds allowed to establish a connection to an HTTP/FTP/proxy server. |
| [ ] | `--dry-run` | `` | bool | false | global + per-download | Only check that the remote file is available without downloading it; cancels BitTorrent downloads entirely. |
| [ ] | `--lowest-speed-limit` | `` | size | 0 | global + per-download | Close a connection whose speed drops to or below this value (bytes/sec); 0 disables the limit. Does not affect BitTorrent. |
| [ ] | `--max-connection-per-server` | `-x` | int | 1 | global + per-download | Maximum simultaneous connections to a single server for one download. |
| [ ] | `--max-file-not-found` | `` | int | 0 | global + per-download | Abort the download after this many consecutive "file not found" responses from HTTP/FTP servers; 0 disables the check. |
| [ ] | `--max-tries` | `-m` | int | 5 | global + per-download | Number of retry attempts for a download; 0 means unlimited. |
| [ ] | `--min-split-size` | `-k` | size | 20M | global + per-download | Minimum byte range aria2 will split a file into when segmenting a download across multiple connections. |
| [ ] | `--netrc-path` | `` | path | $(HOME)/.netrc | cmdline/aria2.conf only | Path to the netrc file used for HTTP/FTP/SFTP credentials (file permissions must be 600). |
| [ ] | `--no-netrc` | `-n` | bool | false | global + per-download | Disable netrc-based credential lookup. |
| [ ] | `--no-proxy` | `` | str | *(none)* | global + per-download | Comma-separated hosts, domains, and network addresses that should bypass any configured proxy. |
| [ ] | `--out` | `-o` | path | *(none)* | per-download only | Output file name for the download, relative to --dir; ignored for BitTorrent/Metalink downloads and when --force-sequential is used. |
| [ ] | `--proxy-method` | `` | choice (get/tunnel) | get | global + per-download | HTTP method used when talking to a proxy; HTTPS downloads always use tunnel regardless of this setting. |
| [ ] | `--remote-time` | `-R` | bool | false | global + per-download | Apply the remote file's timestamp to the local file when the server reports one. |
| [ ] | `--retry-wait` | `` | int | 0 | global + per-download | Seconds to wait between retries; retries happen when SEC > 0 and the server returns 503. |
| [ ] | `--reuse-uri` | `` | bool | true | global + per-download | Reuse already-used URIs if no unused URIs remain for a download. |
| [ ] | `--server-stat-if` | `` | path | *(none)* | cmdline/aria2.conf only | File from which a previously saved server performance profile is loaded. |
| [ ] | `--server-stat-of` | `` | path | *(none)* | global only | File to which the server performance profile (used by the feedback/adaptive URI selectors) is saved. |
| [ ] | `--server-stat-timeout` | `` | int | 86400 | cmdline/aria2.conf only | Seconds after which a cached server performance profile entry is considered stale. |
| [ ] | `--split` | `-s` | int | 5 | global + per-download | Number of connections used to download a single file; extra URIs beyond this count are used as backups. |
| [ ] | `--stream-piece-selector` | `` | choice (default/inorder/random/geom) | default | global + per-download | Algorithm used to choose which piece to fetch next during an HTTP/FTP segmented download. |
| [ ] | `--timeout` | `-t` | int | 60 | global + per-download | General socket timeout in seconds. |
| [ ] | `--uri-selector` | `` | choice (inorder/feedback/adaptive) | feedback | global + per-download | Algorithm used to choose which mirror URI to try next. |

### HTTP Specific Options

22 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--ca-certificate` | `` | path | *(none)* | cmdline/aria2.conf only | PEM file of CA certificates used to verify HTTPS peers when --check-certificate is enabled. |
| [ ] | `--certificate` | `` | path | *(none)* | cmdline/aria2.conf only | Client certificate (PKCS12 or PEM) used for HTTPS client authentication. |
| [ ] | `--check-certificate` | `` | bool | true | cmdline/aria2.conf only | Verify the HTTPS peer against the configured CA certificates. |
| [ ] | `--enable-http-keep-alive` | `` | bool | true | global + per-download | Enable HTTP/1.1 persistent (keep-alive) connections. |
| [ ] | `--enable-http-pipelining` | `` | bool | false | global + per-download | Enable HTTP/1.1 request pipelining. |
| [ ] | `--header` | `` | str | *(none)* | global + per-download | Extra HTTP request header to append; repeat the option to add multiple headers. |
| [ ] | `--http-accept-gzip` | `` | bool | false | global + per-download | Send an Accept-Encoding header for gzip/deflate and inflate the response body if the server compresses it. |
| [ ] | `--http-auth-challenge` | `` | bool | false | global + per-download | Only send the HTTP Authorization header once the server challenges for it, instead of always. |
| [ ] | `--http-no-cache` | `` | bool | false | global + per-download | Send Cache-Control/Pragma no-cache headers to bypass cached content. |
| [ ] | `--http-passwd` | `` | str | *(none)* | global + per-download | Password for HTTP authentication, applied to all URIs. |
| [ ] | `--http-proxy` | `` | str | *(none)* | global + per-download | Proxy server used for HTTP downloads. |
| [ ] | `--http-proxy-passwd` | `` | str | *(none)* | global + per-download | Password for --http-proxy. |
| [ ] | `--http-proxy-user` | `` | str | *(none)* | global + per-download | Username for --http-proxy. |
| [ ] | `--http-user` | `` | str | *(none)* | global + per-download | Username for HTTP authentication, applied to all URIs. |
| [ ] | `--https-proxy` | `` | str | *(none)* | global + per-download | Proxy server used for HTTPS downloads. |
| [ ] | `--https-proxy-passwd` | `` | str | *(none)* | global + per-download | Password for --https-proxy. |
| [ ] | `--https-proxy-user` | `` | str | *(none)* | global + per-download | Username for --https-proxy. |
| [ ] | `--no-want-digest-header` | `` | bool | false | cmdline/aria2.conf only | Suppress the Want-Digest request header aria2 normally sends. |
| [ ] | `--private-key` | `` | path | *(none)* | cmdline/aria2.conf only | Decrypted PEM private key paired with --certificate. |
| [ ] | `--referer` | `` | str | *(none)* | global + per-download | HTTP Referer header sent with requests; "*" reuses the download URI itself as the referer. |
| [ ] | `--use-head` | `` | bool | false | global + per-download | Issue a HEAD request before the first GET to an HTTP server. |
| [ ] | `--user-agent` | `-U` | str | aria2/$VERSION | global + per-download | User-Agent string sent with HTTP(S) requests. |

### Cookie Options

2 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--load-cookies` | `` | path | *(none)* | cmdline/aria2.conf only | Load cookies from a Netscape/Mozilla, Firefox3, or Chromium/Chrome (SQLite3) cookie file. |
| [ ] | `--save-cookies` | `` | path | *(none)* | global only | Save session and persistent cookies to a file in Netscape/Mozilla format, overwriting it if it exists. |

### FTP Specific Options

8 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--ftp-passwd` | `` | str | ARIA2USER@ | global + per-download | Password for FTP; if the URI has a username but no password, aria2 first tries netrc before falling back to this value. |
| [ ] | `--ftp-pasv` | `-p` | bool | true | global + per-download | Use passive-mode FTP; false uses active mode. Ignored for SFTP. |
| [ ] | `--ftp-proxy` | `` | str | *(none)* | global + per-download | Proxy server used for FTP downloads. |
| [ ] | `--ftp-proxy-passwd` | `` | str | *(none)* | global + per-download | Password for --ftp-proxy. |
| [ ] | `--ftp-proxy-user` | `` | str | *(none)* | global + per-download | Username for --ftp-proxy. |
| [ ] | `--ftp-reuse-connection` | `` | bool | true | global + per-download | Reuse the FTP control connection across requests. |
| [ ] | `--ftp-type` | `` | choice (binary/ascii) | binary | global + per-download | FTP transfer type. Ignored for SFTP. |
| [ ] | `--ftp-user` | `` | str | anonymous | global + per-download | Username for FTP, applied to all URIs. |

### SFTP Specific Options

1 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--ssh-host-key-md` | `` | str | *(none)* | global + per-download | Expected SSH host public key fingerprint as TYPE=DIGEST (sha-1 or md5); used to validate the SFTP server's host key. |

### BitTorrent Options

46 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--bt-detach-seed-only` | `` | bool | false | cmdline/aria2.conf only | Exclude seed-only torrents when counting active downloads against --max-concurrent-downloads. |
| [ ] | `--bt-enable-hook-after-hash-check` | `` | bool | true | global + per-download | Allow the --on-bt-download-complete hook to run after a successful hash check. |
| [ ] | `--bt-enable-lpd` | `` | bool | false | global + per-download | Enable Local Peer Discovery; ignored for torrents with the private flag set. |
| [ ] | `--bt-exclude-tracker` | `` | str | *(none)* | global + per-download | Comma-separated tracker announce URIs to remove from the torrent; "*" removes them all. |
| [ ] | `--bt-external-ip` | `` | str | *(none)* | global + per-download | External IP address to advertise to trackers and DHT. |
| [ ] | `--bt-force-encryption` | `` | bool | false | global + per-download | Require obfuscated, encrypted BitTorrent connections (shorthand for --bt-require-crypto with --bt-min-crypto-level=arc4). |
| [ ] | `--bt-hash-check-seed` | `` | bool | true | global + per-download | Continue seeding after a hash check confirms the file is already complete. |
| [ ] | `--bt-load-saved-metadata` | `` | bool | false | global + per-download | Try loading metadata previously saved with --bt-save-metadata before fetching it from DHT for a magnet link. |
| [ ] | `--bt-lpd-interface` | `` | str | *(none)* | cmdline/aria2.conf only | Network interface (name or IP address) used for Local Peer Discovery. |
| [ ] | `--bt-max-open-files` | `` | int | 100 | global only | Maximum number of files kept open simultaneously across multi-file BitTorrent/Metalink downloads, globally. |
| [ ] | `--bt-max-peers` | `` | int | 55 | global + per-download | Maximum peers per torrent; 0 means unlimited. |
| [ ] | `--bt-metadata-only` | `` | bool | false | global + per-download | Download only the torrent metadata from a magnet link, without downloading the file content. |
| [ ] | `--bt-min-crypto-level` | `` | choice (plain/arc4) | plain | global + per-download | Minimum acceptable BitTorrent message encryption level; aria2 picks the lowest level a peer offers that still satisfies this. |
| [ ] | `--bt-prioritize-piece` | `` | str | *(none)* | global + per-download | Prioritize the first and/or last pieces of each file (head[=SIZE],tail[=SIZE]) to make previewing possible. |
| [ ] | `--bt-remove-unselected-file` | `` | bool | false | global + per-download | Delete unselected files from disk once the selected files (see --select-file) finish downloading. |
| [ ] | `--bt-request-peer-speed-limit` | `` | size | 50K | global + per-download | Target overall torrent speed used to decide when aria2 should seek out more peers. |
| [ ] | `--bt-require-crypto` | `` | bool | false | global + per-download | Reject legacy, unencrypted BitTorrent handshakes; only obfuscated handshakes are accepted. |
| [ ] | `--bt-save-metadata` | `` | bool | false | global + per-download | Save magnet-link metadata to a .torrent file alongside the download once it's fetched from DHT. |
| [ ] | `--bt-seed-unverified` | `` | bool | false | global + per-download | Seed previously downloaded files without re-verifying their piece hashes. |
| [ ] | `--bt-stop-timeout` | `` | int | 0 | global + per-download | Stop a torrent if its download speed stays at 0 for this many consecutive seconds; 0 disables the check. |
| [ ] | `--bt-tracker` | `` | str | *(none)* | global + per-download | Additional comma-separated tracker announce URIs, added after any exclusions from --bt-exclude-tracker. |
| [ ] | `--bt-tracker-connect-timeout` | `` | int | 60 | global + per-download | Seconds allowed to establish a connection to a tracker. |
| [ ] | `--bt-tracker-interval` | `` | int | 0 | global + per-download | Fixed seconds between tracker requests, overriding the tracker's own interval; 0 lets aria2 decide based on the tracker response. |
| [ ] | `--bt-tracker-timeout` | `` | int | 60 | global + per-download | Socket timeout in seconds for tracker requests. |
| [ ] | `--dht-entry-point` | `` | str | *(none)* | cmdline/aria2.conf only | HOST:PORT entry point used to bootstrap the IPv4 DHT network. |
| [ ] | `--dht-entry-point6` | `` | str | *(none)* | cmdline/aria2.conf only | HOST:PORT entry point used to bootstrap the IPv6 DHT network. |
| [ ] | `--dht-file-path` | `` | path | $HOME/.aria2/dht.dat or $XDG_CACHE_HOME/aria2/dht.dat | cmdline/aria2.conf only | Path to the IPv4 DHT routing table file. |
| [ ] | `--dht-file-path6` | `` | path | $HOME/.aria2/dht6.dat or $XDG_CACHE_HOME/aria2/dht6.dat | cmdline/aria2.conf only | Path to the IPv6 DHT routing table file. |
| [ ] | `--dht-listen-addr6` | `` | str | *(none)* | cmdline/aria2.conf only | Global unicast IPv6 address to bind the DHT socket to. |
| [ ] | `--dht-listen-port` | `` | str | 6881-6999 | cmdline/aria2.conf only | UDP port(s) used for DHT (IPv4/IPv6) and the UDP tracker; accepts comma lists and ranges. |
| [ ] | `--dht-message-timeout` | `` | int | 10 | cmdline/aria2.conf only | Seconds before a DHT message is considered timed out. |
| [ ] | `--enable-dht` | `` | bool | true | cmdline/aria2.conf only | Enable IPv4 DHT (also enables UDP tracker support); ignored for torrents with the private flag set. |
| [ ] | `--enable-dht6` | `` | bool | *(none)* | cmdline/aria2.conf only | Enable IPv6 DHT; ignored for torrents with the private flag set. Uses the port set by --dht-listen-port. |
| [ ] | `--enable-peer-exchange` | `` | bool | true | global + per-download | Enable the Peer Exchange (PEX) extension; ignored for torrents with the private flag set. |
| [ ] | `--follow-torrent` | `` | choice (true/false/mem) | true | global + per-download | Automatically parse and download from .torrent files/content; "mem" keeps the parsed torrent in memory instead of writing it to disk. |
| [ ] | `--index-out` | `-O` | str | *(none)* | per-download only | Map a file index (from --show-files) to an explicit output path relative to --dir; repeatable for multiple files. |
| [ ] | `--listen-port` | `` | str | 6881-6999 | cmdline/aria2.conf only | TCP port(s) used for incoming BitTorrent peer connections; accepts comma lists and ranges. |
| [ ] | `--max-overall-upload-limit` | `` | size | 0 | global only | Overall BitTorrent upload speed cap across all torrents, in bytes/sec; 0 is unrestricted. |
| [ ] | `--max-upload-limit` | `-u` | size | 0 | global + per-download | Per-torrent upload speed cap in bytes/sec; 0 is unrestricted. |
| [ ] | `--peer-agent` | `` | str | aria2/$MAJOR.$MINOR.$PATCH | cmdline/aria2.conf only | Client version string sent during the BitTorrent extended handshake. |
| [ ] | `--peer-id-prefix` | `` | str | A2-$MAJOR-$MINOR-$PATCH- | cmdline/aria2.conf only | Prefix used to build the 20-byte BitTorrent peer ID; padded with random bytes if shorter than 20 bytes. |
| [ ] | `--seed-ratio` | `` | float | 1.0 | global + per-download | Keep seeding a completed torrent until this share ratio is reached; 0.0 seeds indefinitely regardless of ratio. |
| [ ] | `--seed-time` | `` | float | *(none)* | global + per-download | Minutes to keep seeding after a torrent completes; specifying 0 disables seeding after completion. |
| [ ] | `--select-file` | `` | str | *(none)* | per-download only | Comma/range list of file indexes to download from a multi-file torrent or Metalink (find indexes with --show-files). |
| [ ] | `--show-files` | `-S` | bool | false | cmdline/aria2.conf only | Print the file listing of a .torrent/.meta4/.metalink file and exit, without downloading. |
| [ ] | `--torrent-file` | `-T` | path | *(none)* | cmdline/aria2.conf only | Path to a .torrent file (optional -- torrent files can also be passed as a bare positional argument). |

### Metalink Options

9 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--follow-metalink` | `` | choice (true/false/mem) | true | global + per-download | Automatically parse and download files described by a .meta4/.metalink; "mem" keeps it in memory instead of writing it to disk. |
| [ ] | `--metalink-base-uri` | `` | str | *(none)* | global + per-download | Base URI used to resolve relative URIs found inside a local Metalink file. |
| [ ] | `--metalink-enable-unique-protocol` | `` | bool | true | global + per-download | When a mirror offers several protocols, use only one of them, honoring --metalink-preferred-protocol. |
| [ ] | `--metalink-file` | `-M` | path | *(none)* | cmdline/aria2.conf only | Path to a .meta4/.metalink file; "-" reads it from stdin. |
| [ ] | `--metalink-language` | `` | str | *(none)* | global + per-download | Preferred language of the file to download, matched against the Metalink document. |
| [ ] | `--metalink-location` | `` | str | *(none)* | global + per-download | Comma-separated list of preferred mirror locations, e.g. jp,us. |
| [ ] | `--metalink-os` | `` | str | *(none)* | global + per-download | Preferred operating system of the file to download, matched against the Metalink document. |
| [ ] | `--metalink-preferred-protocol` | `` | choice (http/https/ftp/none) | none | global + per-download | Preferred protocol among the mirrors listed in the Metalink; "none" disables the preference. |
| [ ] | `--metalink-version` | `` | str | *(none)* | global + per-download | Preferred version of the file to download, matched against the Metalink document. |

### RPC Options

14 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--enable-rpc` | `` | bool | false | cmdline/aria2.conf only | Turn on the JSON-RPC/XML-RPC server. Setting --rpc-secret is strongly recommended alongside this. |
| [ ] | `--pause` | `` | bool | false | per-download only | Start newly added RPC downloads in the paused state. Only effective when --enable-rpc=true. |
| [ ] | `--pause-metadata` | `` | bool | false | global + per-download | Pause the downloads generated from metadata fetches (torrent file, magnet metadata, or metalink). Only effective when --enable-rpc=true. |
| [ ] | `--rpc-allow-origin-all` | `` | bool | false | cmdline/aria2.conf only | Add an Access-Control-Allow-Origin: * header to RPC responses. |
| [ ] | `--rpc-certificate` | `` | path | *(none)* | cmdline/aria2.conf only | Server certificate (PKCS12 or PEM) used for the RPC server when --rpc-secure is enabled. |
| [ ] | `--rpc-listen-all` | `` | bool | false | cmdline/aria2.conf only | Listen for RPC requests on all network interfaces instead of only the local loopback interface. |
| [ ] | `--rpc-listen-port` | `` | int | 6800 | cmdline/aria2.conf only | TCP port the JSON-RPC/XML-RPC server listens on. |
| [ ] | `--rpc-max-request-size` | `` | size | 2M | cmdline/aria2.conf only | Maximum accepted size of a single JSON-RPC/XML-RPC request; larger requests cause the connection to be dropped. |
| [ ] | `--rpc-passwd` | `` | str | *(none)* | cmdline/aria2.conf only | Deprecated RPC password; migrate to --rpc-secret. |
| [ ] | `--rpc-private-key` | `` | path | *(none)* | cmdline/aria2.conf only | Decrypted PEM private key used for the RPC server when --rpc-secure is enabled. |
| [ ] | `--rpc-save-upload-metadata` | `` | bool | true | global + per-download | Save torrent/metalink metadata uploaded via addTorrent/addMetalink to disk so it can be restored by --save-session. |
| [ ] | `--rpc-secret` | `` | str | *(none)* | cmdline/aria2.conf only | Shared secret token that RPC callers must supply (as "token:...") to authorize method calls. |
| [ ] | `--rpc-secure` | `` | bool | false | cmdline/aria2.conf only | Encrypt the RPC transport with SSL/TLS, requiring https/wss clients; needs --rpc-certificate and --rpc-private-key. |
| [ ] | `--rpc-user` | `` | str | *(none)* | cmdline/aria2.conf only | Deprecated RPC username; migrate to --rpc-secret. |

### Logging Options

2 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--console-log-level` | `` | choice (debug/info/notice/warn/error) | notice | cmdline/aria2.conf only | Minimum severity of messages printed to the console. |
| [ ] | `--log-level` | `` | choice (debug/info/notice/warn/error) | debug | global only | Minimum severity of messages written to the log file. |

### Advanced Options

60 option(s).

| | Option | Short | Type | Default | Scope | Description |
|---|---|---|---|---|---|---|
| [ ] | `--allow-overwrite` | `` | bool | false | global + per-download | Restart a download from scratch when its control file is missing, instead of treating it as already complete. |
| [ ] | `--allow-piece-length-change` | `` | bool | false | global + per-download | Allow continuing when a piece length differs from the control file, at the cost of losing some progress; otherwise aria2 aborts. |
| [ ] | `--always-resume` | `` | bool | true | global + per-download | Always try to resume a download; if resuming turns out to be impossible, abort instead of silently restarting from scratch (see --max-resume-failure-tries). |
| [ ] | `--async-dns` | `` | bool | true | global + per-download | Use asynchronous DNS resolution. |
| [ ] | `--async-dns-server` | `` | str | *(none)* | cmdline/aria2.conf only | Comma-separated DNS server addresses to use for async DNS instead of the system resolver configuration. |
| [ ] | `--auto-file-renaming` | `` | bool | true | global + per-download | Append a numeric suffix to the file name to avoid overwriting an existing file. HTTP(S)/FTP downloads only. |
| [ ] | `--auto-save-interval` | `` | int | 60 | cmdline/aria2.conf only | Seconds between automatic saves of a download's control (*.aria2) file; 0 disables periodic saving (a final save still happens on stop). |
| [ ] | `--conditional-get` | `` | bool | false | global + per-download | Only download when the remote file is newer than the local one, using If-Modified-Since. HTTP(S) only; requires --allow-overwrite to replace the local file. |
| [ ] | `--conf-path` | `` | path | $HOME/.aria2/aria2.conf or $XDG_CONFIG_HOME/aria2/aria2.conf | cmdline/aria2.conf only | Path to the aria2 configuration file. |
| [ ] | `--content-disposition-default-utf8` | `` | bool | false | global + per-download | Interpret quoted Content-Disposition filenames as UTF-8 instead of ISO-8859-1. |
| [ ] | `--daemon` | `-D` | bool | false | cmdline/aria2.conf only | Run aria2 as a background daemon: changes to the root directory and redirects stdio to /dev/null. |
| [ ] | `--deferred-input` | `` | bool | false | cmdline/aria2.conf only | Read URIs/options from --input-file lazily as needed instead of all at startup, reducing memory use for very large input files; disabled when --save-session is also used. |
| [ ] | `--disable-ipv6` | `` | bool | false | cmdline/aria2.conf only | Disable IPv6, useful to avoid slow AAAA lookups against a broken DNS setup. |
| [ ] | `--disk-cache` | `` | size | 16M | cmdline/aria2.conf only | Size of the in-memory disk write cache shared across all downloads; 0 disables the cache. |
| [ ] | `--download-result` | `` | choice (default/full/hide) | default | global only | How the download results summary is formatted when aria2 exits. |
| [ ] | `--dscp` | `` | str | *(none)* | cmdline/aria2.conf only | DSCP value to set on outgoing BitTorrent traffic's IP packets, for QoS classification. |
| [ ] | `--enable-color` | `` | bool | true | cmdline/aria2.conf only | Enable colored console output. |
| [ ] | `--enable-mmap` | `` | bool | false | global + per-download | Map downloaded files into memory; requires the file space to already be pre-allocated (see --file-allocation). |
| [ ] | `--event-poll` | `` | choice (epoll/kqueue/port/poll/select) | *(none)* | cmdline/aria2.conf only | Event polling backend to use for I/O multiplexing; which values are available depends on the OS. |
| [ ] | `--file-allocation` | `` | choice (none/prealloc/trunc/falloc) | prealloc | global + per-download | How disk space for a file is allocated before/while writing (none/prealloc/trunc/falloc trade off speed vs. fragmentation). |
| [ ] | `--force-save` | `` | bool | false | global + per-download | Keep saving the download via --save-session even after it completes or is removed; useful to preserve BitTorrent seeding state. |
| [ ] | `--force-sequential` | `-Z` | bool | false | cmdline/aria2.conf only | Download each command-line URI as its own separate sequential session, like a traditional single-URI download tool. |
| [ ] | `--gid` | `` | str | *(none)* | global + per-download | Explicit 16-character hex GID to assign to the download instead of letting aria2 generate one; must be unique. |
| [ ] | `--hash-check-only` | `` | bool | false | global + per-download | Stop right after a hash check (see --check-integrity) instead of continuing to download, regardless of the result. |
| [ ] | `--human-readable` | `` | bool | true | cmdline/aria2.conf only | Print sizes and speeds in human-readable units (e.g. 1.2Ki, 3.4Mi) in console output. |
| [ ] | `--interface` | `` | str | *(none)* | cmdline/aria2.conf only | Network interface, IP address, or host name to bind outgoing sockets to. |
| [ ] | `--keep-unfinished-download-result` | `` | bool | true | global only | Keep unfinished download results in memory even beyond --max-download-result, so every unfinished download can be captured in a session file. |
| [ ] | `--max-download-limit` | `` | size | 0 | global + per-download | Per-download download speed cap in bytes/sec; 0 is unrestricted. |
| [ ] | `--max-download-result` | `` | int | 1000 | global only | Maximum number of completed/error/removed download results kept in memory as a FIFO queue; 0 keeps none. |
| [ ] | `--max-mmap-limit` | `` | size | 9223372036854775807 | global + per-download | Largest total download size for which mmap will be used (see --enable-mmap); above this, mmap is disabled for that download. |
| [ ] | `--max-overall-download-limit` | `` | size | 0 | global only | Overall download speed cap across all downloads, in bytes/sec; 0 is unrestricted. |
| [ ] | `--max-resume-failure-tries` | `` | int | 0 | global + per-download | With --always-resume=false, the number of non-resumable URIs tolerated before aria2 restarts the download from scratch; 0 means every URI must fail resume first. |
| [ ] | `--min-tls-version` | `` | choice (TLSv1.1/TLSv1.2/TLSv1.3) | TLSv1.2 | cmdline/aria2.conf only | Minimum SSL/TLS protocol version aria2 will negotiate. |
| [ ] | `--multiple-interface` | `` | str | *(none)* | cmdline/aria2.conf only | Comma-separated interfaces to bind sockets to, splitting requests across them for link aggregation; ignored if --interface is set. |
| [ ] | `--no-conf` | `` | bool | false | cmdline/aria2.conf only | Skip loading the aria2.conf configuration file. |
| [ ] | `--no-file-allocation-limit` | `` | size | 5M | global + per-download | Skip file allocation for files smaller than this size. |
| [ ] | `--on-bt-download-complete` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a BitTorrent download finishes but before seeding begins (see Event Hook). |
| [ ] | `--on-download-complete` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a download completes successfully (see Event Hook). |
| [ ] | `--on-download-error` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a download aborts due to an error (see Event Hook). |
| [ ] | `--on-download-pause` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a download is paused (see Event Hook). |
| [ ] | `--on-download-start` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a download starts (see Event Hook). |
| [ ] | `--on-download-stop` | `` | path | *(none)* | cmdline/aria2.conf only | Command to run after a download stops for any reason, unless overridden by --on-download-complete/--on-download-error (see Event Hook). |
| [ ] | `--optimize-concurrent-downloads` | `` | str | false | global only | Auto-tune the number of parallel downloads based on observed bandwidth (N = A + B*log10(Mbps)); accepts true/false or "A:B" coefficients, bounded by --max-concurrent-downloads. |
| [ ] | `--parameterized-uri` | `-P` | bool | false | global + per-download | Enable brace ({a,b,c}) and numeric-sequence ([000-100]) URI expansion syntax. |
| [ ] | `--piece-length` | `` | size | 1M | global + per-download | Split boundary used for HTTP/FTP downloads; ignored for BitTorrent and for Metalink files that already provide piece hashes. |
| [ ] | `--quiet` | `-q` | bool | false | cmdline/aria2.conf only | Suppress all console output. |
| [ ] | `--realtime-chunk-checksum` | `` | bool | true | global + per-download | Validate chunk checksums on the fly while downloading, when the source (e.g. Metalink) provides them. |
| [ ] | `--remove-control-file` | `` | bool | false | global + per-download | Delete the .aria2 control file before starting, forcing a fresh download; combine with --allow-overwrite=true to always restart from scratch. |
| [ ] | `--rlimit-nofile` | `` | int | *(none)* | cmdline/aria2.conf only | Raise the soft limit on open file descriptors (POSIX systems that support the rlimit API only; can never exceed the hard limit). |
| [ ] | `--save-not-found` | `` | bool | true | cmdline/aria2.conf only | Keep saving the download via --save-session even if the remote file was never found on the server. |
| [ ] | `--save-session` | `` | path | *(none)* | global only | File to write unfinished/errored downloads to on exit, for resuming later via --input-file; append .gz to gzip the output. |
| [ ] | `--save-session-interval` | `` | int | 0 | cmdline/aria2.conf only | Seconds between periodic --save-session writes; 0 saves only when aria2 exits. |
| [ ] | `--show-console-readout` | `` | bool | true | cmdline/aria2.conf only | Show the live progress readout in the console. |
| [ ] | `--socket-recv-buffer-size` | `` | size | 0 | cmdline/aria2.conf only | Maximum socket receive buffer size (sets SO_RCVBUF); 0 leaves the OS default untouched. |
| [ ] | `--stderr` | `` | bool | false | cmdline/aria2.conf only | Redirect console output that would normally go to stdout to stderr instead. |
| [ ] | `--stop` | `` | int | 0 | cmdline/aria2.conf only | Shut aria2 down automatically after this many seconds; 0 disables the timer. |
| [ ] | `--stop-with-process` | `` | str | *(none)* | cmdline/aria2.conf only | Shut aria2 down automatically once the given PID is no longer running; useful when aria2 is a child of another process. |
| [ ] | `--summary-interval` | `` | int | 60 | cmdline/aria2.conf only | Seconds between download progress summary printouts; 0 suppresses them. |
| [ ] | `--truncate-console-readout` | `` | bool | true | cmdline/aria2.conf only | Truncate the console progress readout so it fits on a single line. |
| [ ] | `--version` | `-v` | bool | *(none)* | cmdline/aria2.conf only | Print the version number, copyright, and build configuration, then exit. |

---

## RPC Methods

36 method(s).

| | Method | snake_case | Params | Returns | Description |
|---|---|---|---|---|---|
| [ ] | `aria2.addUri` | `add_uri` | secret: str (optional, RPC token); uris: list[str]; options: dict (optional); position: int (optional) | GID (str) of the newly registered download. | Adds a new download from one or more URIs (HTTP/FTP/SFTP/BitTorrent) pointing to the same resource. |
| [ ] | `aria2.addTorrent` | `add_torrent` | secret: str (optional); torrent: str (base64-encoded .torrent contents); uris: list[str] (optional, web-seed URIs); options: dict (optional); position: int (optional) | GID (str) of the newly registered download. | Adds a BitTorrent download by uploading the contents of a .torrent file. |
| [ ] | `aria2.addMetalink` | `add_metalink` | secret: str (optional); metalink: str (base64-encoded .metalink contents); options: dict (optional); position: int (optional) | list[str] of GIDs for the newly registered downloads. | Adds one or more downloads by uploading the contents of a .metalink file. |
| [ ] | `aria2.remove` | `remove` | secret: str (optional); gid: str | GID (str) of the removed download. | Stops (if active) and removes the download denoted by gid; its status becomes removed. |
| [ ] | `aria2.forceRemove` | `force_remove` | secret: str (optional); gid: str | GID (str) of the removed download. | Like aria2.remove but skips slow cleanup actions such as unregistering from BitTorrent trackers. |
| [ ] | `aria2.pause` | `pause` | secret: str (optional); gid: str | GID (str) of the paused download. | Pauses the download denoted by gid and moves it to the front of the waiting queue. |
| [ ] | `aria2.pauseAll` | `pause_all` | secret: str (optional) | "OK" | Pauses every active and waiting download, equivalent to calling aria2.pause on each. |
| [ ] | `aria2.forcePause` | `force_pause` | secret: str (optional); gid: str | GID (str) of the paused download. | Like aria2.pause but skips slow cleanup actions such as unregistering from BitTorrent trackers. |
| [ ] | `aria2.forcePauseAll` | `force_pause_all` | secret: str (optional) | "OK" | Force-pauses every active and waiting download. |
| [ ] | `aria2.unpause` | `unpause` | secret: str (optional); gid: str | GID (str) of the unpaused download. | Changes a paused download's status to waiting so it becomes eligible to restart. |
| [ ] | `aria2.unpauseAll` | `unpause_all` | secret: str (optional) | "OK" | Unpauses every paused download. |
| [ ] | `aria2.tellStatus` | `tell_status` | secret: str (optional); gid: str; keys: list[str] (optional) | struct describing the download's progress; see STATUS_KEYS. | Returns the progress/status of the download denoted by gid, optionally limited to specific keys. |
| [ ] | `aria2.getUris` | `get_uris` | secret: str (optional); gid: str | list[dict] of {uri: str, status: 'used'|'waiting'}. | Returns the URIs used in the download denoted by gid. |
| [ ] | `aria2.getFiles` | `get_files` | secret: str (optional); gid: str | list[dict] of file structs (index, path, length, completedLength, selected, uris). | Returns the file list of the download denoted by gid. |
| [ ] | `aria2.getPeers` | `get_peers` | secret: str (optional); gid: str | list[dict] of peer structs (peerId, ip, port, bitfield, amChoking, peerChoking, downloadSpeed, uploadSpeed, seeder). | Returns the list of peers for a BitTorrent download denoted by gid. |
| [ ] | `aria2.getServers` | `get_servers` | secret: str (optional); gid: str | list[dict] of {index, servers: [{uri, currentUri, downloadSpeed}]}. | Returns the HTTP(S)/FTP/SFTP servers currently connected for the download denoted by gid. |
| [ ] | `aria2.tellActive` | `tell_active` | secret: str (optional); keys: list[str] (optional) | list[dict] of status structs, same shape as aria2.tellStatus. | Returns the list of currently active downloads. |
| [ ] | `aria2.tellWaiting` | `tell_waiting` | secret: str (optional); offset: int; num: int; keys: list[str] (optional) | list[dict] of status structs, same shape as aria2.tellStatus. | Returns downloads in the waiting queue (including paused ones) in the range [offset, offset+num); negative offset counts from the end. |
| [ ] | `aria2.tellStopped` | `tell_stopped` | secret: str (optional); offset: int; num: int; keys: list[str] (optional) | list[dict] of status structs, same shape as aria2.tellStatus. | Returns stopped downloads (complete/error/removed) in the range [offset, offset+num); negative offset counts from the end. |
| [ ] | `aria2.changePosition` | `change_position` | secret: str (optional); gid: str; pos: int; how: str ('POS_SET'|'POS_CUR'|'POS_END') | int, the resulting position in the queue. | Moves the download denoted by gid to a new position in the waiting queue. |
| [ ] | `aria2.changeUri` | `change_uri` | secret: str (optional); gid: str; fileIndex: int (1-based); delUris: list[str]; addUris: list[str]; position: int (optional) | list[int, int]: number of URIs removed, number of URIs added. | Removes and/or appends URIs for a specific file within the download denoted by gid. |
| [ ] | `aria2.getOption` | `get_option` | secret: str (optional); gid: str | dict mapping option name to string value. | Returns the options currently in effect for the download denoted by gid. |
| [ ] | `aria2.changeOption` | `change_option` | secret: str (optional); gid: str; options: dict | "OK" | Dynamically changes options of the download denoted by gid; changing most options restarts the download internally. |
| [ ] | `aria2.getGlobalOption` | `get_global_option` | secret: str (optional) | dict mapping option name to string value. | Returns the global options used as the template for newly added downloads. |
| [ ] | `aria2.changeGlobalOption` | `change_global_option` | secret: str (optional); options: dict | "OK" | Dynamically changes global aria2 options; only a subset of options is accepted (see OPTION_CATALOG scope='global_only'/'global_and_download'). |
| [ ] | `aria2.getGlobalStat` | `get_global_stat` | secret: str (optional) | dict with downloadSpeed, uploadSpeed, numActive, numWaiting, numStopped, numStoppedTotal. | Returns overall download/upload speed and counts of active/waiting/stopped downloads. |
| [ ] | `aria2.purgeDownloadResult` | `purge_download_result` | secret: str (optional) | "OK" | Purges all completed/error/removed download results from memory to free up space. |
| [ ] | `aria2.removeDownloadResult` | `remove_download_result` | secret: str (optional); gid: str | "OK" | Removes a single completed/error/removed download result denoted by gid from memory. |
| [ ] | `aria2.getVersion` | `get_version` | secret: str (optional) | dict with version (str) and enabledFeatures (list[str]). | Returns the aria2 version number and the list of compiled-in features. |
| [ ] | `aria2.getSessionInfo` | `get_session_info` | secret: str (optional) | dict with sessionId (str). | Returns information about the current aria2 session, including a session ID generated at each launch. |
| [ ] | `aria2.shutdown` | `shutdown` | secret: str (optional) | "OK" | Gracefully shuts down aria2. |
| [ ] | `aria2.forceShutdown` | `force_shutdown` | secret: str (optional) | "OK" | Shuts down aria2 immediately, skipping slow cleanup actions such as unregistering from BitTorrent trackers. |
| [ ] | `aria2.saveSession` | `save_session` | secret: str (optional) | "OK" | Saves the current session to the file specified by the --save-session option. |
| [ ] | `system.multicall` | `multicall` | methods: list[dict] of {methodName: str, params: list} | list of per-call results (each a 1-item list on success, or a fault struct on failure). | Encapsulates multiple RPC method calls in a single request/response round-trip. |
| [ ] | `system.listMethods` | `list_methods` | *(none)* | list[str] of all available RPC method names. | Returns every RPC method aria2 implements. Does not require the secret token. |
| [ ] | `system.listNotifications` | `list_notifications` | *(none)* | list[str] of all available WebSocket notification names. | Returns every notification event aria2 can emit over the WebSocket JSON-RPC transport. Does not require the secret token. |

---

## WebSocket Notifications

6 notification(s).

| | Event | Description |
|---|---|---|
| [ ] | `aria2.onDownloadStart` | Sent when a download starts. Event payload: {gid: str}. |
| [ ] | `aria2.onDownloadPause` | Sent when a download is paused. Event payload: {gid: str}. |
| [ ] | `aria2.onDownloadStop` | Sent when a download is stopped by the user. Event payload: {gid: str}. |
| [ ] | `aria2.onDownloadComplete` | Sent when a download completes. For BitTorrent downloads this fires after seeding is also finished. Event payload: {gid: str}. |
| [ ] | `aria2.onDownloadError` | Sent when a download stops because of an error. Event payload: {gid: str}. |
| [ ] | `aria2.onBtDownloadComplete` | Sent when a torrent's file data finishes downloading but seeding is still in progress. Event payload: {gid: str}. |

---

## Exit Status Codes

33 code(s).

| | Code | Meaning |
|---|---|---|
| [ ] | `0` | All downloads completed successfully. |
| [ ] | `1` | An unknown error occurred. |
| [ ] | `2` | A timeout occurred. |
| [ ] | `3` | A resource (remote file) was not found. |
| [ ] | `4` | aria2 saw the configured number of "resource not found" errors (see --max-file-not-found). |
| [ ] | `5` | A download was aborted because its speed was too slow (see --lowest-speed-limit). |
| [ ] | `6` | A network problem occurred. |
| [ ] | `7` | There were unfinished downloads left in the queue when aria2 exited (Ctrl-C / TERM / INT) after all finished downloads succeeded. |
| [ ] | `8` | The remote server did not support resume when resuming was required to complete the download. |
| [ ] | `9` | There was not enough disk space available. |
| [ ] | `10` | The piece length differed from the one recorded in the .aria2 control file (see --allow-piece-length-change). |
| [ ] | `11` | aria2 was already downloading the same file. |
| [ ] | `12` | aria2 was already downloading a torrent with the same info hash. |
| [ ] | `13` | The file already existed (see --allow-overwrite). |
| [ ] | `14` | Renaming the file failed (see --auto-file-renaming). |
| [ ] | `15` | aria2 could not open an existing file. |
| [ ] | `16` | aria2 could not create a new file, or truncate an existing one. |
| [ ] | `17` | A file I/O error occurred. |
| [ ] | `18` | aria2 could not create a directory. |
| [ ] | `19` | DNS name resolution failed. |
| [ ] | `20` | aria2 could not parse a Metalink document. |
| [ ] | `21` | An FTP command failed. |
| [ ] | `22` | The HTTP response header was bad or unexpected. |
| [ ] | `23` | Too many redirects occurred. |
| [ ] | `24` | HTTP authorization failed. |
| [ ] | `25` | aria2 could not parse a bencoded file (usually a .torrent file). |
| [ ] | `26` | The .torrent file was corrupted, or missing information aria2 needed. |
| [ ] | `27` | The Magnet URI was malformed. |
| [ ] | `28` | A bad/unrecognized option was given, or an option was given an unexpected argument. |
| [ ] | `29` | The remote server could not handle the request due to temporary overload or maintenance. |
| [ ] | `30` | aria2 could not parse the JSON-RPC request. |
| [ ] | `31` | Reserved; not used. |
| [ ] | `32` | Checksum validation failed. |

---

## `aria2.tellStatus` Response Keys

37 key(s). Dotted names denote fields nested inside a struct (e.g. `bittorrent.info.name`).

| | Key | Description |
|---|---|---|
| [ ] | `gid` | GID (hex string) identifying the download. |
| [ ] | `status` | Download state: active, waiting, paused, error, complete, or removed. |
| [ ] | `totalLength` | Total length of the download in bytes. |
| [ ] | `completedLength` | Completed length of the download in bytes. |
| [ ] | `uploadLength` | Uploaded length of the download in bytes. |
| [ ] | `bitfield` | Hex string of piece-completion bits; highest bit is piece index 0. Absent before the download starts. |
| [ ] | `downloadSpeed` | Current download speed in bytes/sec. |
| [ ] | `uploadSpeed` | Current upload speed in bytes/sec. |
| [ ] | `infoHash` | BitTorrent info hash. BitTorrent downloads only. |
| [ ] | `numSeeders` | Number of seeders aria2 is connected to. BitTorrent downloads only. |
| [ ] | `seeder` | true if the local endpoint is seeding. BitTorrent downloads only. |
| [ ] | `pieceLength` | Piece length in bytes. |
| [ ] | `numPieces` | Total number of pieces. |
| [ ] | `connections` | Number of peers/servers aria2 is currently connected to. |
| [ ] | `errorCode` | Exit-status code of the last error for this download, if any; see EXIT_STATUS_CODES. Only present for stopped/completed downloads. |
| [ ] | `errorMessage` | Human-readable message associated with errorCode. |
| [ ] | `followedBy` | GIDs of downloads generated as a result of this one (e.g. files described by a downloaded Metalink). |
| [ ] | `following` | Reverse link of followedBy: the GID of the download that generated this one. |
| [ ] | `belongsTo` | GID of the parent download, if this download is part of another (e.g. a .torrent file downloaded as part of a Metalink). |
| [ ] | `dir` | Directory the files are saved to. |
| [ ] | `files` | List of file structs for this download; see the files.* keys below. |
| [ ] | `files.index` | 1-based index of the file, in the order files appear in a multi-file torrent. |
| [ ] | `files.path` | Path of the file on disk. |
| [ ] | `files.length` | Size of the file in bytes. |
| [ ] | `files.completedLength` | Completed length of the file in bytes, counting only fully completed pieces. |
| [ ] | `files.selected` | true if the file is selected for download (see --select-file); always true outside multi-file torrents. |
| [ ] | `files.uris` | List of URI structs used for this file; see the files.uris.* keys below. |
| [ ] | `files.uris.uri` | The URI. |
| [ ] | `files.uris.status` | 'used' if the URI is currently in use, 'waiting' if it is still queued. |
| [ ] | `bittorrent` | Struct with metadata parsed from the .torrent file. BitTorrent downloads only; see the bittorrent.* keys below. |
| [ ] | `bittorrent.announceList` | List of lists of tracker announce URIs (tiers). |
| [ ] | `bittorrent.comment` | Torrent comment field (comment.utf-8 is used when available). |
| [ ] | `bittorrent.creationDate` | Torrent creation time, as seconds since the epoch. |
| [ ] | `bittorrent.mode` | Torrent file mode: 'single' or 'multi'. |
| [ ] | `bittorrent.info.name` | Value of the 'name' key in the torrent's info dictionary (name.utf-8 is used when available). |
| [ ] | `verifiedLength` | Number of bytes verified so far. Present only while a hash check is in progress. |
| [ ] | `verifyIntegrityPending` | true if the download is queued and waiting for a hash check. Present only in that state. |
