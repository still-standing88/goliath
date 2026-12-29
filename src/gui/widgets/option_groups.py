"""Named, human-meaningful grouping of aria2's ~197 catalog options.

Replaces the old numeric "(1/4)" page chunking: every option is placed in an
explicit *domain* (a tab / top-level tree node, e.g. "HTTP") and a named
*group* inside it (e.g. "Authentication"), so users navigate by meaning
instead of by page number. Groups are kept small (<=10 controls) by hand.

One table serves every consumer -- the Settings dialog (global scopes), the
Add Download dialog and the details pane's Options tab (download scopes) --
by filtering the same placement map through the requested catalog scopes and
dropping whatever ends up empty. Options the table doesn't mention are never
lost: they fall back to their catalog category's domain under "Other".
"""

from __future__ import annotations

from core.aria2 import options as aria2_options

GLOBAL_SCOPES = ("global_only", "global_and_download")
DOWNLOAD_SCOPES = ("download_only", "global_and_download")

# Domain keys in display order. Translated in _titles() below.
DOMAIN_ORDER = [
    "basic", "connections", "http", "ftp_sftp", "bittorrent",
    "metalink", "advanced", "logging_rpc",
]

# Group keys per domain, in display order.
GROUP_ORDER = {
    "basic": ["essentials"],
    "connections": ["splitting", "timeouts", "proxy", "transfer_other"],
    "http": ["http_auth", "http_proxy", "http_headers"],
    "ftp_sftp": ["ftp_login", "ftp_proxy", "sftp"],
    "bittorrent": ["bt_files", "bt_peers", "bt_trackers", "bt_crypto", "bt_seeding", "bt_metadata"],
    "metalink": ["metalink_all"],
    "advanced": ["speed_limits", "files", "disk", "integrity", "session"],
    "logging_rpc": ["logging_rpc_all"],
}

