#!/usr/bin/env python3
# admin finder

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import os
import random
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

VER = "2.1"
BY = "s4n"
HERE = os.path.dirname(os.path.abspath(__file__))
WLDIR = os.path.join(HERE, "wordlists")
SHOTDIR = os.path.join(HERE, "shots")
STATE = os.path.join(HERE, ".s4n_state.json")
LOCK = threading.RLock()

if os.name == "nt":
    os.system("")


class C:
    R = "\033[91m"
    G = "\033[92m"
    Y = "\033[93m"
    B = "\033[94m"
    M = "\033[95m"
    CY = "\033[96m"
    D = "\033[90m"
    W = "\033[97m"
    X = "\033[0m"


UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
]

TECH = [
    ("wordpress", ("wp-content/", "wp-login", "wp-includes")),
    ("joomla", ("/media/system/js/", "joomla!")),
    ("drupal", ("drupal.settings", "sites/default/files")),
    ("phpmyadmin", ("pmahomme", "phpmyadmin", "pma_username")),
    ("adminer", ("adminer.css", "adminer.php")),
    ("jenkins", ("jenkins", "hudson/", "hudson-")),
    ("grafana", ("grafana",)),
    ("kibana", ("kibana",)),
    ("elasticsearch", ("you know, for search",)),
    ("tomcat", ("apache tomcat", "tomcat/")),
    ("jboss", ("jboss", "wildfly")),
    ("portainer", ("portainer",)),
    ("rancher", ("rancher",)),
    ("kubernetes", ("kubernetes dashboard",)),
    ("sonarqube", ("sonarqube",)),
    ("nexus", ("nexus repository", "sonatype")),
    ("artifactory", ("artifactory", "jfrog")),
    ("zabbix", ("zabbix",)),
    ("nagios", ("nagios",)),
    ("icinga", ("icinga",)),
    ("prometheus", ("prometheus",)),
    ("alertmanager", ("alertmanager",)),
    ("vault", ("hashicorp vault",)),
    ("consul", ("consul",)),
    ("rabbitmq", ("rabbitmq", "management plugin")),
    ("minio", ("minio",)),
    ("gitlab", ("gitlab",)),
    ("gitea", ("gitea",)),
    ("bitbucket", ("bitbucket",)),
    ("keycloak", ("keycloak",)),
    ("airflow", ("airflow",)),
    ("superset", ("superset",)),
    ("metabase", ("metabase",)),
    ("webmin", ("webmin",)),
    ("cockpit", ("cockpit",)),
    ("cpanel", ("cpanel",)),
    ("plesk", ("plesk",)),
    ("spring", ("whitelabel error page",)),
    ("swagger", ("swagger-ui", "swagger ui")),
]

LINKWORDS = ("admin", "manage", "panel", "dash", "login", "signin", "console",
             "config", "setup", "auth", "system", "cpanel", "user", "portal", "staff")
CRAWL_RE = re.compile(r"""href=["']([^"'#\s>]+)""", re.I)


def say(msg):
    with LOCK:
        print(msg, flush=True)


def banner():
    say(f"""
{C.CY}  ──────────────────────────────────────────────
   admin finder  v{VER}              {C.D}by {BY}{C.CY}
   subs + paths + passive + soft404 killer
  ──────────────────────────────────────────────{C.X}
""")


def hln(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def tick(opt):
    with LOCK:
        opt.done += 1
        if opt.total and opt.done % 50 == 0:
            say(f"{C.D}   .. {opt.done}/{opt.total}{C.X}")


def title_of(body):
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:60] if m else ""


def body_sig(body):
    b = re.sub(r"\d+", "0", body)
    b = re.sub(r"\s+", " ", b).strip().lower()
    return hashlib.md5(b.encode("utf-8", "ignore")).hexdigest()


