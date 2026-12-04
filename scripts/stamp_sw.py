"""Give sports-sw.js a new cache name whenever the page's files change, so installed copies refresh by themselves.
The name is a short fingerprint of the files the app caches. The fixtures copy inside sports.html (the EMBED line) is left out,
because the updater rewrites that twice a day and it is not a code change. Run by .github/workflows/stamp-cache.yml."""
import hashlib, re

FILES = ["sports.html", "menu.js", "menu.css", "sports.webmanifest"]

def fingerprint():
    h = hashlib.sha1()
    for name in FILES:
        with open(name, encoding="utf-8") as f:
            text = f.read()
        if name == "sports.html":
            text = re.sub(r"^const EMBED=.*;$", "", text, flags=re.M)
        h.update(name.encode() + b"\0" + text.encode())
    return h.hexdigest()[:8]

def main():
    with open("sports-sw.js", encoding="utf-8") as f:
        sw = f.read()
    new, n = re.subn(r'const V = "[^"]*";', f'const V = "fixtures-{fingerprint()}";', sw, count=1)
    if n != 1:
        raise SystemExit("could not find 'const V' in sports-sw.js")
    if new != sw:
        with open("sports-sw.js", "w", encoding="utf-8") as f:
            f.write(new)
        print("cache name is now", re.search(r'const V = "([^"]*)"', new).group(1))
    else:
        print("cache name unchanged")

if __name__ == "__main__":
    main()