# option name -> (domain key, group key)
OPTION_PLACEMENT = {
    # -- basic ---------------------------------------------------------------
    "dir": ("basic", "essentials"),
    "out": ("basic", "essentials"),
    "continue": ("basic", "essentials"),
    "check-integrity": ("basic", "essentials"),
    "checksum": ("basic", "essentials"),
    "max-concurrent-downloads": ("basic", "essentials"),
    "pause": ("basic", "essentials"),
    "dry-run": ("basic", "essentials"),

    # -- connections (http_ftp_sftp) ------------------------------------------
    "max-connection-per-server": ("connections", "splitting"),
    "split": ("connections", "splitting"),
    "min-split-size": ("connections", "splitting"),
    "stream-piece-selector": ("connections", "splitting"),
    "uri-selector": ("connections", "splitting"),
    "reuse-uri": ("connections", "splitting"),

    "connect-timeout": ("connections", "timeouts"),
    "timeout": ("connections", "timeouts"),
    "retry-wait": ("connections", "timeouts"),
    "max-tries": ("connections", "timeouts"),
    "max-file-not-found": ("connections", "timeouts"),
    "lowest-speed-limit": ("connections", "timeouts"),

    "all-proxy": ("connections", "proxy"),
    "all-proxy-user": ("connections", "proxy"),
    "all-proxy-passwd": ("connections", "proxy"),
    "no-proxy": ("connections", "proxy"),
    "proxy-method": ("connections", "proxy"),

    "remote-time": ("connections", "transfer_other"),
    "no-netrc": ("connections", "transfer_other"),
    "server-stat-of": ("connections", "transfer_other"),

    # -- http -----------------------------------------------------------------
    "http-user": ("http", "http_auth"),
    "http-passwd": ("http", "http_auth"),
    "http-auth-challenge": ("http", "http_auth"),

    "http-proxy": ("http", "http_proxy"),
    "http-proxy-user": ("http", "http_proxy"),
    "http-proxy-passwd": ("http", "http_proxy"),
    "https-proxy": ("http", "http_proxy"),
    "https-proxy-user": ("http", "http_proxy"),
    "https-proxy-passwd": ("http", "http_proxy"),

    "header": ("http", "http_headers"),
    "user-agent": ("http", "http_headers"),
    "referer": ("http", "http_headers"),
    "use-head": ("http", "http_headers"),
    "http-accept-gzip": ("http", "http_headers"),
    "http-no-cache": ("http", "http_headers"),
    "enable-http-keep-alive": ("http", "http_headers"),
    "enable-http-pipelining": ("http", "http_headers"),

    # -- ftp / sftp / cookies -------------------------------------------------
    "ftp-user": ("ftp_sftp", "ftp_login"),
    "ftp-passwd": ("ftp_sftp", "ftp_login"),
    "ftp-type": ("ftp_sftp", "ftp_login"),
    "ftp-pasv": ("ftp_sftp", "ftp_login"),
    "ftp-reuse-connection": ("ftp_sftp", "ftp_login"),

    "ftp-proxy": ("ftp_sftp", "ftp_proxy"),
    "ftp-proxy-user": ("ftp_sftp", "ftp_proxy"),
    "ftp-proxy-passwd": ("ftp_sftp", "ftp_proxy"),

    "ssh-host-key-md": ("ftp_sftp", "sftp"),

    # -- bittorrent ------------------------------------------------------------
    "select-file": ("bittorrent", "bt_files"),
    "index-out": ("bittorrent", "bt_files"),
    "bt-remove-unselected-file": ("bittorrent", "bt_files"),
    "bt-prioritize-piece": ("bittorrent", "bt_files"),
    "follow-torrent": ("bittorrent", "bt_files"),

    "bt-max-peers": ("bittorrent", "bt_peers"),
    "bt-max-open-files": ("bittorrent", "bt_peers"),
    "enable-peer-exchange": ("bittorrent", "bt_peers"),
    "bt-enable-lpd": ("bittorrent", "bt_peers"),
    "bt-external-ip": ("bittorrent", "bt_peers"),
    "bt-request-peer-speed-limit": ("bittorrent", "bt_peers"),

    "bt-tracker": ("bittorrent", "bt_trackers"),
    "bt-exclude-tracker": ("bittorrent", "bt_trackers"),
    "bt-tracker-interval": ("bittorrent", "bt_trackers"),
    "bt-tracker-timeout": ("bittorrent", "bt_trackers"),
    "bt-tracker-connect-timeout": ("bittorrent", "bt_trackers"),

    "bt-force-encryption": ("bittorrent", "bt_crypto"),
    "bt-require-crypto": ("bittorrent", "bt_crypto"),
    "bt-min-crypto-level": ("bittorrent", "bt_crypto"),

    "seed-ratio": ("bittorrent", "bt_seeding"),
    "seed-time": ("bittorrent", "bt_seeding"),
    "max-upload-limit": ("bittorrent", "bt_seeding"),
    "max-overall-upload-limit": ("bittorrent", "bt_seeding"),
    "bt-seed-unverified": ("bittorrent", "bt_seeding"),
    "bt-hash-check-seed": ("bittorrent", "bt_seeding"),
    "bt-stop-timeout": ("bittorrent", "bt_seeding"),

    "bt-save-metadata": ("bittorrent", "bt_metadata"),
    "bt-load-saved-metadata": ("bittorrent", "bt_metadata"),
    "bt-metadata-only": ("bittorrent", "bt_metadata"),
    "bt-enable-hook-after-hash-check": ("bittorrent", "bt_metadata"),
    "pause-metadata": ("bittorrent", "bt_metadata"),

    # -- metalink --------------------------------------------------------------
    "follow-metalink": ("metalink", "metalink_all"),
    "metalink-base-uri": ("metalink", "metalink_all"),
    "metalink-language": ("metalink", "metalink_all"),
    "metalink-location": ("metalink", "metalink_all"),
    "metalink-os": ("metalink", "metalink_all"),
    "metalink-version": ("metalink", "metalink_all"),
    "metalink-preferred-protocol": ("metalink", "metalink_all"),
    "metalink-enable-unique-protocol": ("metalink", "metalink_all"),

    # -- advanced ---------------------------------------------------------------
    "max-download-limit": ("advanced", "speed_limits"),
    "max-overall-download-limit": ("advanced", "speed_limits"),
    "optimize-concurrent-downloads": ("advanced", "speed_limits"),

    "allow-overwrite": ("advanced", "files"),
    "auto-file-renaming": ("advanced", "files"),
    "always-resume": ("advanced", "files"),
    "remove-control-file": ("advanced", "files"),
    "content-disposition-default-utf8": ("advanced", "files"),
    "parameterized-uri": ("advanced", "files"),

    "file-allocation": ("advanced", "disk"),
    "no-file-allocation-limit": ("advanced", "disk"),
    "enable-mmap": ("advanced", "disk"),
    "max-mmap-limit": ("advanced", "disk"),
    "piece-length": ("advanced", "disk"),
    "allow-piece-length-change": ("advanced", "disk"),

    "hash-check-only": ("advanced", "integrity"),
    "realtime-chunk-checksum": ("advanced", "integrity"),
    "max-resume-failure-tries": ("advanced", "integrity"),
    "conditional-get": ("advanced", "integrity"),
    "async-dns": ("advanced", "integrity"),

    "save-session": ("advanced", "session"),
    "force-save": ("advanced", "session"),
    "download-result": ("advanced", "session"),
    "max-download-result": ("advanced", "session"),
    "keep-unfinished-download-result": ("advanced", "session"),
    "gid": ("advanced", "session"),

    # -- logging / rpc ----------------------------------------------------------
    "log": ("logging_rpc", "logging_rpc_all"),
    "log-level": ("logging_rpc", "logging_rpc_all"),
    "save-cookies": ("logging_rpc", "logging_rpc_all"),
    "rpc-save-upload-metadata": ("logging_rpc", "logging_rpc_all"),
}

# Catalog category -> domain, used only for options missing from the table
# above (e.g. if a future catalog regeneration adds new options).
CATEGORY_FALLBACK_DOMAIN = {
    "basic": "basic",
    "http_ftp_sftp": "connections",
    "http": "http",
    "ftp": "ftp_sftp",
    "sftp": "ftp_sftp",
    "cookie": "logging_rpc",
    "bittorrent": "bittorrent",
    "metalink": "metalink",
    "advanced": "advanced",
    "logging": "logging_rpc",
    "rpc": "logging_rpc",
}

