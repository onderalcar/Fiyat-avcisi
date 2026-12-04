"""Resmî mağazalardaki yapılandırılmış satış fiyatlarını takip eder."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "panel" / "veri.json"
LIMIT = 6_000_000
THRESHOLDS = (40, 30, 20, 10)


def official(url, host):
    parsed = urlsplit(url)
    return (
        parsed.scheme == "https"
        and parsed.netloc == host
        and not re.search(r"[\s\\<>]", url)
    )


class OfficialRedirect(HTTPRedirectHandler):
    def __init__(self, host):
        self.host = host

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not official(newurl, self.host):
            raise ValueError("Mağaza dışına yönlendirme")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.scripts = []
        self.script = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.script = []

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            try:
                self.scripts.append(json.loads("".join(self.script)))
            except ValueError:
                pass
            self.script = None


def fetch(url, host):
    if not official(url, host):
        raise ValueError("Resmî mağaza adresi gerekli")
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        "Accept-Language": "tr-TR,tr;q=0.9",
    })
    with build_opener(OfficialRedirect(host)).open(request, timeout=12) as response:
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("Sayfa boyutu sınırı aşıldı")
        return Page(data.decode("utf-8", errors="replace")), response.url


def nodes(value):
    if isinstance(value, dict):
        yield value
        for key in ("@graph", "itemListElement", "item", "hasVariant", "mainEntity"):
            yield from nodes(value.get(key))
    elif isinstance(value, list):
        for item in value:
            yield from nodes(item)


def amount(value):
    try:
        price = Decimal(str(value))
        if price.is_finite() and 0 < price < 1_000_000:
            cents = price * 100
            if cents == cents.to_integral_value():
                return int(cents)
    except InvalidOperation:
        pass
    return None


def offers(page, page_url, target):
    host = target["magaza"]
    pattern = target["urun_yolu"]
    for product in nodes(page.scripts):
        types = product.get("@type", [])
        if "Product" not in ([types] if isinstance(types, str) else types or []):
            continue
        name = product.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        entries = product.get("offers")
        if isinstance(entries, dict):
            entries = [entries]
        if not isinstance(entries, list):
            continue
        for offer in entries:
            if not isinstance(offer, dict) or offer.get("@type") != "Offer":
                continue
            availability = str(offer.get("availability", "")).rstrip("/").split("/")[-1]
            if offer.get("priceCurrency") != "TRY" or availability.lower() != "instock":
                continue
            price = amount(offer.get("price"))
            link = offer.get("url") or product.get("url") or page_url
            if price is None or not isinstance(link, str):
                continue
            url = urljoin(page_url, link)
            parsed = urlsplit(url)
            if not official(url, host) or not re.fullmatch(pattern, parsed.path):
                continue
            sku = str(offer.get("sku") or product.get("sku") or "").strip()
            if len(entries) > 1 and not sku and not parsed.query:
                continue
            brand = target["marka"]
            if brand == "Xiaomi" and re.match(r"/tr/product/poco-", parsed.path):
                brand = "POCO"
            identity = sku or (parsed.path.rstrip("/") + ("?" + parsed.query if parsed.query else ""))
            yield (f"{host}:{identity}", {
                "marka": brand, "ad": name.strip(), "sku": sku,
                "url": parsed._replace(fragment="").geturl(), "fiyat": price,
            })


def scan_source(target):
    page, url = fetch(target["url"], target["magaza"])
    if target.get("katalog"):
        return list(offers(page, url, target)), 0
    links = set()
    for link in page.links:
        candidate = urlsplit(urljoin(url, link))
        address = candidate._replace(query="", fragment="").geturl()
        if official(address, target["magaza"]) and re.fullmatch(target["urun_yolu"], candidate.path):
            links.add(address)

    def read_product(address):
        try:
            product, final_url = fetch(address, target["magaza"])
            return list(offers(product, final_url, target))
        except (OSError, ValueError) as error:
            print(f"{address}: {error}")
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(read_product, sorted(links)[:30]))
    return [item for result in results for item in result], sum(not result for result in results)


def collect(target):
    try:
        products, unread = scan_source(target)
        return products, unread, ""
    except (OSError, ValueError) as error:
        print(f'{target["marka"]}: {error}')
        return [], 0, "Mağazaya erişilemedi"


def safe_offers(entries):
    """Aynı kimliğe ait çelişkili fiyatları taramadan çıkar."""
    products = {}
    conflicts = set()
    for key, product in entries:
        if key in products and products[key]["fiyat"] != product["fiyat"]:
            conflicts.add(key)
        products.setdefault(key, product)
    return {key: product for key, product in products.items() if key not in conflicts}


def update(state, observations, checked_at, sources):
    timestamp = checked_at.isoformat(timespec="seconds")
    cutoff = (checked_at - timedelta(days=30)).isoformat(timespec="seconds")
    items = {
        key: {**product, "gecmis": [
            sample for sample in product["gecmis"] if sample[0] >= cutoff
        ]}
        for key, product in state.get("urunler", {}).items()
        if product["goruldu"] >= cutoff
    }
    alerts = []
    for key, product in observations.items():
        previous = items.get(key, {})
        history = previous.get("gecmis", [])
        price = product["fiyat"]
        reference = max((amount for _, amount in history), default=price)
        tier = next((level for level in THRESHOLDS
                     if (reference - price) * 100 >= reference * level), 0)
        last_tier = previous.get("esik", 0)
        if tier > last_tier:
            alerts.append({**product, "referans": reference, "esik": tier, "tarih": timestamp})
        # Retain the low/high observations and the last price per day.
        today = [sample for sample in history if sample[0][:10] == timestamp[:10]]
        history = [sample for sample in history if sample[0][:10] != timestamp[:10]]
        today.append([timestamp, price])
        daily = {tuple(sample) for sample in (
            min(today, key=lambda s: s[1]), max(today, key=lambda s: s[1]), today[-1]
        )}
        items[key] = {**product, "goruldu": timestamp, "referans": reference,
                      "esik": tier, "gecmis": history + [list(s) for s in sorted(daily)]}
    combined = alerts + [entry for entry in state.get("indirimler", []) if entry["tarih"] >= cutoff]
    return {"tarama": timestamp, "kaynaklar": sources, "urunler": items,
            "indirimler": combined[:250]}, alerts


def write_atomic(path, content):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def main():
    targets = json.loads((ROOT / "hedef_url_ler.json").read_text(encoding="utf-8"))
    state = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        results = list(pool.map(collect, targets))
    sources, observed = [], {}
    for target, (entries, skipped, error) in zip(targets, results):
        products = safe_offers(entries)
        observed.update(products)
        brands = ("Xiaomi", "POCO") if target["marka"] == "Xiaomi" else (target["marka"],)
        for brand in brands:
            count = sum(product["marka"] == brand for product in products.values())
            status = error or ("Fiyat doğrulanamadı" if not count else "Fiyat alındı")
            sources.append({"marka": brand, "adet": count, "durum": status, "okunamayan": skipped})
            print(f"{brand}: {count} teklif · {status} · {skipped} okunamayan sayfa")
    now = datetime.now(timezone.utc)
    updated, alerts = update(state, observed, now, sources)
    write_atomic(DATA, json.dumps(updated, ensure_ascii=False, separators=(",", ":")) + "\n")
    report = ["# Yeni fiyat düşüşleri", ""]
    for alert in alerts:
        percent = (alert["referans"] - alert["fiyat"]) / alert["referans"] * 100
        sku = f' · {alert["sku"]}' if alert["sku"] else ""
        report.append(f'- **{alert["marka"]} · {alert["ad"]}{sku}** · %{percent:.1f} düşüş · '
                      f'{alert["fiyat"] / 100:,.2f} TL · {alert["url"]}')
    if not alerts:
        report.append("Yeni eşik aşımı yok.")
    report.append("")
    write_atomic(ROOT / "firsat_raporu.md", "\n".join(report))
    print(f"{len(observed)} doğrulanan teklif, {len(alerts)} yeni düşüş")
    return 0 if observed else 2


if __name__ == "__main__":
    raise SystemExit(main())