def fetch(url, opt, timeout=None):
    timeout = timeout or opt.timeout
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    proxy_map = {"http": opt.proxy, "https": opt.proxy} if opt.proxy else {}
    handlers = [
        urllib.request.HTTPSHandler(context=ctx),
        urllib.request.ProxyHandler(proxy_map),
    ]
    if not opt.follow:
        class NoRedir(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        handlers.append(NoRedir())
    opener = urllib.request.build_opener(*handlers)
    hdrs = {
        "User-Agent": random.choice(UAS),
        "Accept": "text/html,application/json,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "close",
    }
    if opt.cookie:
        hdrs["Cookie"] = opt.cookie
    hdrs.update(opt.headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        r = opener.open(req, timeout=timeout)
        return r.getcode(), {k.lower(): v for k, v in r.headers.items()}, \
            r.read(16384).decode("utf-8", "ignore"), r.geturl()
    except urllib.error.HTTPError as e:
        try:
            body = e.read(16384).decode("utf-8", "ignore")
        except Exception:
            body = ""
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body, url
    except Exception:
        return None, {}, "", url


def build_rec(url, st, h, body, final, ms):
    title = title_of(body)
    login = bool(re.search(r"""<input[^>]+type\s*=\s*["']?password""", body, re.I))
    blob = (title + " " + body[:4000] + " " + h.get("server", "")).lower()
    tech = [n for n, needles in TECH if any(x in blob for x in needles)]
    try:
        ln = int(h.get("content-length", ""))
    except Exception:
        ln = len(body)
    parts = urllib.parse.urlsplit(url)
    return {
        "url": url,
        "base": f"{parts.scheme}://{parts.netloc}",
        "status": st,
        "ms": ms,
        "len": ln,
        "title": title,
        "login": login,
        "tech": tech,
        "server": (h.get("server", "") or "").split(" ")[0][:20],
        "loc": h.get("location", ""),
        "sig": body_sig(body),
        "kind": "other",
        "_body": body,
    }


def show(r, tag=""):
    col = C.G if r["status"] == 200 else (C.Y if r["status"] in (401, 403) else C.CY)
    bits = [f"{col}[{r['status']}]{C.X}", f"{C.D}{r['ms']}ms{C.X}", f"{C.D}{hln(r['len'])}{C.X}"]
    if tag:
        bits.append(f"{C.M}{tag}{C.X}")
    bits.append(r["url"])
    if r["title"]:
        bits.append(f'{C.W}"{r["title"]}"{C.X}')
    if r["login"]:
        bits.append(f"{C.M}form{C.X}")
    if r["tech"]:
        bits.append(f"{C.B}{'/'.join(r['tech'][:3])}{C.X}")
    if r["loc"]:
        bits.append(f"{C.D}-> {r['loc'][:50]}{C.X}")
    if r.get("ip"):
        bits.append(f"{C.D}{r['ip']}{C.X}")
    if r["server"]:
        bits.append(f"{C.D}{r['server']}{C.X}")
    say(" ".join(bits))


def soft_match(rec, fps):
    if not fps:
        return False
    soft = fps.get(rec.get("base")) if isinstance(fps, dict) else None
    if not soft:
        return False
    if rec["status"] != soft["status"]:
        return False
    span = max(24, soft["len"] * 0.10)
    if abs(rec["len"] - soft["len"]) <= span and rec["title"] == soft["title"]:
        return True
    if rec["sig"] == soft["sig"]:
        return True
    if soft.get("loc") and rec["loc"] == soft["loc"]:
        return True
    return False


def soft_fp(base, opt):
    tok = "s4n" + "".join(random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(12))
    st, h, body, final = fetch(base.rstrip("/") + "/" + tok, opt)
    if st is None:
        return None
    fp = {
        "status": st,
        "len": len(body),
        "title": title_of(body),
        "sig": body_sig(body),
        "loc": h.get("location", ""),
    }
    return fp


def probe(url, opt, tag=""):
    with LOCK:
        if url in opt.seen:
            return None
        opt.seen.add(url)
    if opt.delay:
        time.sleep(opt.delay)
    t0 = time.monotonic()
    st, h, body, final = fetch(url, opt)
    if st is None and url.startswith("https://"):
        url = "http://" + url[8:]
        st, h, body, final = fetch(url, opt)
    ms = int((time.monotonic() - t0) * 1000)
    if st is None:
        tick(opt)
        if opt.verbose:
            say(f"   {C.D}dead   {url}{C.X}")
        return None
    rec = build_rec(url, st, h, body, final, ms)
    if st in opt.status:
        rec["kind"] = "hit"
        if soft_match(rec, opt.softfp):
            rec["kind"] = "soft"
    with LOCK:
        opt.results.append(rec)
    tick(opt)
    if rec["kind"] == "hit":
        show(rec, tag)
    elif opt.verbose:
        label = "soft" if rec["kind"] == "soft" else str(st)
        say(f"   {C.D}{label:<5} {url}{C.X}")
    return rec


def sub_hit(name, opt):
    host = f"{name}.{opt.host}"
    try:
        ip = socket.gethostbyname(host)
    except Exception:
        tick(opt)
        return None
    if opt.wild and ip == opt.wild:
        tick(opt)
        if opt.verbose:
            say(f"   {C.D}wild   {host} -> {ip}{C.X}")
        return None
    rec = probe(f"https://{host}", opt)
    if rec:
        rec["ip"] = ip
    return rec


def run_subs(opt):
    say(f"{C.Y}[*]{C.X} chewing subdomains on {C.W}{opt.host}{C.X} "
        f"({len(opt.words)} names, {opt.threads} threads)")
    rnd = "s4n" + "".join(random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(10))
    try:
        opt.wild = socket.gethostbyname(f"{rnd}.{opt.host}")
        say(f"{C.Y}[!]{C.X} wildcard dns detected -> {opt.wild}, filtering that crap")
    except Exception:
        opt.wild = None
    opt.total = len(opt.words)
    bases = []
    try:
        with cf.ThreadPoolExecutor(max_workers=opt.threads) as ex:
            for f in cf.as_completed([ex.submit(sub_hit, w, opt) for w in opt.words]):
                r = f.result()
                if r:
                    u = urllib.parse.urlsplit(r["url"])
                    base = f"{u.scheme}://{u.netloc}"
                    if base not in bases:
                        bases.append(base)
    except KeyboardInterrupt:
        say(f"\n{C.R}[!]{C.X} stopping. {len(bases)} hosts, {len(opt.results)} rows kept")
        save(opt)
        save_state(opt.seen)
        sys.exit(130)
    say(f"{C.D}  -- {len(bases)} live hosts, {opt.done} names tried{C.X}")
    return bases


def crawl_from(rec, opt):
    body = rec.get("_body", "")
    if not body:
        return []
    base = urllib.parse.urlsplit(rec["url"])
    out = []
    for m in CRAWL_RE.finditer(body):
        u = urllib.parse.urljoin(rec["url"], m.group(1))
        p = urllib.parse.urlsplit(u)
        if p.scheme not in ("http", "https") or p.netloc != base.netloc:
            continue
        if not p.path or p.path in ("/", ""):
            continue
        low = p.path.lower()
        if not any(k in low for k in LINKWORDS):
            continue
        full = f"{p.scheme}://{p.netloc}{p.path}"
        if p.query:
            full += "?" + p.query
        if full not in out:
            out.append(full)
    return out[:40]


def run_paths(opt, bases, words):
    bases = [b.rstrip("/") for b in bases][: opt.maxhosts]
    tasks = [f"{b}/{w.lstrip('/')}" for b in bases for w in words]
    opt.total = len(tasks)
    say(f"{C.Y}[*]{C.X} fuzzing {len(tasks)} paths on {len(bases)} host(s), {opt.threads} threads")

    if opt.soft:
        fps = {}
        for b in bases:
            fp = soft_fp(b, opt)
            if fp:
                fps[b] = fp
                note = f", -> {fp['loc'][:30]}" if fp.get("loc") else ""
                say(f"{C.D}   soft404 fingerprint on {b}: {fp['status']} / {hln(fp['len'])}{note}{C.X}")
        opt.softfp = fps or None
    else:
        opt.softfp = None

    try:
        with cf.ThreadPoolExecutor(max_workers=opt.threads) as ex:
            futs = [ex.submit(probe, t, opt) for t in tasks]
            hits = [f.result() for f in cf.as_completed(futs)]
    except KeyboardInterrupt:
        say(f"\n{C.R}[!]{C.X} alright alright, stopping. {len(opt.results)} rows kept")
        save(opt)
        save_state(opt.seen)
        sys.exit(130)

    if opt.recursion:
        extra = []
        for r in hits:
            if r and r["kind"] == "hit" and r["status"] == 200:
                extra.extend(crawl_from(r, opt))
        extra = [u for u in dict.fromkeys(extra) if u not in opt.seen][: opt.maxcrawl]
        if extra:
            say(f"{C.Y}[*]{C.X} following {len(extra)} links off the hits, one level only")
            try:
                with cf.ThreadPoolExecutor(max_workers=opt.threads) as ex:
                    futs = [ex.submit(probe, u, opt, "link") for u in extra]
                    for f in cf.as_completed(futs):
                        f.result()
            except KeyboardInterrupt:
                say(f"\n{C.R}[!]{C.X} stopping crawl. {len(opt.results)} rows kept")
                save(opt)
                save_state(opt.seen)
                sys.exit(130)
        else:
            say(f"{C.D}   nothing worth crawling further{C.X}")


def get_text(url, opt, timeout=20):
    st, h, body, final = fetch(url, opt, timeout=timeout)
    return body if st == 200 else ""


def passive_subs(domain, opt):
    say(f"{C.Y}[*]{C.X} asking the internet about {domain}")
    found = set()
    try:
        crt = get_text(f"https://crt.sh/?q=%25.{domain}&output=json", opt)
        for row in json.loads(crt or "[]"):
            for n in str(row.get("name_value", "")).split("\n"):
                found.add(n.strip().lower())
        say(f"{C.D}   crt.sh: {len(found)}{C.X}")
    except Exception:
        say(f"{C.D}   crt.sh shit itself, moving on{C.X}")
    try:
        cs = get_text(f"https://api.certspotter.com/v1/issuances?domain={domain}"
                      f"&include_subdomains=true&expand=dns_names", opt)
        for row in json.loads(cs or "[]"):
            for n in row.get("dns_names") or []:
                found.add(str(n).strip().lower())
    except Exception:
        pass
    try:
        ht = get_text(f"https://api.hackertarget.com/hostsearch/?q={domain}", opt)
        for line in ht.splitlines():
            if "," in line:
                found.add(line.split(",")[0].strip().lower())
    except Exception:
        pass

    names = set()
    for n in found:
        n = n.lstrip("*.").rstrip(".")
        if n == domain:
            continue
        if n.endswith("." + domain):
            names.add(n[: -len(domain) - 1])
    return sorted(names)


def read_words(path):
    if not path:
        return []
    if os.path.isdir(path):
        out = []
        for f in sorted(os.listdir(path)):
            if f.endswith(".txt"):
                out.extend(read_words(os.path.join(path, f)))
        return out
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
    except Exception:
        say(f"{C.R}[!]{C.X} can't read {path}, that list is gone")
        return []


def default_opt():
    return argparse.Namespace(
        target=None, host=None, mode="path", wordfile=None, threads=20, timeout=8.0,
        status={200, 401, 403}, follow=False, proxy=None, headers={}, cookie=None,
        verbose=False, output=None, report=None, shot=False, delay=0.0, maxhosts=15,
        maxcrawl=60, maxshots=25, recursion=True, soft=True, passive=True, resume=False,
        words=[], results=[], seen=set(), done=0, total=0, wild=None, softfp=None,
    )


def norm_sub(t):
    t = re.sub(r"^https?://", "", t.strip().rstrip("/"), flags=re.I)
    return t.split("/")[0].lower()


def norm_url(t):
    t = t.strip().rstrip("/")
    return t if "://" in t else "https://" + t


def apply_target(opt, t):
    if opt.mode in ("sub", "both"):
        opt.host = norm_sub(t)
        opt.target = opt.host
    else:
        opt.target = norm_url(t)
        opt.host = urllib.parse.urlsplit(opt.target).hostname


def parse_status(s):
    try:
        return {int(x) for x in str(s).replace(" ", "").split(",") if x}
    except ValueError:
        say(f"{C.R}[!]{C.X} garbage status codes, going default")
        return {200, 401, 403}


def load_state():
    try:
        with open(STATE) as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_state(seen):
    try:
        with open(STATE, "w") as f:
            json.dump(sorted(seen), f)
    except Exception:
        pass


def clean(rec):
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def save(opt):
    if not opt.output or not opt.results:
        return
    rows = [clean(r) for r in opt.results]
    ext = os.path.splitext(opt.output)[1].lower()
    try:
        if ext == ".json":
            with open(opt.output, "w") as f:
                json.dump(rows, f, indent=2)
        elif ext == ".csv":
            with open(opt.output, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
        else:
            with open(opt.output, "w") as f:
                for r in rows:
                    f.write(f"[{r['status']}] {r['url']}  {r['title']}  "
                            f"form={r['login']}  tech={','.join(r['tech'])}\n")
    except Exception as e:
        say(f"{C.R}[!]{C.X} couldn't write {opt.output}: {e}")
        return
    say(f"{C.G}[+]{C.X} saved {len(rows)} rows -> {opt.output}")


def make_report(opt, path):
    hits = [clean(r) for r in opt.results if r.get("kind") == "hit"]
    hits.sort(key=lambda r: (r["status"], r["url"]))

    def esc(s):
        return str(s).replace("|", "\\|")

    if path.lower().endswith((".html", ".htm")):
        rows = "".join(
            f"<tr><td>{r['status']}</td><td><a href='{r['url']}'>{r['url']}</a></td>"
            f"<td>{esc(r['title'])}</td><td>{'yes' if r['login'] else ''}</td>"
            f"<td>{', '.join(r['tech'][:3])}</td><td>{r['server']}</td><td>{r['ms']}</td></tr>"
            for r in hits
        )
        out = (f"<html><head><meta charset='utf-8'><title>admin finder - {opt.target}</title>"
               "<style>body{font-family:monospace;background:#111;color:#ddd;padding:20px}"
               "table{border-collapse:collapse}td,th{border:1px solid #333;padding:4px 8px}"
               "a{color:#4fc3f7}th{background:#222}</style></head><body>"
               f"<h2>admin finder - {opt.target}</h2>"
               f"<p>by {BY} &middot; {time.strftime('%Y-%m-%d %H:%M:%S')} &middot; "
               f"{len(hits)} hits</p><table><tr><th>status</th><th>url</th><th>title</th>"
               f"<th>login</th><th>tech</th><th>server</th><th>ms</th></tr>{rows}</table>"
               "</body></html>")
    else:
        lines = [
            f"# admin finder - {opt.target}",
            "",
            f"- by: {BY}",
            f"- generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"- urls checked: {opt.done}",
            f"- hits: {len(hits)}",
            "",
            "| status | url | title | login | tech | server | ms |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in hits:
            lines.append(
                f"| {r['status']} | {r['url']} | {esc(r['title'][:40])} | "
                f"{'yes' if r['login'] else ''} | {', '.join(r['tech'][:3])} | "
                f"{r['server']} | {r['ms']} |"
            )
        out = "\n".join(lines) + "\n"
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(out)
    except Exception as e:
        say(f"{C.R}[!]{C.X} report died: {e}")
        return
    say(f"{C.G}[+]{C.X} report written -> {path}")


def shoot(opt):
    exe = None
    for b in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
              "chrome", "msedge", "brave-browser"):
        if shutil.which(b):
            exe = shutil.which(b)
            break
    if not exe:
        say(f"{C.R}[!]{C.X} no chromium on this box, skipping screenshots")
        return
    hits = [r for r in opt.results if r.get("kind") == "hit" and r["status"] == 200][: opt.maxshots]
    os.makedirs(SHOTDIR, exist_ok=True)
    for i, r in enumerate(hits, 1):
        name = re.sub(r"[^a-zA-Z0-9]+", "_", r["url"])[:80] + ".png"
        out = os.path.join(SHOTDIR, name)
        for flag in ("--headless=new", "--headless"):
            try:
                subprocess.run(
                    [exe, flag, "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                     "--window-size=1280,900", f"--screenshot={out}", r["url"]],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
            except Exception:
                pass
            if os.path.exists(out):
                say(f"{C.G}[+]{C.X} shot {i}/{len(hits)} {out}")
                break


def run(opt):
    t0 = time.time()
    if opt.resume:
        old = load_state()
        if old:
            opt.seen |= old
            say(f"{C.Y}[*]{C.X} resuming, {len(old)} urls already done")

    sub_list = read_words(opt.wordfile or os.path.join(WLDIR, "subdomains.txt"))
    path_list = read_words(opt.wordfile or os.path.join(WLDIR, "admin_paths.txt"))
    if not sub_list and not path_list:
        say(f"{C.R}[!]{C.X} no wordlists found, drop some .txt in {WLDIR}")
        return

    if opt.mode in ("sub", "both"):
        names = set(sub_list)
        if opt.passive:
            extra = passive_subs(opt.host, opt)
            if extra:
                say(f"{C.G}[+]{C.X} passive gave me {len(extra)} extra names")
                names |= set(extra)
        opt.words = sorted(names)
        bases = run_subs(opt)
        if opt.mode == "both":
            if bases:
                run_paths(opt, bases, path_list)
            else:
                say(f"{C.R}[-]{C.X} nothing alive to fuzz. sad.")
    else:
        run_paths(opt, [opt.target], path_list)

    save_state(opt.seen)
    if opt.shot:
        shoot(opt)
    if opt.report:
        make_report(opt, opt.report)
    save(opt)

    hits = [r for r in opt.results if r.get("kind") == "hit"]
    ok = len([r for r in hits if r["status"] == 200])
    guarded = len([r for r in hits if r["status"] in (401, 403)])
    say(f"\n{C.G}[#]{C.X} {len(hits)} hits ({ok} open, {guarded} locked) "
        f"out of {opt.done} urls in {time.time() - t0:.1f}s")


def ask(msg, default=""):
    try:
        v = input(msg).strip()
    except (EOFError, KeyboardInterrupt):
        say("")
        sys.exit(0)
    return v or default


def interactive():
    banner()
    say(f"""  {C.Y}[1]{C.X} subdomain hunt
  {C.Y}[2]{C.X} path hunt
  {C.Y}[3]{C.X} both, balls deep
  {C.Y}[0]{C.X} fuck off
""")
    ch = ask(f"{C.G}>{C.X} pick [2]: ", "2")
    if ch in ("0", "q", "quit"):
        sys.exit(0)
    opt = default_opt()
    opt.mode = {"1": "sub", "2": "path", "3": "both"}.get(ch, "path")
    t = ask(f"{C.G}>{C.X} target (url or domain): ")
    if not t:
        say(f"{C.R}[!]{C.X} you gave me nothing. bye.")
        sys.exit(1)
    apply_target(opt, t)
    try:
        opt.threads = int(ask(f"{C.G}>{C.X} threads [20]: ", "20"))
    except ValueError:
        pass
    if ask(f"{C.G}>{C.X} advanced options? (y/N): ", "n").lower().startswith("y"):
        try:
            opt.timeout = float(ask(f"{C.G}>{C.X} timeout [8]: ", "8"))
        except ValueError:
            pass
        opt.cookie = ask(f"{C.G}>{C.X} cookie (enter = none): ") or None
        h = ask(f"{C.G}>{C.X} extra header (Key: Value, enter = none): ")
        if ":" in h:
            k, v = h.split(":", 1)
            opt.headers[k.strip()] = v.strip()
        opt.proxy = ask(f"{C.G}>{C.X} proxy (http://127.0.0.1:8080, enter = none): ") or None
        opt.wordfile = ask(f"{C.G}>{C.X} custom wordlist (file or dir, enter = built-in): ") or None
        opt.output = ask(f"{C.G}>{C.X} save hits (.txt/.csv/.json, enter = skip): ") or None
        opt.report = ask(f"{C.G}>{C.X} report path (.md/.html, enter = skip): ") or None
        opt.shot = ask(f"{C.G}>{C.X} screenshot every open hit? (y/N): ", "n").lower().startswith("y")
        opt.resume = ask(f"{C.G}>{C.X} resume last run? (y/N): ", "n").lower().startswith("y")
        opt.passive = not ask(f"{C.G}>{C.X} skip passive enum? (y/N): ", "n").lower().startswith("y")
    return opt


def cli():
    p = argparse.ArgumentParser(prog="adminfinder", description="admin finder - s4n")
    p.add_argument("-t", "--target")
    p.add_argument("-m", "--mode", choices=("sub", "path", "both"), default="path")
    p.add_argument("-w", "--wordlist")
    p.add_argument("-T", "--threads", type=int, default=20)
    p.add_argument("--timeout", type=float, default=8.0)
    p.add_argument("-s", "--status", default="200,401,403")
    p.add_argument("-f", "--follow", action="store_true")
    p.add_argument("-x", "--proxy")
    p.add_argument("-H", "--header", action="append", default=[])
    p.add_argument("-b", "--cookie")
    p.add_argument("-d", "--delay", type=float, default=0.0)
    p.add_argument("-o", "--output")
    p.add_argument("--report")
    p.add_argument("--shot", action="store_true")
    p.add_argument("--maxhosts", type=int, default=15)
    p.add_argument("--maxcrawl", type=int, default=60)
    p.add_argument("--no-recursion", action="store_true")
    p.add_argument("--no-soft", action="store_true")
    p.add_argument("--no-passive", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    a = p.parse_args()
    if not a.target:
        return None
    opt = default_opt()
    opt.mode = a.mode
    opt.wordfile = a.wordlist
    opt.threads = a.threads
    opt.timeout = a.timeout
    opt.status = parse_status(a.status)
    opt.follow = a.follow
    opt.proxy = a.proxy
    opt.cookie = a.cookie
    opt.delay = a.delay
    opt.output = a.output
    opt.report = a.report
    opt.shot = a.shot
    opt.maxhosts = a.maxhosts
    opt.maxcrawl = a.maxcrawl
    opt.recursion = not a.no_recursion
    opt.soft = not a.no_soft
    opt.passive = not a.no_passive
    opt.resume = a.resume
    opt.verbose = a.verbose
    for h in a.header:
        if ":" in h:
            k, v = h.split(":", 1)
            opt.headers[k.strip()] = v.strip()
    apply_target(opt, a.target)
    return opt


def main():
    opt = cli() or interactive()
    banner()
    run(opt)


if __name__ == "__main__":
    main()