OTHER_GROUP = "other"


def _domain_titles():
    return {
        "basic": _("Basic"),
        "connections": _("Connections"),
        "http": _("HTTP"),
        "ftp_sftp": _("FTP / SFTP"),
        "bittorrent": _("BitTorrent"),
        "metalink": _("Metalink"),
        "advanced": _("Advanced"),
        "logging_rpc": _("Logging & RPC"),
    }


def _group_titles():
    return {
        "essentials": _("Essentials"),
        "splitting": _("Connections & Splitting"),
        "timeouts": _("Timeouts & Retries"),
        "proxy": _("Proxy"),
        "transfer_other": _("Other Transfer Options"),
        "http_auth": _("Authentication"),
        "http_proxy": _("HTTP Proxy"),
        "http_headers": _("Headers & Requests"),
        "ftp_login": _("FTP Login"),
        "ftp_proxy": _("FTP Proxy"),
        "sftp": _("SFTP"),
        "bt_files": _("File Selection"),
        "bt_peers": _("Peers & Discovery"),
        "bt_trackers": _("Trackers"),
        "bt_crypto": _("Encryption"),
        "bt_seeding": _("Seeding & Upload"),
        "bt_metadata": _("Metadata"),
        "metalink_all": _("Metalink Preferences"),
        "speed_limits": _("Speed Limits"),
        "files": _("Files & Overwriting"),
        "disk": _("Disk & Allocation"),
        "integrity": _("Integrity & Resume"),
        "session": _("Session & Results"),
        "logging_rpc_all": _("Logging & RPC"),
        OTHER_GROUP: _("Other"),
    }


def build_domains(scopes, catalog=None, exclude=(), exclude_domains=()):
    """Group catalog options for the given scopes.

    Returns ``[(domain_title, [(group_title, [entry, ...]), ...]), ...]`` with
    empty groups and domains removed, ordered by DOMAIN_ORDER/GROUP_ORDER.
    ``exclude`` drops option names that the caller already edits with a
    dedicated control, so the same option never appears twice in one dialog.
    ``exclude_domains`` drops whole domain keys that cannot apply to the
    download at hand (e.g. BitTorrent options for a plain HTTP download).
    """
    catalog = catalog if catalog is not None else aria2_options.get_catalog()
    scopes = set(scopes)
    exclude = set(exclude)
    exclude_domains = set(exclude_domains)
    buckets: dict[str, dict[str, list]] = {}

    for entry in catalog:
        if entry["scope"] not in scopes or entry["name"] in exclude:
            continue
        placement = OPTION_PLACEMENT.get(entry["name"])
        if placement is None:
            domain = CATEGORY_FALLBACK_DOMAIN.get(entry["category"], "advanced")
            group = OTHER_GROUP
        else:
            domain, group = placement
        if domain in exclude_domains:
            continue
        buckets.setdefault(domain, {}).setdefault(group, []).append(entry)

    domain_titles = _domain_titles()
    group_titles = _group_titles()
    result = []
    for domain in DOMAIN_ORDER:
        groups = buckets.get(domain)
        if not groups:
            continue
        ordered = []
        for group in [*GROUP_ORDER.get(domain, []), OTHER_GROUP]:
            entries = groups.get(group)
            if entries:
                ordered.append((group_titles.get(group, group), entries))
        if ordered:
            result.append((domain_titles.get(domain, domain), ordered))
    return result


def global_domains(catalog=None):
    """Domains for the Settings dialog (globally settable options)."""
    return build_domains(GLOBAL_SCOPES, catalog)


def download_domains(catalog=None, exclude=(), exclude_domains=()):
    """Domains for the Add Download dialog / Properties dialog Options tab."""
    return build_domains(DOWNLOAD_SCOPES, catalog, exclude=exclude,
                         exclude_domains=exclude_domains)


# Domains that only make sense for one kind of download. Anything not listed
# applies to every download type.
PROTOCOL_DOMAINS = {
    "http": ("http", "ftp_sftp"),
    "torrent": ("bittorrent",),
    "metalink": ("metalink",),
}


def irrelevant_domains(kind):
    """Domain keys to hide for a download of ``kind`` ("http"/"torrent"/
    "metalink"); ``None`` keeps everything (type not known yet).

    A metalink can list BitTorrent mirrors and a torrent still transfers over
    HTTP/FTP when web seeds are present, so only the domains for *other*
    protocols are dropped -- BitTorrent options stay visible for metalinks.
    """
    if kind is None:
        return ()
    keep = set(PROTOCOL_DOMAINS.get(kind, ()))
    if kind == "metalink":
        keep.update(PROTOCOL_DOMAINS["http"])
        keep.update(PROTOCOL_DOMAINS["torrent"])
    elif kind == "torrent":
        keep.update(PROTOCOL_DOMAINS["http"])
    every = {d for domains in PROTOCOL_DOMAINS.values() for d in domains}
    return tuple(sorted(every - keep))
